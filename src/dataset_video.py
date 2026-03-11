"""
Video-based Deepfake Dataset Loader.

Provides two workflows:
  1. **Offline extraction** — ``prepare_dataset_from_videos()`` walks a video
     directory tree, extracts frames, detects/aligns/crops faces, and saves
     them as images ready for the standard image-based training pipeline.
  2. **On-the-fly loading** — ``DeepfakeVideoDataset`` is a PyTorch Dataset
     that loads pre-extracted face crops from disk and applies augmentations.

Expected directory layout for videos:
    data/videos/real/*.mp4
    data/videos/fake/*.mp4

Expected directory layout for extracted faces (output of step 1):
    data/faces/{train,val,test}/{real,fake}/*.jpg
"""

import csv
import logging
import math
import os
import random
from pathlib import Path

import cv2
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
from tqdm import tqdm

try:
    from .config import (
        IMAGE_SIZE, MEAN, STD, BATCH_SIZE, RANDOM_SEED,
        PROJECT_ROOT, DATA_DIR,
    )
except ImportError:
    from config import (
        IMAGE_SIZE, MEAN, STD, BATCH_SIZE, RANDOM_SEED,
        PROJECT_ROOT, DATA_DIR,
    )

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
VIDEOS_DIR = DATA_DIR / "videos"
FACES_DIR = DATA_DIR / "faces"

# Frame sampling settings
FRAME_INTERVAL = 5        # take every Nth frame
MAX_FRAMES_PER_VIDEO = 30  # cap per video
VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}

# Train / val / test split ratios
TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15


# ===================================================================
# 1. Offline face extraction from videos
# ===================================================================

def _extract_frames(video_path: str, interval: int = FRAME_INTERVAL,
                    max_frames: int = MAX_FRAMES_PER_VIDEO) -> list[np.ndarray]:
    """Sample BGR frames from a video file."""
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        logger.warning(f"Cannot open video: {video_path}")
        return []

    frames: list[np.ndarray] = []
    idx = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if idx % interval == 0:
            frames.append(frame)
            if len(frames) >= max_frames:
                break
        idx += 1

    cap.release()
    return frames


def _detect_and_crop_face(frame_bgr: np.ndarray) -> list[np.ndarray]:
    """
    Detect, align, and crop faces from a single BGR frame.
    Re-uses the MediaPipe + DNN fallback pipeline from video_inference.
    Returns list of RGB face crops resized to IMAGE_SIZE×IMAGE_SIZE.
    """
    try:
        from .video_inference import detect_align_crop_faces, _detect_faces_dnn
    except ImportError:
        from video_inference import detect_align_crop_faces, _detect_faces_dnn

    crops = detect_align_crop_faces(frame_bgr)
    if not crops:
        crops = _detect_faces_dnn(frame_bgr)
    if not crops:
        return []

    resized: list[np.ndarray] = []
    for crop in crops:
        face = cv2.resize(crop, (IMAGE_SIZE, IMAGE_SIZE))
        resized.append(face)  # RGB uint8
    return resized


