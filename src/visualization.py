"""
Visualization Module for Deepfake Detection
Creates plots, confusion matrices, and analysis visualizations.
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import seaborn as sns
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


def plot_training_history(history, output_dir='models'):
    """
    Plot training history (loss and accuracy curves).
    
    Args:
        history (dict): Training history with keys:
                       'train_loss', 'train_accuracy', 'val_loss', 'val_accuracy'
        output_dir (str): Directory to save plots
    
    Example:
        >>> history = {'train_loss': [...], 'val_loss': [...], ...}
        >>> plot_training_history(history)
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    
    # Loss plot
    epochs = range(1, len(history['train_loss']) + 1)
    axes[0].plot(epochs, history['train_loss'], 'b-o', label='Training Loss', linewidth=2)
    axes[0].plot(epochs, history['val_loss'], 'r-s', label='Validation Loss', linewidth=2)
    axes[0].set_xlabel('Epoch', fontsize=12)
    axes[0].set_ylabel('Loss', fontsize=12)
    axes[0].set_title('Training and Validation Loss', fontsize=14, fontweight='bold')
    axes[0].legend(fontsize=10)
    axes[0].grid(True, alpha=0.3)
    
    # Accuracy plot
    axes[1].plot(epochs, history['train_accuracy'], 'b-o', label='Training Accuracy', linewidth=2)
    axes[1].plot(epochs, history['val_accuracy'], 'r-s', label='Validation Accuracy', linewidth=2)
    axes[1].set_xlabel('Epoch', fontsize=12)
    axes[1].set_ylabel('Accuracy', fontsize=12)
    axes[1].set_title('Training and Validation Accuracy', fontsize=14, fontweight='bold')
    axes[1].legend(fontsize=10)
    axes[1].grid(True, alpha=0.3)
    axes[1].set_ylim([0, 1])
    
    plt.tight_layout()
    
    # Save
    save_path = output_dir / 'training_history.png'
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    logger.info(f"✓ Training history plot saved: {save_path}")
    plt.close()


def plot_confusion_matrix(confusion_matrix, class_names=None, output_dir='models'):
    """
    Plot confusion matrix as a heatmap.
    
    Args:
        confusion_matrix (np.ndarray): 2x2 confusion matrix
        class_names (list): Class names ['REAL', 'DEEPFAKE']
        output_dir (str): Directory to save plot
    
    Example:
        >>> cm = np.array([[950, 50], [30, 970]])
        >>> plot_confusion_matrix(cm, class_names=['REAL', 'DEEPFAKE'])
    """
    if class_names is None:
        class_names = ['REAL', 'DEEPFAKE']
    
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    fig, ax = plt.subplots(figsize=(8, 6))
    
    # Create heatmap
    sns.heatmap(confusion_matrix, annot=True, fmt='d', cmap='Blues',
                xticklabels=class_names, yticklabels=class_names,
                cbar_kws={'label': 'Count'},
                annot_kws={'fontsize': 14, 'fontweight': 'bold'},
                ax=ax)
    
    ax.set_xlabel('Predicted Label', fontsize=12, fontweight='bold')
    ax.set_ylabel('True Label', fontsize=12, fontweight='bold')
    ax.set_title('Confusion Matrix', fontsize=14, fontweight='bold')
    
    plt.tight_layout()
    
    # Save
    save_path = output_dir / 'confusion_matrix.png'
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    logger.info(f"✓ Confusion matrix plot saved: {save_path}")
    plt.close()


