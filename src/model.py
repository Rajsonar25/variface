"""
Deep Learning Model Architecture for Deepfake Detection
Implements a CNN-based binary classifier using PyTorch and transfer learning.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import models
from torchvision.models import EfficientNet_B0_Weights
import logging

logger = logging.getLogger(__name__)


class DeepfakeDetectorModel(nn.Module):
    """
    Binary classification model for deepfake detection.
    
    Architecture:
    - Base: EfficientNet-B0 pre-trained on ImageNet
    - Feature extraction: Conv layers from pre-trained model
    - Classification head: Custom layers for binary classification
    - Activation: ReLU for hidden layers, Sigmoid for output
    
    The model is designed for binary classification:
    - Class 0: REAL (authentic images)
    - Class 1: DEEPFAKE (manipulated images)
    """
    
    def __init__(self, num_classes=2, pretrained=True, freeze_backbone=False, dropout_rate=0.3):
        """
        Initialize the deepfake detector model.
        
        Args:
            num_classes (int): Number of output classes (default: 2 for binary classification)
            pretrained (bool): Load pre-trained ImageNet weights (default: True)
            freeze_backbone (bool): Freeze base model weights (default: False for fine-tuning)
            dropout_rate (float): Dropout probability (default: 0.3)
        """
        super(DeepfakeDetectorModel, self).__init__()
        
        self.num_classes = num_classes
        self.freeze_backbone = freeze_backbone
        
        # Load pre-trained EfficientNet-B0
        logger.info("Loading EfficientNet-B0 pre-trained model...")
        weights = EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None
        self.backbone = models.efficientnet_b0(weights=weights)
        
        # Get the input features of the classifier
        # EfficientNet-B0 has 1280 output features
        in_features = self.backbone.classifier[1].in_features
        
        # Freeze backbone weights if requested (useful for very limited data)
        if freeze_backbone:
            for param in self.backbone.features.parameters():
                param.requires_grad = False
            logger.info("✓ Backbone weights frozen for feature extraction only")
        else:
            logger.info("✓ Backbone weights will be fine-tuned during training")
        
        # Remove the original classification head
        self.backbone.classifier = nn.Identity()
        
        # Custom classification head optimized for deepfake detection
        self.classifier_head = nn.Sequential(
            # First fully connected layer with batch normalization
            nn.Linear(in_features, 512),
            nn.BatchNorm1d(512),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout_rate),
            
            # Second fully connected layer
            nn.Linear(512, 256),
            nn.BatchNorm1d(256),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout_rate),
            
            # Third fully connected layer
            nn.Linear(256, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout_rate),
            
            # Output layer (logits, no activation for stability with BCE loss)
            nn.Linear(128, num_classes)
        )
        
        logger.info(f"✓ Model initialized with {num_classes} output classes")
    
    def forward(self, x):
        """
        Forward pass through the model.
        
        Args:
            x (torch.Tensor): Input batch of images (B, C, H, W)
                            where B=batch_size, C=3 (RGB), H=W=224
        
        Returns:
            torch.Tensor: Logit scores for classification (B, num_classes)
                         For binary classification: (B, 2)
                         - Scores[:, 0] → probability of being REAL
                         - Scores[:, 1] → probability of being DEEPFAKE
        
        Example:
            >>> model = DeepfakeDetectorModel()
            >>> batch = torch.randn(16, 3, 224, 224)  # 16 images
            >>> logits = model(batch)  # (16, 2)
        """
        # Extract features using the backbone
        features = self.backbone(x)  # (B, in_features)
        
        # Classification head
        logits = self.classifier_head(features)  # (B, num_classes)
        
        return logits
    
    def get_features(self, x):
        """
        Extract features from the backbone (before classification head).
        Useful for visualization and analysis.
        
        Args:
            x (torch.Tensor): Input batch of images (B, C, H, W)
        
        Returns:
            torch.Tensor: Feature vectors (B, in_features)
        """
        with torch.no_grad():
            features = self.backbone(x)
        return features
    
    def predict(self, x):
        """
        Make predictions on a batch of images.
        Returns both class labels and confidence scores.
        
        Args:
            x (torch.Tensor): Input batch of images (B, C, H, W)
        
        Returns:
            dict: Dictionary containing:
                - 'logits': Raw output logits (B, 2)
                - 'probabilities': Softmax probabilities (B, 2)
                - 'predicted_label': Class labels (B,)
                - 'confidence': Confidence scores (B,)
        
        Example:
            >>> model = DeepfakeDetectorModel()
            >>> model.eval()
            >>> batch = torch.randn(4, 3, 224, 224)
            >>> predictions = model.predict(batch)
            >>> print(predictions['predicted_label'])  # tensor([0, 1, 0, 1])
            >>> print(predictions['confidence'])  # tensor([0.95, 0.87, 0.92, 0.89])
        """
        # Ensure model is in evaluation mode
        was_training = self.training
        self.eval()
        
        with torch.no_grad():
            logits = self.forward(x)
            probabilities = F.softmax(logits, dim=1)
            confidence, predicted_label = torch.max(probabilities, dim=1)
        
        # Restore training mode if it was on
        if was_training:
            self.train()
        
        return {
            'logits': logits,
            'probabilities': probabilities,
            'predicted_label': predicted_label,
            'confidence': confidence
        }
    
    def unfreeze_backbone(self, unfreeze_layers=-1):
        """
        Unfreeze backbone layers for fine-tuning.
        Useful for learning rate scheduling and curriculum learning.
        
        Args:
            unfreeze_layers (int): Number of layers to unfreeze from the end.
                                  -1 means unfreeze all layers.
        
        Example:
            >>> model = DeepfakeDetectorModel(freeze_backbone=True)
            >>> model.unfreeze_backbone(unfreeze_layers=4)  # Unfreeze last 4 layers
        """
        if unfreeze_layers == -1:
            for param in self.backbone.parameters():
                param.requires_grad = True
            logger.info("✓ All backbone layers unfrozen")
        else:
            layers = list(self.backbone.features.children())
            for layer in layers[-unfreeze_layers:]:
                for param in layer.parameters():
                    param.requires_grad = True
            logger.info(f"✓ Last {unfreeze_layers} backbone layers unfrozen")


def create_model(pretrained=True, num_classes=2, freeze_backbone=False):
    """
    Factory function to create the deepfake detector model.
    
    Args:
        pretrained (bool): Use pre-trained ImageNet weights
        num_classes (int): Number of output classes
        freeze_backbone (bool): Freeze backbone for feature extraction only
    
    Returns:
        DeepfakeDetectorModel: Initialized model
    
    Example:
        >>> model = create_model(pretrained=True)
        >>> print(model)
    """
    model = DeepfakeDetectorModel(
        num_classes=num_classes,
        pretrained=pretrained,
        freeze_backbone=freeze_backbone
    )
    return model


def model_summary(model):
    """
    Print a summary of the model architecture.
    
    Args:
        model (nn.Module): PyTorch model
    
    Example:
        >>> model = create_model()
        >>> model_summary(model)
    """
    print("\n" + "="*70)
    print("MODEL ARCHITECTURE SUMMARY")
    print("="*70)
    
    # Count parameters
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    non_trainable_params = total_params - trainable_params
    
    print(f"\nTotal Parameters:        {total_params:>12,}")
    print(f"Trainable Parameters:    {trainable_params:>12,}")
    print(f"Non-trainable Parameters:{non_trainable_params:>12,}")
    print(f"Model Size (approx):     {total_params * 4 / (1024**2):>12.2f} MB")
    
    print("\n" + "-"*70)
    print("Layer-wise Details:")
    print("-"*70)
    
    # Print layer details
    for idx, (name, module) in enumerate(model.named_modules()):
        if isinstance(module, (nn.Conv2d, nn.Linear, nn.BatchNorm2d, nn.BatchNorm1d)):
            params = sum(p.numel() for p in module.parameters())
            print(f"{idx:3d}. {name:40s} {params:>10,} params")
    
    print("="*70 + "\n")


if __name__ == "__main__":
    """
    Test the model with sample data.
    """
    logger.basicConfig(level=logging.INFO)
    
    print("\n🧪 Testing DeepfakeDetectorModel...\n")
    
    # Create model
    model = create_model(pretrained=False)  # Use False to avoid downloading weights
    model_summary(model)
    
    # Create dummy input
    print("Testing forward pass...")
    dummy_input = torch.randn(4, 3, 224, 224)  # 4 images, 3 channels, 224x224
    
    # Test forward pass
    model.eval()
    with torch.no_grad():
        output = model(dummy_input)
        print(f"✓ Output shape: {output.shape}")
        
        # Test predict
        predictions = model.predict(dummy_input)
        print(f"✓ Predictions: {predictions['predicted_label']}")
        print(f"✓ Confidence: {predictions['confidence']}")
    
    print("\n✅ Model testing complete!")