def prepare_dataset_from_videos(
    videos_dir: str | Path | None = None,
    output_dir: str | Path | None = None,
    frame_interval: int = FRAME_INTERVAL,
    max_frames: int = MAX_FRAMES_PER_VIDEO,
    seed: int = RANDOM_SEED,
) -> dict:
    """
    Walk ``videos_dir/{real,fake}/`` → extract frames → detect/align/crop
    faces → split into train/val/test → save as JPEG images + CSV metadata.

    Returns:
        dict with counts per split and category.
    """
    videos_dir = Path(videos_dir) if videos_dir else VIDEOS_DIR
    output_dir = Path(output_dir) if output_dir else FACES_DIR

    random.seed(seed)
    np.random.seed(seed)

    stats: dict[str, int] = {}

    for category in ("real", "fake"):
        cat_dir = videos_dir / category
        if not cat_dir.exists():
            logger.warning(f"Video directory not found: {cat_dir}")
            continue

        video_files = sorted(
            p for p in cat_dir.iterdir()
            if p.suffix.lower() in VIDEO_EXTENSIONS
        )
        logger.info(f"Found {len(video_files)} {category} videos in {cat_dir}")

        # Collect all face crops per video (keep them grouped for splitting)
        all_crops: list[np.ndarray] = []
        video_ids: list[str] = []   # track source video per crop

        for vpath in tqdm(video_files, desc=f"Extracting faces ({category})"):
            frames = _extract_frames(vpath, frame_interval, max_frames)
            for frame in frames:
                faces = _detect_and_crop_face(frame)
                for face in faces:
                    all_crops.append(face)
                    video_ids.append(vpath.stem)

        logger.info(f"  Extracted {len(all_crops)} face crops from {category} videos")

        # Shuffle and split
        indices = list(range(len(all_crops)))
        random.shuffle(indices)

        n = len(indices)
        n_train = int(n * TRAIN_RATIO)
        n_val = int(n * VAL_RATIO)

        split_map = {
            "train": indices[:n_train],
            "val": indices[n_train:n_train + n_val],
            "test": indices[n_train + n_val:],
        }

        for split, idxs in split_map.items():
            split_dir = output_dir / split / category
            split_dir.mkdir(parents=True, exist_ok=True)
            for i, idx in enumerate(idxs):
                fname = f"{category}_{video_ids[idx]}_{i:05d}.jpg"
                out_path = split_dir / fname
                bgr = cv2.cvtColor(all_crops[idx], cv2.COLOR_RGB2BGR)
                cv2.imwrite(str(out_path), bgr)

            key = f"{split}_{category}"
            stats[key] = len(idxs)
            logger.info(f"  {split}/{category}: {len(idxs)} images saved")

    # Generate CSV metadata files (compatible with existing training pipeline)
    _generate_metadata_csvs(output_dir)

    logger.info(f"Dataset extraction complete → {output_dir}")
    return stats


def _generate_metadata_csvs(faces_dir: Path) -> None:
    """Create train_metadata.csv, val_metadata.csv, test_metadata.csv."""
    label_map = {"real": 0, "fake": 1}

    for split in ("train", "val", "test"):
        rows: list[dict] = []
        split_dir = faces_dir / split
        if not split_dir.exists():
            continue
        for category in ("real", "fake"):
            cat_dir = split_dir / category
            if not cat_dir.exists():
                continue
            for img_path in sorted(cat_dir.glob("*.jpg")):
                rows.append({
                    "image_path": str(img_path),
                    "label": category,
                    "label_id": label_map[category],
                })

        csv_path = faces_dir / f"{split}_metadata.csv"
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["image_path", "label", "label_id"])
            writer.writeheader()
            writer.writerows(rows)

        logger.info(f"  Wrote {csv_path} ({len(rows)} entries)")


# ===================================================================
# 2. PyTorch Dataset — loads pre-extracted face crops
# ===================================================================

class DeepfakeVideoDataset(Dataset):
    """
    PyTorch Dataset that loads face crops from a directory tree:

        root/{real,fake}/*.jpg

    Applies optional albumentations-style transforms.

    Args:
        root_dir:  Path to the split directory (e.g. ``data/faces/train``).
        transform: An albumentations ``Compose`` pipeline, or ``None``
                   for simple resize + ImageNet normalisation.
    """

    IMAGE_EXTENSIONS = {"*.jpg", "*.jpeg", "*.png", "*.bmp"}

    def __init__(self, root_dir: str | Path, transform=None):
        self.root_dir = Path(root_dir)
        self.transform = transform
        self.samples: list[tuple[Path, int]] = []  # (path, label)

        label_map = {"real": 0, "fake": 1}
        for category, label in label_map.items():
            cat_dir = self.root_dir / category
            if not cat_dir.exists():
                continue
            for ext in self.IMAGE_EXTENSIONS:
                for img_path in sorted(cat_dir.glob(ext)):
                    self.samples.append((img_path, label))

        random.shuffle(self.samples)
        logger.info(
            f"DeepfakeVideoDataset: {len(self.samples)} images from {self.root_dir}"
        )

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        img_path, label = self.samples[idx]

        image = cv2.imread(str(img_path))
        if image is None:
            image = np.zeros((IMAGE_SIZE, IMAGE_SIZE, 3), dtype=np.uint8)
        else:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            image = cv2.resize(image, (IMAGE_SIZE, IMAGE_SIZE))

        if self.transform is not None:
            image = self.transform(image=image)["image"]
        else:
            image = _default_normalize(image)

        return image, label


