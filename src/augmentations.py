"""
Data augmentation pipelines for deepfake detection training.

Provides albumentations Compose pipelines that simulate real-world
degradations: JPEG compression, motion blur, brightness/contrast shifts,
Gaussian noise, and random crops.  These improve generalisation from
synthetic datasets to real-world phone/webcam footage.

Usage:
    from augmentations import get_train_transforms, get_val_transforms
    train_tf = get_train_transforms()
    val_tf   = get_val_transforms()
"""

import albumentations as A
from albumentations.pytorch import ToTensorV2

try:
    from .config import IMAGE_SIZE, MEAN, STD
except ImportError:
    from config import IMAGE_SIZE, MEAN, STD


def get_train_transforms(image_size: int = IMAGE_SIZE) -> A.Compose:
    """
    Training augmentation pipeline.

    Augmentations are chosen to mimic the degradation profile of
    real-world videos (phone cameras, social-media re-encoding, etc.):

    - **RandomResizedCrop** — random scale + aspect ratio crop
    - **HorizontalFlip** — faces can be mirrored
    - **ColorJitter** — brightness, contrast, saturation, hue shifts
    - **GaussianBlur** — simulates out-of-focus frames
    - **GaussNoise** — sensor noise
    - **ImageCompression** — JPEG artefacts (quality 30-95)
    - **MotionBlur** — simulates camera/head motion
    - **CoarseDropout** — random rectangular occlusions (masks, hands)
    - **ShiftScaleRotate** — slight spatial perturbation
    """
    return A.Compose([
        A.RandomResizedCrop(
            size=(image_size, image_size),
            scale=(0.8, 1.0),
            ratio=(0.9, 1.1),
            p=0.5,
        ),
        A.HorizontalFlip(p=0.5),
        A.OneOf([
            A.ColorJitter(
                brightness=0.3, contrast=0.3,
                saturation=0.2, hue=0.05, p=1.0,
            ),
            A.RandomBrightnessContrast(
                brightness_limit=0.3, contrast_limit=0.3, p=1.0,
            ),
        ], p=0.6),
        A.OneOf([
            A.GaussianBlur(blur_limit=(3, 7), p=1.0),
            A.MotionBlur(blur_limit=(3, 7), p=1.0),
        ], p=0.3),
        A.GaussNoise(std_range=(0.01, 0.03), p=0.3),
        A.ImageCompression(quality_range=(30, 95), p=0.4),
        A.ShiftScaleRotate(
            shift_limit=0.05, scale_limit=0.05,
            rotate_limit=10, border_mode=0, p=0.3,
        ),
        A.CoarseDropout(
            num_holes_range=(1, 3),
            hole_height_range=(int(image_size * 0.05), int(image_size * 0.15)),
            hole_width_range=(int(image_size * 0.05), int(image_size * 0.15)),
            p=0.2,
        ),
        # --- Normalise + convert to tensor ---
        A.Resize(image_size, image_size),
        A.Normalize(mean=MEAN, std=STD),
        ToTensorV2(),
    ])


def get_val_transforms(image_size: int = IMAGE_SIZE) -> A.Compose:
    """Validation / test transform — deterministic resize + normalise."""
    return A.Compose([
        A.Resize(image_size, image_size),
        A.Normalize(mean=MEAN, std=STD),
        ToTensorV2(),
    ])
