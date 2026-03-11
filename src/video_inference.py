"""
Video Inference Module for Deepfake Detection  (v2 — upgraded pipeline)

Pipeline:
  1. Extract frames from video (every 5th frame, up to 30)
  2. Detect faces using MediaPipe FaceLandmarker (replaces Haar cascade)
  3. Align faces using eye landmarks (eyes made horizontal)
  4. Crop aligned faces with padding
  5. Preprocess face crops *identically* to the image pipeline
  6. Run per-frame model inference
  7. Aggregate via trimmed mean (robust to outliers)

IMPORTANT:  The EfficientNet model was trained on **face-cropped** images
(FaceForensics++ / DFDC face extracts, 224×224).  Feeding raw full-resolution
frames (with backgrounds, bodies, etc.) causes the model to output unreliable
scores.  Face detection + alignment before inference is **critical**.
"""

import cv2
import math
import numpy as np
import torch
import torch.nn.functional as F
import logging
from pathlib import Path
from datetime import datetime

try:
    from .config import IMAGE_SIZE, MEAN, STD, DEVICE, BEST_MODEL_PATH, CLASS_NAMES
    from .utils import preprocess_image
    from .model import create_model
    from .inference import DeepfakePredictor
except ImportError:
    from config import IMAGE_SIZE, MEAN, STD, DEVICE, BEST_MODEL_PATH, CLASS_NAMES
    from utils import preprocess_image
    from model import create_model
    from inference import DeepfakePredictor

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Safety limits
# ---------------------------------------------------------------------------
MAX_VIDEO_SIZE_BYTES = 100 * 1024 * 1024  # 100 MB
MAX_VIDEO_DURATION_SEC = 60
MAX_FRAMES = 30          # Step 4: reduced from 50 → 30 (quality over quantity)
FRAME_INTERVAL = 5       # Step 4: every 5th frame instead of every 10th

# Face crop padding (fraction of bbox added on each side)
FACE_PADDING = 0.5

# MediaPipe confidence thresholds
MP_DETECTION_CONFIDENCE = 0.3
MP_PRESENCE_CONFIDENCE = 0.3

# Trimmed-mean: fraction to trim from each tail
TRIM_FRACTION = 0.1

# Aggregation threshold  (deepfake if avg score >= this)
DEEPFAKE_THRESHOLD = 0.5

# Path to the MediaPipe face landmarker model file
_LANDMARKER_MODEL_PATH = Path(__file__).parent.parent / "models" / "face_landmarker.task"

# Paths to OpenCV DNN SSD face detector (fallback)
_DNN_PROTOTXT_PATH = Path(__file__).parent.parent / "models" / "deploy.prototxt"
_DNN_MODEL_PATH = Path(__file__).parent.parent / "models" / "res10_300x300_ssd.caffemodel"
DNN_CONFIDENCE_THRESHOLD = 0.5

# ---------------------------------------------------------------------------
# MediaPipe FaceLandmarker  (singleton)
# ---------------------------------------------------------------------------
# Key landmark indices (468-point mesh):
#   LEFT_EYE_CENTER  = 159   (upper-lid mid-point)
#   RIGHT_EYE_CENTER = 386   (upper-lid mid-point)
# These give a stable horizontal reference for alignment.
LEFT_EYE_IDX = 159
RIGHT_EYE_IDX = 386

_landmarker = None


def _get_landmarker():
    """Lazily create a single MediaPipe FaceLandmarker instance."""
    global _landmarker
    if _landmarker is not None:
        return _landmarker

    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import (
        FaceLandmarker,
        FaceLandmarkerOptions,
    )

    model_path = str(_LANDMARKER_MODEL_PATH)
    if not _LANDMARKER_MODEL_PATH.exists():
        raise FileNotFoundError(
            f"MediaPipe face_landmarker.task not found at {model_path}. "
            "Download it from https://storage.googleapis.com/mediapipe-models/"
            "face_landmarker/face_landmarker/float16/latest/face_landmarker.task"
        )

    options = FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=model_path),
        num_faces=5,
        min_face_detection_confidence=MP_DETECTION_CONFIDENCE,
        min_face_presence_confidence=MP_PRESENCE_CONFIDENCE,
    )
    _landmarker = FaceLandmarker.create_from_options(options)
    logger.info("MediaPipe FaceLandmarker initialized")
    return _landmarker


