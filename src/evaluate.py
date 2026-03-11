"""
Model Evaluation and Metrics Module
Evaluates trained model on test set and generates performance reports.
"""

import torch
import numpy as np
import logging
from pathlib import Path
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, 
    f1_score, confusion_matrix, classification_report, roc_curve, auc
)
from tqdm import tqdm

try:
    from .config import *
    from .utils import load_model
    from .model import create_model
    from .train import load_or_create_dataloaders
except ImportError:
    # Fallback for direct script execution: python src/evaluate.py
    from config import *
    from utils import load_model
    from model import create_model
    from train import load_or_create_dataloaders

logger = logging.getLogger(__name__)


class ModelEvaluator:
    """
    Evaluates the trained deepfake detection model on test set.
    Computes various metrics and generates classification reports.
    """
    
    def __init__(self, model, device):
        """
        Initialize evaluator.
        
        Args:
            model (nn.Module): PyTorch model
            device (str): Device to use ('cpu' or 'cuda')
        """
        self.model = model.to(device)
        self.device = device
        self.model.eval()
    
    def evaluate(self, test_loader):
        """
        Evaluate model on test set.
        
        Args:
            test_loader (DataLoader): Test data loader
        
        Returns:
            dict: Comprehensive evaluation metrics
        """
        logger.info("\n" + "="*70)
        logger.info("EVALUATING MODEL ON TEST SET")
        logger.info("="*70 + "\n")
        
        all_labels = []
        all_predictions = []
        all_probabilities = []
        
        # Inference on test set
        logger.info("Running inference on test set...")
        with torch.no_grad():
            pbar = tqdm(test_loader, desc="Evaluating")
            for images, labels in pbar:
                # Move to device
                images = images.to(self.device)
                labels = labels.numpy()
                
                # Forward pass
                outputs = self.model(images)
                
                # Get predictions
                import torch.nn.functional as F
                probabilities = F.softmax(outputs, dim=1)
                _, predicted = torch.max(outputs, 1)
                
                # Store results
                all_labels.extend(labels)
                all_predictions.extend(predicted.cpu().numpy())
                all_probabilities.extend(probabilities[:, 1].cpu().numpy())  # Deepfake class probability
        
        # Convert to numpy arrays
        all_labels = np.array(all_labels)
        all_predictions = np.array(all_predictions)
        all_probabilities = np.array(all_probabilities)
        
        # Compute metrics
        metrics = self._compute_metrics(all_labels, all_predictions, all_probabilities)
        
        return metrics, all_labels, all_predictions, all_probabilities
    
    def _compute_metrics(self, labels, predictions, probabilities):
        """
        Compute comprehensive evaluation metrics.
        
        Args:
            labels (np.ndarray): True labels
            predictions (np.ndarray): Predicted labels
            probabilities (np.ndarray): Predicted probabilities for positive class
        
        Returns:
            dict: Dictionary of metrics
        """
        metrics = {
            'accuracy': accuracy_score(labels, predictions),
            'precision': precision_score(labels, predictions, zero_division=0),
            'recall': recall_score(labels, predictions, zero_division=0),
            'f1': f1_score(labels, predictions, zero_division=0),
        }
        
        # Confusion matrix
        cm = confusion_matrix(labels, predictions)
        metrics['confusion_matrix'] = cm
        
        # True Negatives, False Positives, False Negatives, True Positives
        tn, fp, fn, tp = cm.ravel()
        metrics['tn'] = int(tn)
        metrics['fp'] = int(fp)
        metrics['fn'] = int(fn)
        metrics['tp'] = int(tp)
        
        # Additional metrics
        metrics['specificity'] = tn / (tn + fp) if (tn + fp) > 0 else 0
        metrics['sensitivity'] = tp / (tp + fn) if (tp + fn) > 0 else 0
        
        # AUC-ROC
        try:
            fpr, tpr, _ = roc_curve(labels, probabilities)
            metrics['auc'] = auc(fpr, tpr)
        except:
            metrics['auc'] = 0.0
        
        return metrics
    
    def print_report(self, labels, predictions, metrics):
        """
        Print comprehensive evaluation report.
        
        Args:
            labels (np.ndarray): True labels
            predictions (np.ndarray): Predicted labels
            metrics (dict): Computed metrics
        """
        class_names = CLASS_NAMES
        
        print("\n" + "="*70)
        print("EVALUATION RESULTS")
        print("="*70)
        
        print("\n📊 OVERALL METRICS:")
        print("-"*70)
        print(f"  Accuracy:     {metrics['accuracy']:.4f} ({metrics['accuracy']*100:.2f}%)")
        print(f"  Precision:    {metrics['precision']:.4f}")
        print(f"  Recall:       {metrics['recall']:.4f}")
        print(f"  F1-Score:     {metrics['f1']:.4f}")
        print(f"  Specificity:  {metrics['specificity']:.4f}")
        print(f"  Sensitivity:  {metrics['sensitivity']:.4f}")
        print(f"  AUC-ROC:      {metrics['auc']:.4f}")
        
        print("\n🎯 CONFUSION MATRIX:")
        print("-"*70)
        cm = metrics['confusion_matrix']
        print(f"  True Negatives:  {metrics['tn']:5d}  (Correctly classified REAL)")
        print(f"  False Positives: {metrics['fp']:5d}  (Incorrectly classified as DEEPFAKE)")
        print(f"  False Negatives: {metrics['fn']:5d}  (Incorrectly classified as REAL)")
        print(f"  True Positives:  {metrics['tp']:5d}  (Correctly classified DEEPFAKE)")
        
        print("\n📈 CLASSIFICATION REPORT:")
        print("-"*70)
        print(classification_report(labels, predictions, target_names=[class_names[0], class_names[1]]))
        
        print("="*70)
    
    def save_results(self, metrics, output_dir=MODELS_DIR):
        """
        Save evaluation results to JSON.
        
        Args:
            metrics (dict): Metrics dictionary
            output_dir (str): Directory to save results
        """
        import json
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Convert numpy arrays to lists for JSON serialization
        results = {}
        for key, value in metrics.items():
            if isinstance(value, np.ndarray):
                results[key] = value.tolist()
            else:
                results[key] = float(value) if isinstance(value, (np.floating, np.integer)) else value
        
        output_file = output_dir / 'evaluation_results.json'
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=4)
        
        logger.info(f"✓ Results saved to: {output_file}")


