"""
Sanity Test — Step 9

Extract a single frame from a video, run it through:
  1. The IMAGE inference pipeline  (DeepfakePredictor.predict)
  2. The VIDEO inference pipeline  (VideoDeepfakePredictor face-detect → preprocess → predict_frames)

Both should produce **similar** predictions.

Usage:
    python tests/test_pipeline_sanity.py <video_path> [--debug]
"""

import sys
import os
import argparse
import logging
import tempfile

import cv2
import numpy as np

# Ensure project root is on path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.config import IMAGE_SIZE, CLASS_NAMES
from src.inference import DeepfakePredictor
from src.video_inference import (
    VideoDeepfakePredictor,
    detect_align_crop_faces,
)


def extract_first_face_frame(video_path: str) -> str | None:
    """
    Open a video, find the first frame with a detectable face,
    save it as a temp .jpg, and return its path.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open video: {video_path}")
        return None

    idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        crops = detect_align_crop_faces(frame)
        if crops:
            # Save the full frame (not the crop) as an image
            tmp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
            # detect_align_crop_faces returns RGB; save via cv2 as BGR
            bgr_crop = cv2.cvtColor(crops[0], cv2.COLOR_RGB2BGR)
            cv2.imwrite(tmp.name, bgr_crop)
            cap.release()
            print(f"[INFO] Found face at frame {idx}, saved to {tmp.name}")
            return tmp.name
        idx += 1

    cap.release()
    print("[ERROR] No face detected in any frame of the video")
    return None


def run_sanity_test(video_path: str, debug: bool = False):
    print("=" * 60)
    print("  PIPELINE SANITY TEST")
    print("=" * 60)
    print(f"Video: {video_path}")
    print()

    # --- 1. Extract a face crop → save as image ---
    print("[Step 1] Extracting first face from video...")
    face_image_path = extract_first_face_frame(video_path)
    if face_image_path is None:
        print("[FAIL] Cannot proceed without a face.")
        return False

    # --- 2. Image pipeline ---
    print("\n[Step 2] Running IMAGE pipeline on the extracted face...")
    img_predictor = DeepfakePredictor()
    img_result = img_predictor.predict(face_image_path, return_probabilities=True)
    if img_result is None:
        print("[FAIL] Image predictor returned None.")
        return False
    img_label = img_result["label"]
    img_conf = img_result["confidence"]
    img_probs = img_result.get("probabilities", {})
    print(f"  Image pipeline → {img_label} (confidence={img_conf:.4f})")
    print(f"  Probabilities: {img_probs}")

    # --- 3. Video pipeline ---
    print("\n[Step 3] Running VIDEO pipeline on the full video...")
    vid_predictor = VideoDeepfakePredictor(predictor=img_predictor)
    vid_result = vid_predictor.predict_video(video_path, debug=debug)
    vid_label = vid_result["prediction"]
    vid_conf = vid_result["confidence"]
    vid_agg = vid_result.get("aggregation_detail", {})
    print(f"  Video pipeline → {vid_label} (confidence={vid_conf:.4f})")
    print(f"  Frames analyzed: {vid_result['frames_analyzed']}")
    print(f"  Faces detected: {vid_result['faces_detected']}")
    print(f"  Frame scores: {vid_result['frame_scores']}")
    if vid_agg:
        print(f"  Aggregation: trimmed_mean={vid_agg.get('trimmed_mean')}, "
              f"mean={vid_agg.get('simple_mean')}, "
              f"median={vid_agg.get('median')}, "
              f"majority_vote={vid_agg.get('majority_vote')}")

    # --- 4. Compare ---
    print("\n[Step 4] Comparison:")
    match = img_label == vid_label
    img_deepfake_prob = img_probs.get("DEEPFAKE", 0.0)
    vid_trimmed_mean = vid_agg.get("trimmed_mean", 0.0) if vid_agg else 0.0
    diff = abs(img_deepfake_prob - vid_trimmed_mean)

    print(f"  Image deepfake prob : {img_deepfake_prob:.4f}")
    print(f"  Video trimmed mean  : {vid_trimmed_mean:.4f}")
    print(f"  Difference          : {diff:.4f}")
    print(f"  Labels match        : {'YES' if match else 'NO'}")

    if match and diff < 0.2:
        print("\n[PASS] Pipelines are consistent.")
    elif match:
        print("\n[WARN] Labels match but scores differ significantly (>0.2).")
    else:
        print("\n[FAIL] Labels disagree — investigate the pipeline.")

    # Cleanup
    try:
        os.unlink(face_image_path)
    except OSError:
        pass

    return match


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline sanity test")
    parser.add_argument("video", help="Path to a video file")
    parser.add_argument("--debug", action="store_true",
                        help="Save debug frames to debug_frames/")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )

    ok = run_sanity_test(args.video, debug=args.debug)
    sys.exit(0 if ok else 1)
