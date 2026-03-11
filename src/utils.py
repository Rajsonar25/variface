"""
Utility functions for the deepfake detection system.
Includes image processing, model saving/loading, and helper functions.
"""

import json
import logging
import os
import numpy as np
import cv2
import torch
import torch.nn as nn
from pathlib import Path
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ==================== IMAGE PROCESSING ====================

def load_image(image_path, size=(224, 224)):
    """
    Load and preprocess an image.
    
    Args:
        image_path (str): Path to the image file
        size (tuple): Target image size (height, width)
    
    Returns:
        np.ndarray: Loaded image in RGB format
    
    Example:
        >>> img = load_image("test.jpg")
        >>> print(img.shape)  # (224, 224, 3)
    """
    try:
        # Load image using OpenCV (reads as BGR)
        img = cv2.imread(str(image_path))
        
        if img is None:
            logger.error(f"Failed to load image: {image_path}")
            return None
        
        # Convert BGR to RGB
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        
        # Resize to target size
        img = cv2.resize(img, size)
        
        logger.debug(f"Image loaded: {image_path}, Shape: {img.shape}")
        return img
    
    except Exception as e:
        logger.error(f"Error loading image {image_path}: {str(e)}")
        return None


def preprocess_image(image, mean=None, std=None):
    """
    Preprocess image for model inference.
    - Normalize pixel values to [0, 1]
    - Standardize using ImageNet mean and std
    - Convert to tensor
    
    Args:
        image (np.ndarray): Image array (H, W, C), values [0, 255]
        mean (list): Normalization mean [default: ImageNet mean]
        std (list): Normalization std [default: ImageNet std]
    
    Returns:
        torch.Tensor: Preprocessed image tensor (1, C, H, W)
    
    Example:
        >>> img = load_image("test.jpg")
        >>> tensor = preprocess_image(img)
        >>> print(tensor.shape)  # torch.Size([1, 3, 224, 224])
    """
    # Default ImageNet normalization values
    if mean is None:
        mean = [0.485, 0.456, 0.406]
    if std is None:
        std = [0.229, 0.224, 0.225]
    
    # Convert to float and normalize to [0, 1]
    image = image.astype(np.float32) / 255.0
    
    # Normalize using ImageNet statistics
    for i in range(3):  # RGB channels
        image[:, :, i] = (image[:, :, i] - mean[i]) / std[i]
    
    # Convert HWC to CHW (PyTorch format)
    image = np.transpose(image, (2, 0, 1))
    
    # Add batch dimension
    image_tensor = torch.from_numpy(image).unsqueeze(0)
    
    return image_tensor


def denormalize_image(tensor, mean=None, std=None):
    """
    Reverse normalization for visualization.
    
    Args:
        tensor (torch.Tensor): Normalized image tensor (C, H, W)
        mean (list): Normalization mean used
        std (list): Normalization std used
    
    Returns:
        np.ndarray: Denormalized image (H, W, C), values [0, 255]
    """
    if mean is None:
        mean = [0.485, 0.456, 0.406]
    if std is None:
        std = [0.229, 0.224, 0.225]
    
    # Convert to numpy
    image = tensor.cpu().numpy()
    
    # Remove batch dimension if present
    if image.ndim == 4:
        image = image[0]
    
    # Reverse normalization
    for i in range(3):
        image[i] = image[i] * std[i] + mean[i]
    
    # Convert CHW to HWC
    image = np.transpose(image, (1, 2, 0))
    
    # Clip values to [0, 1] and convert to [0, 255]
    image = np.clip(image, 0, 1)
    image = (image * 255).astype(np.uint8)
    
    return image


# ==================== MODEL MANAGEMENT ====================

def save_model(model, model_path, optimizer=None, epoch=None, loss=None):
    """
    Save model checkpoint.
    
    Args:
        model (nn.Module): PyTorch model
        model_path (str): Path to save the model
        optimizer (Optimizer): Optimizer state
        epoch (int): Current epoch number
        loss (float): Loss value
    
    Returns:
        bool: True if successful, False otherwise
    
    Example:
        >>> save_model(model, "models/best.pth", optimizer, epoch=10, loss=0.25)
    """
    try:
        checkpoint = {
            'model_state_dict': model.state_dict(),
            'epoch': epoch,
            'loss': loss,
        }
        
        if optimizer is not None:
            checkpoint['optimizer_state_dict'] = optimizer.state_dict()
        
        # Ensure directory exists
        Path(model_path).parent.mkdir(parents=True, exist_ok=True)
        
        torch.save(checkpoint, model_path)
        logger.info(f"✅ Model saved to: {model_path}")
        return True
    
    except Exception as e:
        logger.error(f"❌ Error saving model: {str(e)}")
        return False


def load_model(model, model_path, optimizer=None, device='cpu'):
    """
    Load model checkpoint.
    
    Args:
        model (nn.Module): PyTorch model
        model_path (str): Path to model checkpoint
        optimizer (Optimizer): Optimizer to load state into (optional)
        device (str): Device to load model to
    
    Returns:
        tuple: (model, loaded_info) where loaded_info is a dict with epoch, loss, etc.
    
    Example:
        >>> model, info = load_model(model, "models/best.pth")
        >>> print(f"Loaded model from epoch {info['epoch']}")
    """
    try:
        checkpoint = torch.load(model_path, map_location=device)
        model.load_state_dict(checkpoint['model_state_dict'])
        
        info = {
            'epoch': checkpoint.get('epoch', None),
            'loss': checkpoint.get('loss', None),
        }
        
        if optimizer is not None and 'optimizer_state_dict' in checkpoint:
            optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        
        logger.info(f"✅ Model loaded from: {model_path}")
        return model, info
    
    except Exception as e:
        logger.error(f"❌ Error loading model: {str(e)}")
        return model, {'epoch': None, 'loss': None}


