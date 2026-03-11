"""
Configuration settings for the deepfake detection system.
This file centralizes all hyperparameters and paths for easy modification.
"""

import os
from pathlib import Path

# ==================== PROJECT PATHS ====================
# Get the root directory of the project
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
MODELS_DIR = PROJECT_ROOT / "models"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"

# Archive dataset (140k Real vs Fake Faces)
ARCHIVE_DATA_DIR = PROJECT_ROOT / "archive" / "real_vs_fake" / "real-vs-fake"

# Create directories if they don't exist
for directory in [RAW_DATA_DIR, PROCESSED_DATA_DIR, MODELS_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# ==================== DATA CONFIGURATION ====================
# Image preprocessing settings
IMAGE_SIZE = 224  # Standard input size for EfficientNet-B0
MEAN = [0.485, 0.456, 0.406]  # ImageNet normalization mean
STD = [0.229, 0.224, 0.225]   # ImageNet normalization std

# Dataset split ratios
TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15

# Data augmentation settings
AUGMENT_ROTATION = 15  # degrees
AUGMENT_BRIGHTNESS = 0.2
AUGMENT_CONTRAST = 0.2

# ==================== MODEL CONFIGURATION ====================
# Model architecture
MODEL_NAME = "efficientnet_b0"
NUM_CLASSES = 2  # Real (0) vs Deepfake (1)
PRETRAINED = True  # Use pre-trained ImageNet weights

# Model paths
PRETRAINED_MODEL_PATH = MODELS_DIR / "efficientnet_b0_pretrained.pth"
BEST_MODEL_PATH = MODELS_DIR / "deepfake_detector_best.pth"
MODEL_METADATA_PATH = MODELS_DIR / "model_metadata.json"

# ==================== TRAINING CONFIGURATION ====================
# Training hyperparameters
BATCH_SIZE = 32
LEARNING_RATE = 0.001
WEIGHT_DECAY = 1e-5
NUM_EPOCHS = 50
EARLY_STOPPING_PATIENCE = 5  # Stop if no improvement for N epochs

# Device configuration (GPU if available, else CPU)
DEVICE = "cuda" if __import__("torch").cuda.is_available() else "cpu"

# Optimizer settings
OPTIMIZER = "adam"  # Options: "adam", "sgd"
MOMENTUM = 0.9
SCHEDULER = "cosine"  # Learning rate scheduler: "cosine", "step", or None

# ==================== LOSS & METRICS ====================
LOSS_FUNCTION = "bcewithlogits"  # Binary cross-entropy with logits
POSITIVE_WEIGHT = 1.0  # Weight for positive class (deepfake)

# ==================== INFERENCE CONFIGURATION ====================
# Prediction settings
CONFIDENCE_THRESHOLD = 0.5  # Prediction threshold for binary classification
MIN_CONFIDENCE = 0.70  # Minimum confidence to display result (optional)

# Heatmap settings
HEATMAP_ALPHA = 0.5  # Transparency of heatmap overlay
HEATMAP_COLORMAP = "jet"  # Matplotlib colormap

# ==================== LOGGING ====================
LOG_LEVEL = "INFO"  # Options: "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
LOG_FILE = PROJECT_ROOT / "logs" / "deepfake_detection.log"

# Create logs directory
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

# ==================== API CONFIGURATION ====================
API_HOST = "0.0.0.0"
API_PORT = 8000
API_WORKERS = 1
DEBUG_MODE = True  # Set to False in production

# Maximum upload file size (in MB)
MAX_UPLOAD_SIZE = 10  # MB

# ==================== DATASET URLS ====================
# URLs for downloading datasets (for reference)
FACEFORENSICS_URL = "https://github.com/ondyari/FaceForensics/blob/master/README.md"
DFDC_URL = "https://www.kaggle.com/competitions/deepfake-detection-challenge"

# ==================== CLASS MAPPING ====================
CLASS_NAMES = {
    0: "REAL",
    1: "DEEPFAKE"
}

# Reverse mapping
CLASS_TO_IDX = {v: k for k, v in CLASS_NAMES.items()}

# ==================== EXPERIMENT SETTINGS ====================
# For reproducibility
RANDOM_SEED = 42
DETERMINISTIC = True  # Set all seeds for reproducibility