def plot_roc_curve(fpr, tpr, auc_score, output_dir='models'):
    """
    Plot ROC curve.
    
    Args:
        fpr (np.ndarray): False positive rates
        tpr (np.ndarray): True positive rates
        auc_score (float): Area under curve
        output_dir (str): Directory to save plot
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    fig, ax = plt.subplots(figsize=(8, 6))
    
    # Plot ROC curve
    ax.plot(fpr, tpr, 'b-', linewidth=2, label=f'ROC Curve (AUC = {auc_score:.4f})')
    ax.plot([0, 1], [0, 1], 'k--', linewidth=1, label='Random Classifier')
    
    ax.set_xlabel('False Positive Rate', fontsize=12, fontweight='bold')
    ax.set_ylabel('True Positive Rate', fontsize=12, fontweight='bold')
    ax.set_title('ROC Curve', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    ax.set_xlim([-0.02, 1.02])
    ax.set_ylim([-0.02, 1.02])
    
    plt.tight_layout()
    
    # Save
    save_path = output_dir / 'roc_curve.png'
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    logger.info(f"✓ ROC curve plot saved: {save_path}")
    plt.close()


def plot_sample_predictions(images, true_labels, predictions, confidences, 
                           class_names=None, output_dir='models', num_samples=12):
    """
    Plot sample images with predictions.
    
    Args:
        images (list of np.ndarray): Image arrays
        true_labels (list): True labels
        predictions (list): Predicted labels
        confidences (list): Prediction confidences
        class_names (list): Class names
        output_dir (str): Save directory
        num_samples (int): Number of samples to show (grid will be sqrt(num_samples) x sqrt(num_samples))
    """
    if class_names is None:
        class_names = ['REAL', 'DEEPFAKE']
    
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Select random samples
    num_show = min(num_samples, len(images))
    indices = np.random.choice(len(images), num_show, replace=False)
    
    # Determine grid size
    grid_size = int(np.ceil(np.sqrt(num_show)))
    
    fig, axes = plt.subplots(grid_size, grid_size, figsize=(12, 12))
    axes = axes.flatten()  # Flatten to 1D for easier indexing
    
    for idx, ax_idx in enumerate(indices):
        ax = axes[idx]
        
        # Get image
        img = images[ax_idx]
        
        # Display image
        if len(img.shape) == 3 and img.shape[2] == 3:
            # RGB image
            ax.imshow(img)
        else:
            # Grayscale
            ax.imshow(img, cmap='gray')
        
        # Title with prediction info
        true_label = class_names[int(true_labels[ax_idx])]
        pred_label = class_names[predictions[ax_idx]]
        confidence = confidences[ax_idx]
        
        # Color for correct/incorrect
        is_correct = true_labels[ax_idx] == predictions[ax_idx]
        title_color = 'green' if is_correct else 'red'
        
        title = f"True: {true_label}\nPred: {pred_label} ({confidence:.2%})"
        ax.set_title(title, fontsize=10, color=title_color, fontweight='bold')
        
        ax.axis('off')
    
    # Hide unused subplots
    for idx in range(len(indices), len(axes)):
        axes[idx].axis('off')
    
    plt.tight_layout()
    
    # Save
    save_path = output_dir / 'sample_predictions.png'
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    logger.info(f"✓ Sample predictions plot saved: {save_path}")
    plt.close()


def plot_class_distribution(train_counts, val_counts, test_counts, output_dir='models'):
    """
    Plot class distribution across train/val/test sets.
    
    Args:
        train_counts (dict): {'real': count, 'fake': count}
        val_counts (dict): Validation counts
        test_counts (dict): Test counts
        output_dir (str): Save directory
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    x = np.arange(2)  # Two classes
    width = 0.25
    
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # Prepare data
    train_values = [train_counts.get('real', 0), train_counts.get('fake', 0)]
    val_values = [val_counts.get('real', 0), val_counts.get('fake', 0)]
    test_values = [test_counts.get('real', 0), test_counts.get('fake', 0)]
    
    # Create bars
    ax.bar(x - width, train_values, width, label='Train', color='skyblue')
    ax.bar(x, val_values, width, label='Validation', color='lightgreen')
    ax.bar(x + width, test_values, width, label='Test', color='lightsalmon')
    
    ax.set_xlabel('Class', fontsize=12, fontweight='bold')
    ax.set_ylabel('Number of Images', fontsize=12, fontweight='bold')
    ax.set_title('Dataset Distribution', fontsize=14, fontweight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(['REAL', 'DEEPFAKE'])
    ax.legend(fontsize=11)
    ax.grid(axis='y', alpha=0.3)
    
    # Add value labels on bars
    for bars in [ax.patches[i:i+3] for i in range(0, len(ax.patches), 3)]:
        for bar in bars:
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height,
                   f'{int(height)}',
                   ha='center', va='bottom', fontsize=9)
    
    plt.tight_layout()
    
    # Save
    save_path = output_dir / 'class_distribution.png'
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    logger.info(f"✓ Class distribution plot saved: {save_path}")
    plt.close()


def plot_heatmap_comparison(original_image, heatmap, blended_image, 
                           prediction, confidence, output_dir='models'):
    """
    Plot original image, heatmap, and blended visualization.
    
    Args:
        original_image (np.ndarray): Original RGB image
        heatmap (np.ndarray): Heatmap array [0-1]
        blended_image (np.ndarray): Blended RGB image
        prediction (str): Prediction label
        confidence (float): Confidence score
        output_dir (str): Save directory
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # Original image
    axes[0].imshow(original_image)
    axes[0].set_title('Original Image', fontsize=12, fontweight='bold')
    axes[0].axis('off')
    
    # Heatmap
    im = axes[1].imshow(heatmap, cmap='hot')
    axes[1].set_title('Attention Heatmap', fontsize=12, fontweight='bold')
    axes[1].axis('off')
    plt.colorbar(im, ax=axes[1], label='Intensity')
    
    # Blended
    axes[2].imshow(blended_image)
    title = f"Prediction: {prediction}\nConfidence: {confidence:.2%}"
    axes[2].set_title(title, fontsize=12, fontweight='bold')
    axes[2].axis('off')
    
    plt.tight_layout()
    
    # Save
    save_path = output_dir / f'heatmap_comparison_{datetime.now().strftime("%Y%m%d_%H%M%S")}.png'
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    logger.info(f"✓ Heatmap comparison saved: {save_path}")
    plt.close()


if __name__ == "__main__":
    logger.info("✓ Visualization module loaded successfully!")
