"""
Inference Module for Deepfake Detection
Handles predictions on new images and generates attention heatmaps.
"""

import torch
import torch.nn.functional as F
import cv2
import numpy as np
import logging
from pathlib import Path
from datetime import datetime

try:
    from .config import *
    from .utils import load_image, preprocess_image, load_model, denormalize_image
    from .model import create_model
except ImportError:
    # Fallback for direct script execution: python src/inference.py
    from config import *
    from utils import load_image, preprocess_image, load_model, denormalize_image
    from model import create_model

logger = logging.getLogger(__name__)


class DeepfakePredictor:
    """
    Makes predictions on images and generates heatmaps.
    """
    
    def __init__(self, model_path=None, device=None):
        """
        Initialize predictor with trained model.
        
        Args:
            model_path (str): Path to trained model checkpoint
            device (str): Device to run inference on ('cpu' or 'cuda')
        """
        if device is None:
            device = DEVICE
        
        self.device = device
        
        # Create and load model
        logger.info("🤖 Loading model for inference...")
        self.model = create_model(pretrained=False)
        
        if model_path is None:
            model_path = BEST_MODEL_PATH
        
        self.model, info = load_model(self.model, str(model_path), device=device)
        self.model.eval()
        logger.info("✓ Model loaded successfully")
    
    def predict(self, image_path, return_probabilities=False):
        """
        Make a prediction on a single image.
        
        Args:
            image_path (str): Path to image file
            return_probabilities (bool): Return probability for both classes
        
        Returns:
            dict: Prediction results containing:
                - 'label': Predicted class ('REAL' or 'DEEPFAKE')
                - 'confidence': Confidence score [0-1]
                - 'probabilities': Full probability distribution
                - 'image_path': Original image path
        
        Example:
            >>> predictor = DeepfakePredictor()
            >>> result = predictor.predict('test_image.jpg')
            >>> print(result['label'], result['confidence'])
        """
        # Load and preprocess image
        image = load_image(image_path, size=(IMAGE_SIZE, IMAGE_SIZE))
        
        if image is None:
            logger.error(f"Failed to load image: {image_path}")
            return None
        
        # Store original for heatmap
        original_image = image.copy()
        
        # Preprocess for model
        image_tensor = preprocess_image(image)
        image_tensor = image_tensor.to(self.device)
        
        # Make prediction
        with torch.no_grad():
            logits = self.model(image_tensor)
            probabilities = F.softmax(logits, dim=1)
            confidence, predicted_class = torch.max(probabilities, dim=1)
        
        # Extract results
        predicted_class = predicted_class.item()
        confidence = confidence.item()
        probs = probabilities.cpu().numpy()[0]
        
        # Map to class name
        label = CLASS_NAMES[predicted_class]
        
        result = {
            'label': label,
            'label_id': predicted_class,
            'confidence': confidence,
            'image_path': str(image_path),
            'timestamp': datetime.now().isoformat(),
        }
        
        if return_probabilities:
            result['probabilities'] = {
                CLASS_NAMES[0]: float(probs[0]),
                CLASS_NAMES[1]: float(probs[1])
            }
        
        return result
    
    def predict_with_heatmap(self, image_path, alpha=0.5):
        """
        Make prediction and generate Class Activation Map (CAM) heatmap.
        
        Args:
            image_path (str): Path to image
            alpha (float): Transparency of heatmap overlay [0-1]
        
        Returns:
            dict: Prediction + heatmap image
        """
        # Load image
        image = load_image(image_path, size=(IMAGE_SIZE, IMAGE_SIZE))
        
        if image is None:
            return None
        
        original_image = image.copy()
        
        # Preprocess
        image_tensor = preprocess_image(image)
        image_tensor = image_tensor.to(self.device)
        
        # Forward pass with gradient tracking
        image_tensor.requires_grad_(True)
        
        with torch.enable_grad():
            logits = self.model(image_tensor)
            probabilities = F.softmax(logits, dim=1)
            
            # Get gradient for deepfake class
            deepfake_prob = probabilities[0, 1]
            deepfake_prob.backward()
        
        # Use input-gradient saliency map as a lightweight attention heatmap.
        gradients = image_tensor.grad[0]  # (C, H, W)
        gradients = gradients.abs().mean(dim=0).detach().cpu().numpy()  # (H, W)
        
        # Generate heatmap
        heatmap = gradients
        heatmap = (heatmap - heatmap.min()) / (heatmap.max() - heatmap.min() + 1e-8)
        
        # Resize heatmap to original image size
        heatmap = cv2.resize(heatmap, (IMAGE_SIZE, IMAGE_SIZE))
        
        # Apply colormap
        heatmap_colored = cv2.applyColorMap(
            (heatmap * 255).astype(np.uint8),
            getattr(cv2, f"COLORMAP_{HEATMAP_COLORMAP.upper()}", cv2.COLORMAP_JET)
        )
        
        # Convert to RGB
        heatmap_colored = cv2.cvtColor(heatmap_colored, cv2.COLOR_BGR2RGB)
        
        # Blend with original image
        original_rgb = original_image  # Already in RGB
        blended = cv2.addWeighted(
            original_rgb, 1 - alpha,
            heatmap_colored, alpha,
            0
        )
        
        # Get prediction
        confidence, predicted_class = torch.max(probabilities, dim=1)
        predicted_class = predicted_class.item()
        confidence = confidence.item()
        probs = probabilities.detach().cpu().numpy()[0]
        
        result = {
            'label': CLASS_NAMES[predicted_class],
            'label_id': predicted_class,
            'confidence': confidence,
            'probabilities': {
                CLASS_NAMES[0]: float(probs[0]),
                CLASS_NAMES[1]: float(probs[1])
            },
            'original_image': original_image,
            'heatmap': heatmap,
            'blended_image': blended,
            'image_path': str(image_path),
            'timestamp': datetime.now().isoformat(),
        }
        
        return result
    
    def batch_predict(self, image_dir, verbose=True):
        """
        Make predictions on multiple images in a directory.
        
        Args:
            image_dir (str): Directory containing images
            verbose (bool): Print results
        
        Returns:
            list: List of prediction results
        """
        image_dir = Path(image_dir)
        image_extensions = ('.jpg', '.jpeg', '.png', '.bmp')
        
        # Find all images
        image_files = []
        for ext in image_extensions:
            image_files.extend(image_dir.glob(f'*{ext}'))
            image_files.extend(image_dir.glob(f'*{ext.upper()}'))
        
        image_files = sorted(list(set(image_files)))
        
        if not image_files:
            logger.warning(f"No images found in {image_dir}")
            return []
        
        logger.info(f"📷 Predicting on {len(image_files)} images...")
        
        results = []
        for image_file in image_files:
            result = self.predict(str(image_file), return_probabilities=True)
            if result:
                results.append(result)
                
                if verbose:
                    logger.info(f"  {image_file.name}: {result['label']} ({result['confidence']:.2%})")
        
        return results
    
    def save_prediction_image(self, result, output_path):
        """
        Save prediction visualization (original + heatmap).
        
        Args:
            result (dict): Result from predict_with_heatmap()
            output_path (str): Where to save the image
        
        Returns:
            bool: Success status
        """
        if 'blended_image' not in result:
            logger.error("Result doesn't contain blended image. Use predict_with_heatmap()")
            return False
        
        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Convert RGB to BGR for OpenCV
            blended = cv2.cvtColor(result['blended_image'], cv2.COLOR_RGB2BGR)
            cv2.imwrite(str(output_path), blended)
            
            logger.info(f"✓ Prediction image saved: {output_path}")
            return True
        
        except Exception as e:
            logger.error(f"Error saving image: {str(e)}")
            return False
    
    def print_result(self, result):
        """
        Print prediction result in a formatted way.
        
        Args:
            result (dict): Prediction result
        """
        if result is None:
            logger.error("Invalid result")
            return
        
        print("\n" + "="*50)
        print("PREDICTION RESULT")
        print("="*50)
        print(f"Image:      {Path(result['image_path']).name}")
        print(f"Prediction: {result['label']}")
        print(f"Confidence: {result['confidence']:.2%}")
        
        if 'probabilities' in result:
            print("\nProbabilities:")
            for class_name, prob in result['probabilities'].items():
                print(f"  {class_name:10s}: {prob:.4f}")
        
        print("="*50 + "\n")


def main():
    """Main inference function."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Predict deepfake detection on images')
    parser.add_argument('image_path', type=str, help='Path to image or directory')
    parser.add_argument('--model', type=str, default=None, help='Path to model checkpoint')
    parser.add_argument('--heatmap', action='store_true', help='Generate heatmap')
    parser.add_argument('--output', type=str, default=None, help='Save result image to path')
    parser.add_argument('--batch', action='store_true', help='Process directory of images')
    
    args = parser.parse_args()
    
    # Create predictor
    predictor = DeepfakePredictor(model_path=args.model)
    
    # Make predictions
    if args.batch:
        results = predictor.batch_predict(args.image_path)
        
        # Summary
        real_count = sum(1 for r in results if r['label'] == 'REAL')
        fake_count = sum(1 for r in results if r['label'] == 'DEEPFAKE')
        
        print(f"\n✅ Predictions: {real_count} REAL, {fake_count} DEEPFAKE")
    else:
        if args.heatmap:
            result = predictor.predict_with_heatmap(args.image_path)
        else:
            result = predictor.predict(args.image_path, return_probabilities=True)
        
        if result:
            predictor.print_result(result)
            
            if args.heatmap and args.output:
                predictor.save_prediction_image(result, args.output)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
