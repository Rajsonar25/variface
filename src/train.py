"""
Training script for the Deepfake Detection Model.
Handles model training, validation, and checkpoint management.
"""

import os
import json
import logging
import argparse
import time
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset, random_split
from torch.optim.lr_scheduler import CosineAnnealingLR
from pathlib import Path
import csv
from tqdm import tqdm
from datetime import datetime

# Import project modules
try:
    from .config import *
    from .utils import save_model, load_model, get_model_info, log_training_metrics, preprocess_image
    from .model import create_model
    from .visualization import plot_training_history
except ImportError:
    # Fallback for direct script execution: python src/train.py
    from config import *
    from utils import save_model, load_model, get_model_info, log_training_metrics, preprocess_image
    from model import create_model
    from visualization import plot_training_history

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DeepfakeDataset(Dataset):
    """
    Custom PyTorch Dataset for loading deepfake images.
    
    Args:
        csv_file (str): Path to CSV metadata file
        transform (callable): Data augmentation transforms
    """
    
    def __init__(self, csv_file, transform=None):
        """Initialize dataset from CSV."""
        self.data = []
        self.transform = transform
        
        # Load metadata from CSV
        try:
            with open(csv_file, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self.data.append({
                        'image_path': row['image_path'],
                        'label': int(row['label_id'])
                    })
            logger.info(f"✓ Loaded {len(self.data)} images from {csv_file}")
        except Exception as e:
            logger.error(f"Error loading CSV: {str(e)}")
            self.data = []
    
    def __len__(self):
        """Return dataset size."""
        return len(self.data)
    
    def __getitem__(self, idx):
        """
        Get a single sample.
        
        Returns:
            tuple: (image, label) where image is torch.Tensor and label is int
        """
        import cv2
        import numpy as np
        
        sample = self.data[idx]
        image_path = sample['image_path']
        label = sample['label']
        
        # Load image
        try:
            image = cv2.imread(image_path)
            image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        except Exception as e:
            logger.error(f"Error loading image {image_path}: {str(e)}")
            # Return a blank image if loading fails
            image = np.zeros((224, 224, 3), dtype=np.uint8)
        
        # Apply transforms if provided
        if self.transform:
            image = self.transform(image=image)['image']
        else:
            # Keep training normalization identical to inference preprocessing.
            image = preprocess_image(image).squeeze(0)
        
        return image, label


class EarlyStopping:
    """
    Early stopping to prevent overfitting.
    Stops training if validation loss doesn't improve.
    """
    
    def __init__(self, patience=5, min_delta=0.001):
        """
        Args:
            patience (int): Number of epochs to wait for improvement
            min_delta (float): Minimum change to qualify as improvement
        """
        self.patience = patience
        self.min_delta = min_delta
        self.counter = 0
        self.best_loss = None
        self.early_stop = False
    
    def __call__(self, val_loss):
        """Check if training should stop."""
        if self.best_loss is None:
            self.best_loss = val_loss
        elif val_loss < self.best_loss - self.min_delta:
            self.best_loss = val_loss
            self.counter = 0
        else:
            self.counter += 1
            if self.counter >= self.patience:
                self.early_stop = True


class DeepfakeDetectionTrainer:
    """
    Trainer class for the deepfake detection model.
    Handles training loop, validation, and model checkpointing.
    """
    
    def __init__(self, model, device, learning_rate=0.001, weight_decay=1e-5):
        """
        Initialize trainer.
        
        Args:
            model (nn.Module): PyTorch model
            device (str): Device to train on ('cpu' or 'cuda')
            learning_rate (float): Initial learning rate
            weight_decay (float): L2 regularization
        """
        self.model = model.to(device)
        self.device = device
        
        # Loss function for binary classification
        self.criterion = nn.BCEWithLogitsLoss()
        
        # Optimizer
        self.optimizer = optim.Adam(
            model.parameters(),
            lr=learning_rate,
            weight_decay=weight_decay
        )
        
        # Learning rate scheduler
        self.scheduler = CosineAnnealingLR(self.optimizer, T_max=50)
        
        # Training history
        self.history = {
            'train_loss': [],
            'train_accuracy': [],
            'val_loss': [],
            'val_accuracy': []
        }
        
        # Early stopping
        self.early_stopping = EarlyStopping(patience=EARLY_STOPPING_PATIENCE)
        
        logger.info("✓ Trainer initialized")
    
    def train_epoch(self, train_loader):
        """
        Train for one epoch.
        
        Args:
            train_loader (DataLoader): Training data loader
        
        Returns:
            dict: Training metrics for the epoch
        """
        self.model.train()
        
        total_loss = 0.0
        correct = 0
        total = 0
        num_batches = len(train_loader)
        log_interval = max(1, num_batches // 10)  # Log ~10 times per epoch
        
        for batch_idx, (images, labels) in enumerate(train_loader):
            # Move to device
            images = images.to(self.device)
            labels = labels.to(self.device).float().unsqueeze(1)  # Shape: (B, 1)
            
            # Forward pass
            self.optimizer.zero_grad()
            outputs = self.model(images)  # Shape: (B, 2)
            
            # Convert to binary labels for BCE loss
            binary_outputs = outputs[:, 1:2]  # Get deepfake class logits
            loss = self.criterion(binary_outputs, labels)
            
            # Backward pass
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
            self.optimizer.step()
            
            # Metrics
            total_loss += loss.item()
            predicted = (torch.sigmoid(binary_outputs) > 0.5).float()
            correct += (predicted == labels).sum().item()
            total += labels.size(0)
            
            # Periodic logging (flush-safe for background terminals)
            if (batch_idx + 1) % log_interval == 0 or batch_idx == 0:
                running_loss = total_loss / (batch_idx + 1)
                running_acc = correct / total
                logger.info(
                    f"  Batch [{batch_idx+1}/{num_batches}] "
                    f"loss={running_loss:.4f} acc={running_acc:.4f}"
                )
        
        avg_loss = total_loss / num_batches
        accuracy = correct / total
        
        return {'loss': avg_loss, 'accuracy': accuracy}
    
    def validate(self, val_loader):
        """
        Validate the model.
        
        Args:
            val_loader (DataLoader): Validation data loader
        
        Returns:
            dict: Validation metrics
        """
        self.model.eval()
        
        total_loss = 0.0
        correct = 0
        total = 0
        
        with torch.no_grad():
            for images, labels in val_loader:
                # Move to device
                images = images.to(self.device)
                labels = labels.to(self.device).float().unsqueeze(1)
                
                # Forward pass
                outputs = self.model(images)
                binary_outputs = outputs[:, 1:2]
                loss = self.criterion(binary_outputs, labels)
                
                # Metrics
                total_loss += loss.item()
                predicted = (torch.sigmoid(binary_outputs) > 0.5).float()
                correct += (predicted == labels).sum().item()
                total += labels.size(0)
        
        avg_loss = total_loss / len(val_loader)
        accuracy = correct / total
        
        return {'loss': avg_loss, 'accuracy': accuracy}
    
    def train(self, train_loader, val_loader, num_epochs):
        """
        Full training loop.
        
        Args:
            train_loader (DataLoader): Training data loader
            val_loader (DataLoader): Validation data loader
            num_epochs (int): Number of epochs to train
        
        Returns:
            dict: Training history
        """
        logger.info("\n" + "="*70)
        logger.info("STARTING TRAINING")
        logger.info("="*70 + "\n")
        
        best_val_loss = float('inf')
        
        for epoch in range(num_epochs):
            start_time = time.time()
            
            # Train
            train_metrics = self.train_epoch(train_loader)
            
            # Validate
            val_metrics = self.validate(val_loader)
            
            # Update learning rate
            self.scheduler.step()
            
            # Update history
            self.history['train_loss'].append(train_metrics['loss'])
            self.history['train_accuracy'].append(train_metrics['accuracy'])
            self.history['val_loss'].append(val_metrics['loss'])
            self.history['val_accuracy'].append(val_metrics['accuracy'])
            
            # Logging
            epoch_time = time.time() - start_time
            log_training_metrics(
                epoch=epoch + 1,
                loss=train_metrics['loss'],
                metrics={
                    'train_acc': train_metrics['accuracy'],
                    'val_loss': val_metrics['loss'],
                    'val_acc': val_metrics['accuracy'],
                    'time': epoch_time
                }
            )
            
            # Save best model
            if val_metrics['loss'] < best_val_loss:
                best_val_loss = val_metrics['loss']
                save_model(
                    self.model,
                    BEST_MODEL_PATH,
                    optimizer=self.optimizer,
                    epoch=epoch + 1,
                    loss=val_metrics['loss']
                )
            
            # Early stopping
            self.early_stopping(val_metrics['loss'])
            if self.early_stopping.early_stop:
                logger.info(f"\n⚠️  Early stopping triggered at epoch {epoch + 1}")
                break
        
        logger.info("\n✅ Training complete!")
        logger.info(f"📍 Best model saved to: {BEST_MODEL_PATH}")
        
        return self.history


def load_or_create_dataloaders(batch_size=32, num_workers=0):
    """
    Load or create data loaders for training/validation.
    
    Args:
        batch_size (int): Batch size for training
        num_workers (int): Number of workers for data loading
    
    Returns:
        tuple: (train_loader, val_loader, test_loader)
    """
    # Check if preprocessed data exists
    train_csv = PROCESSED_DATA_DIR / 'train_metadata.csv'
    val_csv = PROCESSED_DATA_DIR / 'val_metadata.csv'
    test_csv = PROCESSED_DATA_DIR / 'test_metadata.csv'
    
    if not all([train_csv.exists(), val_csv.exists(), test_csv.exists()]):
        logger.error("❌ Processed dataset not found!")
        logger.error(f"   Expected: {PROCESSED_DATA_DIR}/[train|val|test]_metadata.csv")
        logger.error("\n   Please run: python src/data_preprocessing.py")
        return None, None, None
    
    # Create datasets
    logger.info("📥 Loading datasets...")
    train_dataset = DeepfakeDataset(str(train_csv))
    val_dataset = DeepfakeDataset(str(val_csv))
    test_dataset = DeepfakeDataset(str(test_csv))
    
    # Create data loaders
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=True,
        num_workers=num_workers,
        pin_memory=True
    )
    
    val_loader = DataLoader(
        val_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True
    )
    
    test_loader = DataLoader(
        test_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True
    )
    
    logger.info(f"✓ Train: {len(train_dataset)} | Val: {len(val_dataset)} | Test: {len(test_dataset)}")
    
    return train_loader, val_loader, test_loader


def load_archive_dataloaders(data_dir=None, batch_size=32, num_workers=0):
    """
    Load DataLoaders from a folder-based dataset (e.g. archive/real_vs_fake).
    
    Expected layout:  data_dir/{train,valid|val,test}/{real,fake}/*.jpg
    Uses augmentations from augmentations.py.
    
    Args:
        data_dir: Root directory with train/valid/test splits.
                  Defaults to ARCHIVE_DATA_DIR from config.
        batch_size: Batch size.
        num_workers: DataLoader workers.
    
    Returns:
        tuple: (train_loader, val_loader, test_loader)
    """
    from dataset_video import build_dataloaders
    from augmentations import get_train_transforms, get_val_transforms
    
    if data_dir is None:
        from config import ARCHIVE_DATA_DIR
        data_dir = ARCHIVE_DATA_DIR
    
    data_dir = Path(data_dir)
    if not data_dir.exists():
        logger.error(f"❌ Dataset directory not found: {data_dir}")
        return None, None, None
    
    train_tf = get_train_transforms()
    val_tf = get_val_transforms()
    
    return build_dataloaders(
        faces_dir=data_dir,
        batch_size=batch_size,
        train_transform=train_tf,
        val_transform=val_tf,
        num_workers=num_workers,
    )


def main():
    """Main training function."""
    parser = argparse.ArgumentParser(description='Train deepfake detection model')
    parser.add_argument('--epochs', type=int, default=NUM_EPOCHS,
                        help='Number of epochs to train')
    parser.add_argument('--batch_size', type=int, default=BATCH_SIZE,
                        help='Batch size for training')
    parser.add_argument('--learning_rate', type=float, default=LEARNING_RATE,
                        help='Learning rate')
    parser.add_argument('--freeze_backbone', action='store_true',
                        help='Freeze backbone for feature extraction')
    parser.add_argument('--data_dir', type=str, default=None,
                        help='Folder-based dataset root (train/valid/test/real/fake)')
    
    args = parser.parse_args()
    
    # Create model
    logger.info("🤖 Creating model...")
    model = create_model(pretrained=True, freeze_backbone=args.freeze_backbone)
    
    # Print model summary
    model_info = get_model_info(model)
    logger.info(f"✓ Model parameters: {model_info['total_parameters']:,}")
    logger.info(f"✓ Trainable parameters: {model_info['trainable_parameters']:,}")
    logger.info(f"✓ Model size: {model_info['model_size_mb']:.2f} MB")
    
    # Load data — prefer folder-based dataset, fall back to CSV
    if args.data_dir:
        logger.info(f"📂 Loading folder-based dataset from: {args.data_dir}")
        train_loader, val_loader, test_loader = load_archive_dataloaders(
            data_dir=args.data_dir, batch_size=args.batch_size
        )
    else:
        # Try archive dataset first, then CSV
        from config import ARCHIVE_DATA_DIR
        if ARCHIVE_DATA_DIR.exists() and (ARCHIVE_DATA_DIR / "train").exists():
            logger.info(f"📂 Loading archive dataset from: {ARCHIVE_DATA_DIR}")
            train_loader, val_loader, test_loader = load_archive_dataloaders(
                batch_size=args.batch_size
            )
        else:
            train_loader, val_loader, test_loader = load_or_create_dataloaders(
                batch_size=args.batch_size
            )
    
    if train_loader is None:
        return
    
    # Create trainer
    trainer = DeepfakeDetectionTrainer(
        model=model,
        device=DEVICE,
        learning_rate=args.learning_rate
    )
    
    # Train
    history = trainer.train(
        train_loader=train_loader,
        val_loader=val_loader,
        num_epochs=args.epochs
    )
    
    # Plot training history
    logger.info("\n📊 Generating training plots...")
    plot_training_history(history, output_dir=MODELS_DIR)
    
    logger.info("\n✅ Training pipeline complete!")


if __name__ == "__main__":
    main()