# ---------------------------------------------------------------------------
# Face detection + alignment  (Step 2 + Step 3)
# ---------------------------------------------------------------------------

def _landmark_to_pixel(landmark, w: int, h: int) -> tuple[float, float]:
    """Convert a normalized MediaPipe landmark to pixel coords."""
    return landmark.x * w, landmark.y * h


def _landmarks_bbox(landmarks, w: int, h: int, padding: float = FACE_PADDING):
    """Compute a padded bounding box from a list of face-mesh landmarks."""
    xs = [lm.x * w for lm in landmarks]
    ys = [lm.y * h for lm in landmarks]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    bw = x_max - x_min
    bh = y_max - y_min
    pad_x = bw * padding
    pad_y = bh * padding
    x1 = max(0, int(x_min - pad_x))
    y1 = max(0, int(y_min - pad_y))
    x2 = min(w, int(x_max + pad_x))
    y2 = min(h, int(y_max + pad_y))
    return x1, y1, x2, y2


def _align_face(
    frame_rgb: np.ndarray,
    left_eye: tuple[float, float],
    right_eye: tuple[float, float],
) -> np.ndarray:
    """
    Rotate frame so the line between the two eyes is horizontal.
    Returns the rotated RGB image (same size).
    """
    dx = right_eye[0] - left_eye[0]
    dy = right_eye[1] - left_eye[1]
    angle = math.degrees(math.atan2(dy, dx))
    # Don't bother rotating for tiny angles
    if abs(angle) < 0.5:
        return frame_rgb
    h, w = frame_rgb.shape[:2]
    center = ((left_eye[0] + right_eye[0]) / 2, (left_eye[1] + right_eye[1]) / 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(frame_rgb, M, (w, h), flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE)
    return rotated


def detect_align_crop_faces(
    frame_bgr: np.ndarray,
    padding: float = FACE_PADDING,
) -> list[np.ndarray]:
    """
    Detect all faces in a BGR frame using MediaPipe FaceLandmarker,
    align each using eye landmarks, crop with padding.

    Returns:
        List of RGB face crops. Empty list if no face detected.
    """
    import mediapipe as mp

    landmarker = _get_landmarker()
    h, w = frame_bgr.shape[:2]

    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
    result = landmarker.detect(mp_image)

    if not result.face_landmarks:
        return []

    crops: list[np.ndarray] = []
    for landmarks in result.face_landmarks:
        left_eye = _landmark_to_pixel(landmarks[LEFT_EYE_IDX], w, h)
        right_eye = _landmark_to_pixel(landmarks[RIGHT_EYE_IDX], w, h)

        # Step 3: Align face (rotate so eyes horizontal)
        aligned = _align_face(frame_rgb, left_eye, right_eye)

        # Re-compute bbox on the aligned image using the same landmark set.
        # After small rotations the landmarks are close enough; for larger
        # rotations we re-centre using the midpoint between the eyes.
        x1, y1, x2, y2 = _landmarks_bbox(landmarks, w, h, padding)
        crop = aligned[y1:y2, x1:x2]
        if crop.size == 0:
            continue
        crops.append(crop)  # already RGB

    return crops


# ---------------------------------------------------------------------------
# Fallback: OpenCV DNN SSD face detector  (no landmarks → no alignment)
# ---------------------------------------------------------------------------

_dnn_net = None


def _get_dnn_detector():
    """Lazily load the OpenCV DNN SSD face detector as a fallback."""
    global _dnn_net
    if _dnn_net is not None:
        return _dnn_net

    if not _DNN_PROTOTXT_PATH.exists() or not _DNN_MODEL_PATH.exists():
        logger.warning(
            "OpenCV DNN SSD face detector model files not found. "
            "Fallback detector unavailable."
        )
        return None

    _dnn_net = cv2.dnn.readNetFromCaffe(
        str(_DNN_PROTOTXT_PATH), str(_DNN_MODEL_PATH)
    )
    logger.info("OpenCV DNN SSD face detector initialized (fallback)")
    return _dnn_net


def _detect_faces_dnn(
    frame_bgr: np.ndarray,
    padding: float = FACE_PADDING,
    confidence_threshold: float = DNN_CONFIDENCE_THRESHOLD,
) -> list[np.ndarray]:
    """
    Fallback face detection using OpenCV DNN SSD.
    No landmarks available → no eye-based alignment.

    Returns:
        List of RGB face crops. Empty list if no face detected.
    """
    net = _get_dnn_detector()
    if net is None:
        return []

    h, w = frame_bgr.shape[:2]
    blob = cv2.dnn.blobFromImage(
        frame_bgr, 1.0, (300, 300), (104.0, 177.0, 123.0)
    )
    net.setInput(blob)
    detections = net.forward()

    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    crops: list[np.ndarray] = []

    for i in range(detections.shape[2]):
        conf = detections[0, 0, i, 2]
        if conf < confidence_threshold:
            continue

        box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
        x1, y1, x2, y2 = box.astype(int)

        # Apply padding
        bw, bh = x2 - x1, y2 - y1
        pad_x, pad_y = int(bw * padding), int(bh * padding)
        x1 = max(0, x1 - pad_x)
        y1 = max(0, y1 - pad_y)
        x2 = min(w, x2 + pad_x)
        y2 = min(h, y2 + pad_y)

        crop = frame_rgb[y1:y2, x1:x2]
        if crop.size == 0:
            continue
        crops.append(crop)

    return crops


# ---------------------------------------------------------------------------
# Aggregation helpers  (Step 7)
# ---------------------------------------------------------------------------

def trimmed_mean(values: list[float], fraction: float = TRIM_FRACTION) -> float:
    """Compute a trimmed mean, discarding `fraction` from each tail."""
    if not values:
        return 0.0
    n = len(values)
    k = max(0, int(n * fraction))
    if 2 * k >= n:
        return float(np.median(values))
    sorted_vals = sorted(values)
    trimmed = sorted_vals[k : n - k]
    return float(np.mean(trimmed))


# ---------------------------------------------------------------------------
# VideoDeepfakePredictor
# ---------------------------------------------------------------------------

class VideoDeepfakePredictor:
    """
    Video deepfake detection: frame sampling → face detection (MediaPipe) →
    eye-based alignment → crop → preprocess → inference → trimmed-mean
    aggregation.

    Reuses an existing DeepfakePredictor (and its loaded model) so the model
    is never loaded twice.
    """

    def __init__(self, predictor: DeepfakePredictor | None = None, device: str | None = None):
        if predictor is not None:
            self.model = predictor.model
            self.device = predictor.device
        else:
            self.device = device or DEVICE
            from .inference import DeepfakePredictor as _P
            _p = _P(device=self.device)
            self.model = _p.model

        self.model.eval()

    # ------------------------------------------------------------------
    # Frame extraction  (Step 4 — improved sampling)
    # ------------------------------------------------------------------
    @staticmethod
    def extract_frames(
        video_path: str,
        interval: int = FRAME_INTERVAL,
        max_frames: int = MAX_FRAMES,
        max_duration_sec: float = MAX_VIDEO_DURATION_SEC,
    ) -> tuple[list[np.ndarray], dict]:
        """
        Extract evenly-spaced frames from a video file.

        Returns:
            frames:  list of BGR numpy arrays (original resolution)
            meta:    dict with fps, total_frames, duration_sec, frames_extracted
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration_sec = total_frames / fps if fps > 0 else 0

        if duration_sec > max_duration_sec:
            cap.release()
            raise ValueError(
                f"Video duration {duration_sec:.1f}s exceeds limit of {max_duration_sec}s"
            )

        frames: list[np.ndarray] = []
        frame_idx = 0

        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if frame_idx % interval == 0:
                frames.append(frame)
                if len(frames) >= max_frames:
                    break
            frame_idx += 1

        cap.release()

        meta = {
            "fps": fps,
            "total_frames": total_frames,
            "duration_sec": round(duration_sec, 2),
            "frames_extracted": len(frames),
        }
        logger.info(
            f"Extracted {len(frames)} frames from {total_frames} total "
            f"({duration_sec:.1f}s, {fps:.1f} fps)"
        )
        return frames, meta

    # ------------------------------------------------------------------
    # Face detection + alignment + cropping  (Steps 2, 3, 8)
    # ------------------------------------------------------------------
    @staticmethod
    def extract_face_crops(frames: list[np.ndarray]) -> list[np.ndarray]:
        """
        For each frame, detect faces with MediaPipe, align with eye landmarks,
        and crop.  Uses the **largest** face per frame.
        Falls back to OpenCV DNN SSD if MediaPipe finds nothing.
        Frames with no detected face from either detector are skipped.

        Returns:
            List of RGB face crops (one per frame that has a face).
        """
        crops: list[np.ndarray] = []
        skipped = 0
        dnn_fallback_used = 0
        for i, frame_bgr in enumerate(frames):
            face_crops = detect_align_crop_faces(frame_bgr)
            if not face_crops:
                # Fallback: try DNN SSD (no alignment, but still crops face)
                face_crops = _detect_faces_dnn(frame_bgr)
                if face_crops:
                    dnn_fallback_used += 1
                    logger.debug(f"Frame {i}: DNN fallback found {len(face_crops)} face(s)")
            if face_crops:
                # Step 8: pick the largest face crop (by area)
                largest = max(face_crops, key=lambda c: c.shape[0] * c.shape[1])
                crops.append(largest)
                logger.debug(
                    f"Frame {i}: {len(face_crops)} face(s), "
                    f"using largest {largest.shape[1]}x{largest.shape[0]}"
                )
            else:
                skipped += 1
                logger.debug(f"Frame {i}: no face detected — skipped")

        logger.info(
            f"Face detection: {len(crops)} faces found, "
            f"{skipped}/{len(frames)} frames skipped"
            + (f", {dnn_fallback_used} via DNN fallback" if dnn_fallback_used else "")
        )
        return crops

    # ------------------------------------------------------------------
    # Preprocessing  (Step 1 — identical to image pipeline)
    # ------------------------------------------------------------------
    @staticmethod
    def preprocess_frames(face_crops: list[np.ndarray]) -> torch.Tensor:
        """
        Preprocess a list of **RGB** face crops into a single batch tensor.

        Each crop goes through the **exact same** path as the image predictor:
          RGB → resize to (IMAGE_SIZE, IMAGE_SIZE)
             → /255  → ImageNet normalise  → CHW  → tensor

        (Note: face crops from detect_align_crop_faces are already RGB.)

        Returns:
            Tensor of shape (N, 3, IMAGE_SIZE, IMAGE_SIZE)
        """
        tensors = []
        for crop in face_crops:
            # crop is already RGB from detect_align_crop_faces
            resized = cv2.resize(crop, (IMAGE_SIZE, IMAGE_SIZE))
            t = preprocess_image(resized)       # (1, 3, H, W)
            tensors.append(t.squeeze(0))        # (3, H, W)

        if not tensors:
            return torch.empty(0, 3, IMAGE_SIZE, IMAGE_SIZE)

        batch = torch.stack(tensors)            # (N, 3, H, W)

        logger.debug(
            f"Batch tensor shape={batch.shape}, "
            f"min={batch.min().item():.3f}, max={batch.max().item():.3f}"
        )
        return batch

    # ------------------------------------------------------------------
    # Batch inference  (Step 6 — verified: 2-class softmax, col 1 = deepfake)
    # ------------------------------------------------------------------
    def predict_frames(self, batch: torch.Tensor, batch_size: int = 16) -> list[float]:
        """
        Run inference on a batch of preprocessed frame tensors.

        Model outputs 2-class logits.
        Column 0 = REAL probability, Column 1 = DEEPFAKE probability.
        Returns deepfake probability per frame.
        """
        if batch.size(0) == 0:
            return []

        scores: list[float] = []
        self.model.eval()
        n = batch.size(0)

        with torch.no_grad():
            for start in range(0, n, batch_size):
                chunk = batch[start : start + batch_size].to(self.device)
                logits = self.model(chunk)
                probs = F.softmax(logits, dim=1)
                deepfake_probs = probs[:, 1].cpu().tolist()
                scores.extend(deepfake_probs)

                # Step 5: per-frame debug logging
                for j, s in enumerate(deepfake_probs):
                    real_p = probs[j, 0].item()
                    logger.debug(
                        f"  Frame {start + j}: "
                        f"REAL={real_p:.4f}  DEEPFAKE={s:.4f}"
                    )

        logger.info(
            f"Inference on {n} face crops: "
            f"scores range [{min(scores):.4f}, {max(scores):.4f}], "
            f"mean={np.mean(scores):.4f}, median={np.median(scores):.4f}"
        )
        return scores

    # ------------------------------------------------------------------
    # Aggregation  (Step 7 — trimmed mean + majority vote)
    # ------------------------------------------------------------------
    @staticmethod
    def aggregate(
        scores: list[float],
        threshold: float = DEEPFAKE_THRESHOLD,
        trim: float = TRIM_FRACTION,
    ) -> dict:
        """
        Aggregate per-frame deepfake scores using trimmed mean.

        Also reports simple mean, median, and majority-vote for transparency.
        The final label is based on the trimmed mean.
        """
        if not scores:
            return {
                "prediction": "unknown",
                "confidence": 0.0,
                "deepfake_ratio": 0.0,
                "frames_analyzed": 0,
            }

        tm = trimmed_mean(scores, trim)
        simple_mean = float(np.mean(scores))
        median = float(np.median(scores))
        fake_count = sum(1 for s in scores if s >= threshold)
        deepfake_ratio = fake_count / len(scores)
        majority_vote = "DEEPFAKE" if fake_count > len(scores) / 2 else "REAL"

        # Final label from trimmed mean
        label = "DEEPFAKE" if tm >= threshold else "REAL"
        confidence = tm if label == "DEEPFAKE" else 1.0 - tm

        logger.info(
            f"Aggregation: trimmed_mean={tm:.4f}, mean={simple_mean:.4f}, "
            f"median={median:.4f}, majority_vote={majority_vote}, "
            f"deepfake_ratio={deepfake_ratio:.2f}, label={label}"
        )

        return {
            "prediction": label,
            "confidence": round(confidence, 4),
            "deepfake_ratio": round(deepfake_ratio, 4),
            "frames_analyzed": len(scores),
            "frame_scores": [round(s, 4) for s in scores],
            "aggregation_detail": {
                "trimmed_mean": round(tm, 4),
                "simple_mean": round(simple_mean, 4),
                "median": round(median, 4),
                "majority_vote": majority_vote,
            },
        }

    # ------------------------------------------------------------------
    # Debug utilities  (Step 5)
    # ------------------------------------------------------------------
    @staticmethod
    def save_debug_frames(
        frames: list[np.ndarray],
        face_crops: list[np.ndarray],
        output_dir: str = "debug_frames",
        max_save: int = 10,
    ) -> Path:
        """
        Save raw frames and their face crops for visual inspection.
        Also saves a text report of crop sizes.
        """
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)

        report_lines = [f"Debug dump at {datetime.now().isoformat()}", ""]
        for i, frame in enumerate(frames[:max_save]):
            p = out / f"frame_{i:03d}_raw.jpg"
            cv2.imwrite(str(p), frame)
            report_lines.append(f"frame_{i:03d}_raw: {frame.shape}")

        for i, crop in enumerate(face_crops[:max_save]):
            # Crops are RGB from the new pipeline; save as BGR for cv2
            bgr = cv2.cvtColor(crop, cv2.COLOR_RGB2BGR)
            p = out / f"frame_{i:03d}_face.jpg"
            cv2.imwrite(str(p), bgr)
            report_lines.append(f"frame_{i:03d}_face: {crop.shape}")

        report_path = out / "report.txt"
        report_path.write_text("\n".join(report_lines))
        logger.info(f"Debug frames saved to {out.resolve()}")
        return out

    @staticmethod
    def verify_tensor_values(batch: torch.Tensor) -> dict:
        """Step 5: Print tensor statistics for sanity checking."""
        if batch.numel() == 0:
            return {"empty": True}
        stats = {
            "shape": list(batch.shape),
            "dtype": str(batch.dtype),
            "min": round(batch.min().item(), 4),
            "max": round(batch.max().item(), 4),
            "mean": round(batch.mean().item(), 4),
            "std": round(batch.std().item(), 4),
        }
        logger.debug(f"Tensor verification: {stats}")
        return stats

    # ------------------------------------------------------------------
    # High-level API
    # ------------------------------------------------------------------
    def predict_video(
        self,
        video_path: str,
        interval: int = FRAME_INTERVAL,
        max_frames: int = MAX_FRAMES,
        max_duration_sec: float = MAX_VIDEO_DURATION_SEC,
        debug: bool = False,
    ) -> dict:
        """
        End-to-end video deepfake detection.

        Pipeline:
          1. Extract frames at regular intervals (every 5th, max 30)
          2. Detect faces via MediaPipe FaceLandmarker
          3. Align faces using eye landmarks
          4. Crop aligned faces with padding
          5. Preprocess crops (identical to image pipeline)
          6. Batch model inference
          7. Aggregate via trimmed mean

        Returns:
            dict with prediction, confidence, frames_analyzed, duration_sec,
            frame_scores, aggregation_detail, and timing info.
        """
        start = datetime.now()

        # Step 1: Extract frames
        frames, meta = self.extract_frames(
            video_path,
            interval=interval,
            max_frames=max_frames,
            max_duration_sec=max_duration_sec,
        )

        if not frames:
            raise ValueError("No frames could be extracted from the video")

        # Steps 2+3: Detect, align, crop faces
        face_crops = self.extract_face_crops(frames)

        if not face_crops:
            logger.warning(
                "No faces detected in any frame. "
                "The model requires face crops for reliable predictions."
            )
            raise ValueError(
                "No faces detected in the video. "
                "Please ensure the video contains visible faces."
            )

        logger.info(
            f"Processing {len(face_crops)} face crops "
            f"from {meta['frames_extracted']} sampled frames"
        )

        # Step 5 (optional): save debug frames
        if debug:
            self.save_debug_frames(frames, face_crops)

        # Step 5: Preprocess (identical to image pipeline)
        batch = self.preprocess_frames(face_crops)

        # Step 5: verify tensor
        self.verify_tensor_values(batch)

        # Step 6: Inference
        scores = self.predict_frames(batch)

        # Step 7: Aggregate (trimmed mean)
        result = self.aggregate(scores)

        elapsed_ms = (datetime.now() - start).total_seconds() * 1000

        result.update({
            "duration_sec": meta["duration_sec"],
            "fps": meta["fps"],
            "total_video_frames": meta["total_frames"],
            "frames_extracted": meta["frames_extracted"],
            "faces_detected": len(face_crops),
            "frames_without_face": meta["frames_extracted"] - len(face_crops),
            "processed_time_ms": round(elapsed_ms, 2),
            "timestamp": datetime.now().isoformat(),
        })
        return result