def evaluate_on_multiple_sets(
    model,
    device,
    data_dirs: list[dict],
    batch_size: int = 32,
) -> dict:
    """
    Evaluate the same model on several test directories and compare metrics.

    Args:
        model:     PyTorch model.
        device:    'cpu' or 'cuda'.
        data_dirs: List of dicts with keys ``name`` and ``path``.
                   Each ``path`` should be a directory containing
                   ``real/`` and ``fake/`` subfolders of images.
        batch_size: Batch size.

    Returns:
        dict mapping dataset name → metrics dict.
    """
    from torch.utils.data import DataLoader

    try:
        from .dataset_video import DeepfakeVideoDataset
        from .augmentations import get_val_transforms
    except ImportError:
        from dataset_video import DeepfakeVideoDataset
        from augmentations import get_val_transforms

    evaluator = ModelEvaluator(model, device)
    val_tf = get_val_transforms()
    all_results: dict[str, dict] = {}

    for entry in data_dirs:
        name = entry["name"]
        path = Path(entry["path"])
        if not path.exists():
            logger.warning(f"Skipping {name}: {path} not found")
            continue

        ds = DeepfakeVideoDataset(path, transform=val_tf)
        if len(ds) == 0:
            logger.warning(f"Skipping {name}: no images in {path}")
            continue

        loader = DataLoader(ds, batch_size=batch_size, shuffle=False,
                            num_workers=0, pin_memory=True)
        metrics, labels, preds, probs = evaluator.evaluate(loader)
        evaluator.print_report(labels, preds, metrics)
        all_results[name] = {
            k: (v.tolist() if isinstance(v, np.ndarray) else v)
            for k, v in metrics.items()
        }
        logger.info(
            f"[{name}] acc={metrics['accuracy']:.4f}  "
            f"f1={metrics['f1']:.4f}  auc={metrics['auc']:.4f}"
        )

    # Summary comparison table
    print("\n" + "=" * 70)
    print("CROSS-DATASET COMPARISON")
    print("=" * 70)
    print(f"{'Dataset':<25} {'Accuracy':>10} {'F1':>10} {'AUC-ROC':>10}")
    print("-" * 55)
    for name, m in all_results.items():
        print(f"{name:<25} {m['accuracy']:>10.4f} {m['f1']:>10.4f} {m['auc']:>10.4f}")
    print("=" * 70)

    return all_results


def main():
    """Main evaluation function."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Evaluate deepfake detection model')
    parser.add_argument('--model_path', type=str, default=str(BEST_MODEL_PATH),
                        help='Path to trained model')
    parser.add_argument('--batch_size', type=int, default=BATCH_SIZE,
                        help='Batch size for evaluation')
    parser.add_argument('--extra_test_dirs', nargs='*', default=[],
                        help='Additional test dirs to evaluate (name:path pairs)')
    
    args = parser.parse_args()
    
    # Create model
    logger.info("🤖 Loading model...")
    model = create_model(pretrained=False)
    model, info = load_model(model, args.model_path, device=DEVICE)
    
    # Load test data
    train_loader, val_loader, test_loader = load_or_create_dataloaders(
        batch_size=args.batch_size
    )
    
    if test_loader is None:
        logger.error("❌ Could not load test data!")
        return
    
    # Evaluate on main test set
    evaluator = ModelEvaluator(model, DEVICE)
    metrics, labels, predictions, probabilities = evaluator.evaluate(test_loader)
    
    # Print report
    evaluator.print_report(labels, predictions, metrics)
    
    # Save results
    evaluator.save_results(metrics)

    # Evaluate on additional test directories (cross-dataset)
    if args.extra_test_dirs:
        dirs = []
        for item in args.extra_test_dirs:
            if ":" in item:
                name, path = item.split(":", 1)
                dirs.append({"name": name, "path": path})
        if dirs:
            evaluate_on_multiple_sets(model, DEVICE, dirs, args.batch_size)
    
    logger.info("\n✅ Evaluation complete!")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