def _default_normalize(image: np.ndarray) -> torch.Tensor:
    """Resize + ImageNet normalize (no augmentation)."""
    image = cv2.resize(image, (IMAGE_SIZE, IMAGE_SIZE))
    image = image.astype(np.float32) / 255.0
    image = (image - np.array(MEAN, dtype=np.float32)) / np.array(STD, dtype=np.float32)
    image = np.transpose(image, (2, 0, 1))  # HWC → CHW
    return torch.from_numpy(image)


# ===================================================================
# 3. Convenience: build DataLoaders for train / val / test
# ===================================================================

def build_dataloaders(
    faces_dir: str | Path | None = None,
    batch_size: int = BATCH_SIZE,
    train_transform=None,
    val_transform=None,
    num_workers: int = 0,
) -> tuple[DataLoader, DataLoader, DataLoader]:
    """
    Build DataLoaders from a directory tree with train/val(or valid)/test splits.

    Supports both ``{train,val,test}/`` and ``{train,valid,test}/`` layouts.

    Args:
        faces_dir:        Root directory (default: ``data/faces``).
        batch_size:       Batch size.
        train_transform:  Albumentations Compose for training set.
        val_transform:    Albumentations Compose for val/test (usually just
                          normalise without augmentation).
        num_workers:      DataLoader workers.

    Returns:
        (train_loader, val_loader, test_loader)
    """
    faces_dir = Path(faces_dir) if faces_dir else FACES_DIR

    # Support both 'val' and 'valid' folder names
    val_dir = faces_dir / "val"
    if not val_dir.exists():
        val_dir = faces_dir / "valid"

    train_ds = DeepfakeVideoDataset(faces_dir / "train", transform=train_transform)
    val_ds = DeepfakeVideoDataset(val_dir, transform=val_transform)
    test_ds = DeepfakeVideoDataset(faces_dir / "test", transform=val_transform)

    train_loader = DataLoader(
        train_ds, batch_size=batch_size, shuffle=True,
        num_workers=num_workers, pin_memory=True,
    )
    val_loader = DataLoader(
        val_ds, batch_size=batch_size, shuffle=False,
        num_workers=num_workers, pin_memory=True,
    )
    test_loader = DataLoader(
        test_ds, batch_size=batch_size, shuffle=False,
        num_workers=num_workers, pin_memory=True,
    )

    logger.info(
        f"DataLoaders: train={len(train_ds)} | val={len(val_ds)} | test={len(test_ds)}"
    )
    return train_loader, val_loader, test_loader


# ===================================================================
# CLI entry-point for offline extraction
# ===================================================================

if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s - %(levelname)s - %(message)s")

    parser = argparse.ArgumentParser(
        description="Extract face crops from deepfake/real video directories."
    )
    parser.add_argument("--videos_dir", type=str, default=str(VIDEOS_DIR),
                        help="Root dir containing real/ and fake/ subfolders of videos.")
    parser.add_argument("--output_dir", type=str, default=str(FACES_DIR),
                        help="Output dir for extracted face images.")
    parser.add_argument("--interval", type=int, default=FRAME_INTERVAL,
                        help="Take every Nth frame.")
    parser.add_argument("--max_frames", type=int, default=MAX_FRAMES_PER_VIDEO,
                        help="Max frames per video.")

    args = parser.parse_args()
    prepare_dataset_from_videos(
        videos_dir=args.videos_dir,
        output_dir=args.output_dir,
        frame_interval=args.interval,
        max_frames=args.max_frames,
    )