def save_model_metadata(metadata, metadata_path):
    """
    Save model metadata (accuracy, parameters, etc.) to JSON.
    
    Args:
        metadata (dict): Metadata dictionary
        metadata_path (str): Path to save JSON file
    
    Returns:
        bool: True if successful
    """
    try:
        Path(metadata_path).parent.mkdir(parents=True, exist_ok=True)
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=4)
        logger.info(f"✅ Metadata saved to: {metadata_path}")
        return True
    except Exception as e:
        logger.error(f"❌ Error saving metadata: {str(e)}")
        return False


def load_model_metadata(metadata_path):
    """
    Load model metadata from JSON.
    
    Args:
        metadata_path (str): Path to metadata JSON file
    
    Returns:
        dict: Metadata dictionary
    """
    try:
        with open(metadata_path, 'r') as f:
            metadata = json.load(f)
        logger.info(f"✅ Metadata loaded from: {metadata_path}")
        return metadata
    except Exception as e:
        logger.error(f"❌ Error loading metadata: {str(e)}")
        return {}


# ==================== TENSOR UTILITIES ====================

def tensor_to_image(tensor):
    """
    Convert a PyTorch tensor to numpy image array for visualization.
    
    Args:
        tensor (torch.Tensor): Image tensor (C, H, W) or (B, C, H, W)
    
    Returns:
        np.ndarray: Image array (H, W, C), values [0, 255]
    """
    # Detach from graph and move to CPU
    if tensor.is_cuda:
        tensor = tensor.cpu()
    
    tensor = tensor.detach()
    
    # Remove batch dimension if present
    if tensor.ndim == 4:
        tensor = tensor[0]
    
    # Convert CHW to HWC
    tensor = tensor.permute(1, 2, 0).numpy()
    
    # Ensure values are in [0, 255]
    tensor = np.clip(tensor, 0, 1)
    tensor = (tensor * 255).astype(np.uint8)
    
    return tensor


def get_model_info(model):
    """
    Get model information (number of parameters, trainable params, etc.).
    
    Args:
        model (nn.Module): PyTorch model
    
    Returns:
        dict: Model information
    """
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    non_trainable_params = total_params - trainable_params
    
    return {
        'total_parameters': total_params,
        'trainable_parameters': trainable_params,
        'non_trainable_parameters': non_trainable_params,
        'model_size_mb': total_params * 4 / (1024 ** 2),  # Approximate size in MB
    }


# ==================== FILE OPERATIONS ====================

def get_image_files(directory, extensions=('.jpg', '.jpeg', '.png', '.bmp')):
    """
    Get all image files from a directory.
    
    Args:
        directory (str): Directory path
        extensions (tuple): Image file extensions to search for
    
    Returns:
        list: List of image file paths
    """
    image_files = []
    
    for ext in extensions:
        image_files.extend(Path(directory).glob(f'*{ext}'))
        image_files.extend(Path(directory).glob(f'*{ext.upper()}'))
    
    return sorted(image_files)


def validate_image_file(file_path, max_size_mb=10):
    """
    Validate if file is a valid image and within size limits.
    
    Args:
        file_path (str): Path to image file
        max_size_mb (int): Maximum file size in MB
    
    Returns:
        tuple: (is_valid, error_message)
    """
    # Check if file exists
    if not os.path.exists(file_path):
        return False, "File not found"
    
    # Check file extension
    valid_extensions = ['.jpg', '.jpeg', '.png', '.bmp', '.gif']
    if Path(file_path).suffix.lower() not in valid_extensions:
        return False, "Invalid file format. Supported: JPG, PNG, BMP, GIF"
    
    # Check file size
    file_size_mb = os.path.getsize(file_path) / (1024 ** 2)
    if file_size_mb > max_size_mb:
        return False, f"File too large. Max size: {max_size_mb}MB, Got: {file_size_mb:.2f}MB"
    
    # Try to load image
    img = cv2.imread(file_path)
    if img is None:
        return False, "Failed to read image file"
    
    return True, "Valid"


# ==================== LOGGING HELPERS ====================

def log_training_metrics(epoch, loss, metrics):
    """
    Log training metrics in a formatted way.
    
    Args:
        epoch (int): Current epoch
        loss (float): Loss value
        metrics (dict): Dictionary of metrics
    """
    msg = f"Epoch {epoch:3d} | Loss: {loss:.4f}"
    for key, value in metrics.items():
        msg += f" | {key}: {value:.4f}"
    logger.info(msg)


def create_summary(model_info, training_history, test_metrics):
    """
    Create a summary of training results.
    
    Args:
        model_info (dict): Model information
        training_history (dict): Training history
        test_metrics (dict): Test metrics
    
    Returns:
        str: Formatted summary
    """
    summary = f"""
    ╔════════════════════════════════════════════╗
    ║     DEEPFAKE DETECTION MODEL SUMMARY       ║
    ╚════════════════════════════════════════════╝
    
    📊 MODEL INFORMATION:
    ├─ Total Parameters: {model_info['total_parameters']:,}
    ├─ Trainable Parameters: {model_info['trainable_parameters']:,}
    ├─ Model Size: {model_info['model_size_mb']:.2f} MB
    
    🎯 TEST METRICS:
    ├─ Accuracy: {test_metrics.get('accuracy', 0):.4f}
    ├─ Precision: {test_metrics.get('precision', 0):.4f}
    ├─ Recall: {test_metrics.get('recall', 0):.4f}
    ├─ F1-Score: {test_metrics.get('f1', 0):.4f}
    
    🕐 TIMESTAMP: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    """
    
    return summary


if __name__ == "__main__":
    print("✅ Utility functions loaded successfully!")
