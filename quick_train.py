"""
Quick training on 1500 images (750 real + 750 fake) from the archive dataset.
Trains for 5 epochs on CPU — fast enough to complete, produces a real model.
"""
import sys, os, time, json, random, logging

# Setup paths before imports
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))
sys.path.insert(0, ".")

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Subset
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

from config import ARCHIVE_DATA_DIR, BEST_MODEL_PATH, DEVICE, IMAGE_SIZE, MEAN, STD
from model import create_model
from utils import save_model, get_model_info
from dataset_video import DeepfakeVideoDataset
from augmentations import get_train_transforms, get_val_transforms

# --- Settings ---
NUM_TRAIN = 1500       # 750 real + 750 fake
NUM_VAL = 300          # 150 real + 150 fake
NUM_TEST_EVAL = 500    # 250 real + 250 fake (quick eval)
BATCH_SIZE = 32
EPOCHS = 5
LR = 0.001

random.seed(42)
torch.manual_seed(42)


def subset_balanced(dataset, n_per_class):
    """Pick first n_per_class samples from each class for balanced subset."""
    real_idx = [i for i, (_, l) in enumerate(dataset.samples) if l == 0]
    fake_idx = [i for i, (_, l) in enumerate(dataset.samples) if l == 1]
    selected = real_idx[:n_per_class] + fake_idx[:n_per_class]
    random.shuffle(selected)
    return Subset(dataset, selected)


def main():
    print(f"\n{'='*60}", flush=True)
    print(f"  QUICK TRAINING - {NUM_TRAIN} images, {EPOCHS} epochs", flush=True)
    print(f"  Device: {DEVICE}", flush=True)
    print(f"{'='*60}\n", flush=True)

    # Load datasets with transforms
    train_tf = get_train_transforms()
    val_tf = get_val_transforms()

    logger.info("Loading datasets...")
    full_train = DeepfakeVideoDataset(ARCHIVE_DATA_DIR / "train", transform=train_tf)
    full_val = DeepfakeVideoDataset(ARCHIVE_DATA_DIR / "valid", transform=val_tf)
    full_test = DeepfakeVideoDataset(ARCHIVE_DATA_DIR / "test", transform=val_tf)

    train_ds = subset_balanced(full_train, NUM_TRAIN // 2)
    val_ds = subset_balanced(full_val, NUM_VAL // 2)

    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)

    print(f"Train: {len(train_ds)} | Val: {len(val_ds)} | Full Test: {len(full_test)}", flush=True)
    print(f"Batches per epoch: {len(train_loader)}\n", flush=True)

    # Create model
    model = create_model(pretrained=True, freeze_backbone=False)
    model = model.to(DEVICE)
    info = get_model_info(model)
    print(f"Model: EfficientNet-B0 | Params: {info['total_parameters']:,} | "
          f"Size: {info['model_size_mb']:.1f}MB\n", flush=True)

    criterion = nn.BCEWithLogitsLoss()
    optimizer = optim.Adam(model.parameters(), lr=LR, weight_decay=1e-5)
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=EPOCHS)

    best_val_loss = float("inf")

    for epoch in range(1, EPOCHS + 1):
        # --- Train ---
        model.train()
        train_loss, correct, total = 0.0, 0, 0
        t0 = time.time()

        for batch_idx, (images, labels) in enumerate(train_loader):
            images = images.to(DEVICE)
            labels = labels.to(DEVICE).float().unsqueeze(1)

            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs[:, 1:2], labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()

            train_loss += loss.item()
            predicted = (torch.sigmoid(outputs[:, 1:2]) > 0.5).float()
            correct += (predicted == labels).sum().item()
            total += labels.size(0)

            if (batch_idx + 1) % 5 == 0 or batch_idx == 0:
                print(
                    f"  Epoch {epoch} | Batch {batch_idx+1}/{len(train_loader)} | "
                    f"loss={loss.item():.4f}",
                    flush=True,
                )

        train_loss /= len(train_loader)
        train_acc = correct / total
        epoch_time = time.time() - t0

        # --- Validate ---
        model.eval()
        val_loss, val_correct, val_total = 0.0, 0, 0
        with torch.no_grad():
            for images, labels in val_loader:
                images = images.to(DEVICE)
                labels = labels.to(DEVICE).float().unsqueeze(1)
                outputs = model(images)
                loss = criterion(outputs[:, 1:2], labels)
                val_loss += loss.item()
                predicted = (torch.sigmoid(outputs[:, 1:2]) > 0.5).float()
                val_correct += (predicted == labels).sum().item()
                val_total += labels.size(0)

        val_loss /= len(val_loader)
        val_acc = val_correct / val_total
        scheduler.step()

        marker = ""
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            save_model(model, str(BEST_MODEL_PATH), optimizer=optimizer, epoch=epoch, loss=val_loss)
            marker = " ** saved **"

        print(
            f"\n>>> Epoch {epoch}/{EPOCHS} ({epoch_time:.0f}s) | "
            f"Train loss={train_loss:.4f} acc={train_acc:.4f} | "
            f"Val loss={val_loss:.4f} acc={val_acc:.4f}{marker}\n",
            flush=True,
        )

    # --- Quick test evaluation ---
    print(f"\n{'='*60}", flush=True)
    print(f"  EVALUATING ON TEST SUBSET ({NUM_TEST_EVAL} images)", flush=True)
    print(f"{'='*60}\n", flush=True)

    test_subset = subset_balanced(full_test, NUM_TEST_EVAL // 2)
    test_loader = DataLoader(test_subset, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)

    model.eval()
    tp, fp, tn, fn = 0, 0, 0, 0
    with torch.no_grad():
        for images, labels in test_loader:
            images = images.to(DEVICE)
            labels = labels.to(DEVICE).float().unsqueeze(1)
            outputs = model(images)
            predicted = (torch.sigmoid(outputs[:, 1:2]) > 0.5).float()
            tp += ((predicted == 1) & (labels == 1)).sum().item()
            fp += ((predicted == 1) & (labels == 0)).sum().item()
            tn += ((predicted == 0) & (labels == 0)).sum().item()
            fn += ((predicted == 0) & (labels == 1)).sum().item()

    test_total = tp + fp + tn + fn
    acc = (tp + tn) / test_total if test_total > 0 else 0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0

    results = {
        "accuracy": round(acc, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "specificity": round(specificity, 4),
        "sensitivity": round(recall, 4),
        "test_samples": test_total,
        "train_samples": len(train_ds),
        "dataset": "Real vs Fake Faces (Kaggle) - 1500 subset",
    }

    eval_path = Path(BEST_MODEL_PATH).parent / "evaluation_results.json"
    with open(eval_path, "w") as f:
        json.dump(results, f, indent=4)

    print(f"  Accuracy:   {acc:.4f}", flush=True)
    print(f"  Precision:  {precision:.4f}", flush=True)
    print(f"  Recall:     {recall:.4f}", flush=True)
    print(f"  F1 Score:   {f1:.4f}", flush=True)
    print(f"  TP={tp}  FP={fp}  TN={tn}  FN={fn}", flush=True)
    print(f"\n  Results -> {eval_path}", flush=True)
    print(f"  Model   -> {BEST_MODEL_PATH}", flush=True)
    print(f"\nDONE", flush=True)


if __name__ == "__main__":
    main()
