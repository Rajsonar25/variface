"""
Data Preprocessing Module for Deepfake Detection
Handles downloading, organizing, and preprocessing image datasets.

This script provides utilities to:
1. Download FaceForensics++ or DFDC dataset
2. Extract face regions from images
3. Split data into train/val/test sets
4. Generate metadata CSV files
"""

import os
import csv
import random
import logging
import argparse
from pathlib import Path
from datetime import datetime
import cv2
import numpy as np
from tqdm import tqdm

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DeepfakeDataPreprocessor:
    """
    Handles all data preprocessing tasks for deepfake detection.
    """
    
    def __init__(self, raw_data_dir, processed_data_dir, image_size=224, train_ratio=0.7, 
                 val_ratio=0.15, test_ratio=0.15, random_seed=42):
        """
        Initialize the preprocessor.
        
        Args:
            raw_data_dir (Path): Directory containing raw dataset
            processed_data_dir (Path): Directory to save processed dataset
            image_size (int): Target image size (height, width)
            train_ratio (float): Proportion for training set
            val_ratio (float): Proportion for validation set
            test_ratio (float): Proportion for test set
            random_seed (int): Random seed for reproducibility
        """
        self.raw_data_dir = Path(raw_data_dir)
        self.processed_data_dir = Path(processed_data_dir)
        self.image_size = image_size
        
        # Verify ratios sum to 1
        total = train_ratio + val_ratio + test_ratio
        assert abs(total - 1.0) < 0.001, "Train/Val/Test ratios must sum to 1.0"
        
        self.train_ratio = train_ratio
        self.val_ratio = val_ratio
        self.test_ratio = test_ratio
        
        random.seed(random_seed)
        np.random.seed(random_seed)
        
        # Create necessary directories
        self._create_directories()
        
        logger.info("✅ Preprocessor initialized successfully!")
    
    def _create_directories(self):
        """Create directory structure for processed data."""
        for split in ['train', 'val', 'test']:
            for category in ['real', 'fake']:
                split_dir = self.processed_data_dir / split / category
                split_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"📁 Directory structure created at {self.processed_data_dir}")
    
    def load_and_preprocess_image(self, image_path, target_size=(224, 224)):
        """
        Load and preprocess a single image.
        
        Args:
            image_path (str): Path to image file
            target_size (tuple): Target size (height, width)
        
        Returns:
            np.ndarray: Preprocessed image, or None if loading fails
        """
        try:
            # Load image
            img = cv2.imread(str(image_path))
            
            if img is None:
                logger.warning(f"Failed to load: {image_path}")
                return None
            
            # Convert BGR to RGB
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            
            # Resize to target size
            img = cv2.resize(img, target_size)
            
            return img
        
        except Exception as e:
            logger.error(f"Error processing {image_path}: {str(e)}")
            return None
    
    def organize_dataset(self, real_dir, fake_dir):
        """
        Organize images into train/val/test splits.
        
        Assumptions:
        - real_dir contains images of real faces
        - fake_dir contains images of deepfakes
        
        Args:
            real_dir (str): Directory containing real images
            fake_dir (str): Directory containing fake images
        
        Returns:
            dict: Statistics about the organization process
        """
        logger.info("🔄 Organizing dataset into train/val/test splits...")
        
        stats = {'real': 0, 'fake': 0, 'errors': 0}
        
        # Supported image extensions
        image_extensions = ('.jpg', '.jpeg', '.png', '.bmp')
        
        # Process REAL images
        logger.info("📷 Processing REAL images...")
        real_files = []
        for ext in image_extensions:
            real_files.extend(Path(real_dir).glob(f'*{ext}'))
            real_files.extend(Path(real_dir).glob(f'*{ext.upper()}'))
        
        real_files = sorted(list(set(real_files)))  # Remove duplicates
        random.shuffle(real_files)
        
        processed_real = self._save_split_images(real_files, 'real')
        stats['real'] = processed_real
        
        # Process FAKE images
        logger.info("🎭 Processing DEEPFAKE images...")
        fake_files = []
        for ext in image_extensions:
            fake_files.extend(Path(fake_dir).glob(f'*{ext}'))
            fake_files.extend(Path(fake_dir).glob(f'*{ext.upper()}'))
        
        fake_files = sorted(list(set(fake_files)))  # Remove duplicates
        random.shuffle(fake_files)
        
        processed_fake = self._save_split_images(fake_files, 'fake')
        stats['fake'] = processed_fake
        
        logger.info(f"✅ Dataset organized successfully!")
        logger.info(f"   - Real images: {stats['real']}")
        logger.info(f"   - Deepfake images: {stats['fake']}")
        
        return stats
    
    def _save_split_images(self, image_files, category):
        """
        Save images to train/val/test directories.
        
        Args:
            image_files (list): List of image file paths
            category (str): 'real' or 'fake'
        
        Returns:
            int: Number of successfully processed images
        """
        if not image_files:
            logger.warning(f"No images found for category: {category}")
            return 0
        
        # Calculate split indices
        total = len(image_files)
        train_end = int(total * self.train_ratio)
        val_end = train_end + int(total * self.val_ratio)
        
        train_files = image_files[:train_end]
        val_files = image_files[train_end:val_end]
        test_files = image_files[val_end:]
        
        splits = {
            'train': train_files,
            'val': val_files,
            'test': test_files
        }
        
        processed = 0
        
        for split, files in splits.items():
            logger.info(f"  Processing {split} split ({len(files)} images)...")
            
            for idx, image_file in enumerate(tqdm(files, desc=f"{split} {category}")):
                # Load and preprocess image
                img = self.load_and_preprocess_image(image_file)
                
                if img is None:
                    continue
                
                # Save preprocessed image
                output_path = self.processed_data_dir / split / category / f"{idx:06d}.jpg"
                
                try:
                    # Convert RGB back to BGR for OpenCV
                    img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
                    cv2.imwrite(str(output_path), img_bgr)
                    processed += 1
                
                except Exception as e:
                    logger.error(f"Error saving {output_path}: {str(e)}")
        
        return processed
    
    def generate_metadata_csv(self):
        """
        Generate CSV files containing image paths and labels for each split.
        
        Returns:
            dict: Statistics about generated CSV files
        """
        logger.info("📝 Generating metadata CSV files...")
        
        stats = {}
        
        for split in ['train', 'val', 'test']:
            csv_path = self.processed_data_dir / f"{split}_metadata.csv"
            
            image_list = []
            
            # Collect REAL images
            real_dir = self.processed_data_dir / split / 'real'
            for image_file in sorted(real_dir.glob('*.jpg')):
                image_list.append({
                    'image_path': str(image_file),
                    'label': 'real',
                    'label_id': 0
                })
            
            # Collect FAKE images
            fake_dir = self.processed_data_dir / split / 'fake'
            for image_file in sorted(fake_dir.glob('*.jpg')):
                image_list.append({
                    'image_path': str(image_file),
                    'label': 'fake',
                    'label_id': 1
                })
            
            # Shuffle
            random.shuffle(image_list)
            
            # Write CSV
            try:
                with open(csv_path, 'w', newline='') as f:
                    writer = csv.DictWriter(f, fieldnames=['image_path', 'label', 'label_id'])
                    writer.writeheader()
                    writer.writerows(image_list)
                
                stats[split] = len(image_list)
                logger.info(f"✅ {split.upper()}: {csv_path} ({len(image_list)} images)")
            
            except Exception as e:
                logger.error(f"Error creating CSV for {split}: {str(e)}")
        
        return stats
    
    def get_data_statistics(self):
        """
        Print statistics about the processed dataset.
        
        Returns:
            dict: Dataset statistics
        """
        logger.info("\n" + "="*50)
        logger.info("📊 DATASET STATISTICS")
        logger.info("="*50)
        
        stats = {}
        
        for split in ['train', 'val', 'test']:
            real_count = len(list((self.processed_data_dir / split / 'real').glob('*.jpg')))
            fake_count = len(list((self.processed_data_dir / split / 'fake').glob('*.jpg')))
            total = real_count + fake_count
            
            stats[split] = {
                'real': real_count,
                'fake': fake_count,
                'total': total
            }
            
            logger.info(f"\n{split.upper()}:")
            logger.info(f"  ├─ Real: {real_count}")
            logger.info(f"  ├─ Deepfake: {fake_count}")
            logger.info(f"  └─ Total: {total}")
        
        return stats


