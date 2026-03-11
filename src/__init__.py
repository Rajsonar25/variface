"""
Deepfake Detection System - Source Package
Main package containing all ML components
"""

__version__ = "1.0.0"
__author__ = "Deepfake Detection Team"
__all__ = [
    "config",
    "model",
    "inference",
    "utils",
    "video_inference",
]

import logging

# Configure logging for the package
logging.basicConfig(
    level=logging.INFO,
    format='%(name)s - %(levelname)s - %(message)s'
)