def download_sample_dataset():
    """
    Download a small sample dataset for quick testing.
    
    Note: In practice, you would use:
    - FaceForensics++: https://github.com/ondyari/FaceForensics
    - DFDC: https://www.kaggle.com/competitions/deepfake-detection-challenge
    
    This function provides instructions for manual download.
    """
    logger.info("""
    ╔══════════════════════════════════════════════════════════════╗
    ║          HOW TO DOWNLOAD DEEPFAKE DATASETS                   ║
    ╚══════════════════════════════════════════════════════════════╝
    
    📥 OPTION 1: FaceForensics++ (Recommended)
    1. Visit: https://github.com/ondyari/FaceForensics/blob/master/README.md
    2. Register and request access
    3. Download using provided Python script:
       python download-FaceForensics.py --raw_youtube_path=data/raw --face_detection_method mtcnn
    4. Extract faces from videos using provided tools
    
    📥 OPTION 2: DFDC Dataset (Deepfake Detection Challenge)
    1. Visit: https://www.kaggle.com/competitions/deepfake-detection-challenge
    2. Download the dataset (Warning: Very large - ~500GB)
    3. Extract faces from videos
    
    📥 FOR QUICK TESTING: Generate Synthetic Data
    1. Install FaceSwap: https://faceswap.dev/
    2. Use two different faces and create deepfakes
    3. Create directory structure:
       data/raw/real/     → 100-200 real face images
       data/raw/fake/     → 100-200 deepfake images
    
    ⚠️ IMPORTANT:
    - Ensure all images are JPG/PNG format
    - Resize to ~400-500px if too large
    - Remove corrupted images
    - For best results: use 5000+ images per category
    """)


def main():
    """
    Main function for preprocessing dataset.
    
    Usage:
        python data_preprocessing.py --raw_dir data/raw --processed_dir data/processed
    """
    parser = argparse.ArgumentParser(description='Preprocess deepfake dataset')
    parser.add_argument('--raw_dir', type=str, default='data/raw',
                        help='Directory containing raw dataset')
    parser.add_argument('--processed_dir', type=str, default='data/processed',
                        help='Directory to save processed dataset')
    parser.add_argument('--image_size', type=int, default=224,
                        help='Target image size')
    parser.add_argument('--download_info', action='store_true',
                        help='Show dataset download instructions')
    parser.add_argument('--train_ratio', type=float, default=0.7,
                        help='Training set ratio')
    parser.add_argument('--val_ratio', type=float, default=0.15,
                        help='Validation set ratio')
    parser.add_argument('--test_ratio', type=float, default=0.15,
                        help='Test set ratio')
    
    args = parser.parse_args()
    
    # Show download instructions if requested
    if args.download_info:
        download_sample_dataset()
        return
    
    # Initialize preprocessor
    preprocessor = DeepfakeDataPreprocessor(
        raw_data_dir=args.raw_dir,
        processed_data_dir=args.processed_dir,
        image_size=args.image_size,
        train_ratio=args.train_ratio,
        val_ratio=args.val_ratio,
        test_ratio=args.test_ratio
    )
    
    # Check if raw data exists
    real_dir = Path(args.raw_dir) / 'real'
    fake_dir = Path(args.raw_dir) / 'fake'
    
    if not real_dir.exists() or not fake_dir.exists():
        logger.error("❌ Raw data directories not found!")
        logger.info(f"   Expected: {real_dir} and {fake_dir}")
        download_sample_dataset()
        return
    
    # Organize dataset
    preprocessor.organize_dataset(real_dir, fake_dir)
    
    # Generate metadata CSV
    preprocessor.generate_metadata_csv()
    
    # Display statistics
    preprocessor.get_data_statistics()
    
    logger.info("\n✅ Data preprocessing complete!")
    logger.info(f"📍 Processed data location: {args.processed_dir}")


if __name__ == "__main__":
    main()
