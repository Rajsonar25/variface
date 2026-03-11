"""
Fine-tuning script for the Deepfake Detection model.

Loads existing pre-trained weights from ``models/deepfake_detector_best.pth``,
optionally freezes backbone layers, and fine-tunes on a new dataset using
AdamW with a smaller learning rate.

Key differences from ``train.py``:
  - Loads existing checkpoint (transfer learning)
  - Supports partial backbone freezing (freeze N of 9 blocks)
  - Uses AdamW optimiser with separate LR for backbone vs classifier head
  - Real-world augmentations from ``augmentations.py``
  - Gradient accumulation for effective batch sizes > physical batch size

Usage:
    python src/finetune.py                           # defaults
    python src/finetune.py --epochs 15 --lr 5e-5     # custom
    python src/finetune.py --freeze_blocks 7          # freeze 7/9 blocks
    python src/finetune.py --data_dir data/faces      # custom faces dir
"""

import argparse
import json
import logging
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.optim.lr_scheduler import CosineAnnealingWarmRestarts
from torch.utils.data import DataLoader
from tqdm import tqdm

try:
    from .config import (
        DEVICE, BEST_MODEL_PATH, MODELS_DIR, IMAGE_SIZE,
        BATCH_SIZE, EARLY_STOPPING_PATIENCE, CLASS_NAMES, RANDOM_SEED,
    )
    from .model import DeepfakeDetectorModel
    from .augmentations import get_train_transforms, get_val_transforms
    from .dataset_video import DeepfakeVideoDataset, FACES_DIR, build_dataloaders
except ImportError:
    from config import (
        DEVICE, BEST_MODEL_PATH, MODELS_DIR, IMAGE_SIZE,
        BATCH_SIZE, EARLY_STOPPING_PATIENCE, CLASS_NAMES, RANDOM_SEED,
    )
    from model import DeepfakeDetectorModel
    from augmentations import get_train_transforms, get_val_transforms
    from dataset_video import DeepfakeVideoDataset, FACES_DIR, build_dataloaders

# --------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Fine-tuning defaults
# --------------------------------------------------------------------------
FT_LEARNING_RATE = 1e-4        # 10× smaller than training from scratch
FT_BACKBONE_LR = 1e-5          # backbone gets even smaller LR
FT_WEIGHT_DECAY = 1e-4         # slightly stronger regularisation
FT_EPOCHS = 15
FT_FREEZE_BLOCKS = 5           # freeze first N of 9 EfficientNet blocks
GRAD_ACCUM_STEPS = 1           # effective batch = batch_size × accum_steps


# ===================================================================
# Helpers
# ===================================================================

def load_pretrained_model(
    checkpoint_path: str | Path = BEST_MODEL_PATH,
    device: str = DEVICE,
) -> DeepfakeDetectorModel:
    """
    Instantiate ``DeepfakeDetectorModel`` and load saved weights.

    Handles both full checkpoints (dict with 'model_state_dict') and
    plain state-dict files.
    """
    model = DeepfakeDetectorModel(num_classes=2, pretrained=False)

    ckpt_path = Path(checkpoint_path)
    if not ckpt_path.exists():
        logger.warning(
            f"Checkpoint not found at {ckpt_path}. "
            "Falling back to ImageNet pre-trained backbone."
        )
        model = DeepfakeDetectorModel(num_classes=2, pretrained=True)
        return model.to(device)

    checkpoint = torch.load(str(ckpt_path), map_location=device, weights_only=False)

    if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
        model.load_state_dict(checkpoint["model_state_dict"])
        logger.info(
            f"Loaded checkpoint from {ckpt_path} "
            f"(epoch {checkpoint.get('epoch', '?')})"
        )
    else:
        model.load_state_dict(checkpoint)
        logger.info(f"Loaded state dict from {ckpt_path}")

    return model.to(device)


def freeze_backbone_blocks(model: DeepfakeDetectorModel, n_blocks: int = 5) -> None:
    """
    Freeze the first *n_blocks* of the 9 EfficientNet-B0 feature blocks.

    Blocks 0-3 capture low-level features (edges, textures) — usually safe
    to freeze.  Blocks 4-8 capture higher-level semantics — fine-tuning
    these helps the model adapt to the new data domain.

    Args:
        model:    DeepfakeDetectorModel instance.
        n_blocks: Number of blocks to freeze (0 = don't freeze any,
                  9 = freeze entire backbone).
    """
    if n_blocks <= 0:
        logger.info("No backbone blocks frozen — full fine-tuning.")
        return

    features = model.backbone.features  # nn.Sequential of 9 blocks
    total = len(features)
    n_blocks = min(n_blocks, total)

    for i in range(n_blocks):
        for param in features[i].parameters():
            param.requires_grad = False

    frozen_params = sum(
        1 for p in model.parameters() if not p.requires_grad
    )
    total_params = sum(1 for _ in model.parameters())
    logger.info(
        f"Froze first {n_blocks}/{total} backbone blocks "
        f"({frozen_params}/{total_params} parameter groups frozen)"
    )


def build_optimizer(
    model: DeepfakeDetectorModel,
    head_lr: float = FT_LEARNING_RATE,
    backbone_lr: float = FT_BACKBONE_LR,
    weight_decay: float = FT_WEIGHT_DECAY,
) -> optim.AdamW:
    """
    Build AdamW with **differential learning rates**:
      - classifier_head  → ``head_lr``   (1e-4)
      - backbone (unfrozen layers) → ``backbone_lr`` (1e-5)
    """
    backbone_params = [
        p for p in model.backbone.parameters() if p.requires_grad
    ]
    head_params = list(model.classifier_head.parameters())

    param_groups = []
    if backbone_params:
        param_groups.append({"params": backbone_params, "lr": backbone_lr})
    param_groups.append({"params": head_params, "lr": head_lr})

    optimizer = optim.AdamW(param_groups, weight_decay=weight_decay)
    logger.info(
        f"AdamW optimiser: head_lr={head_lr}, backbone_lr={backbone_lr}, "
        f"weight_decay={weight_decay}"
    )
    return optimizer


# ===================================================================
# Early stopping (same logic as train.py, standalone copy)
# ===================================================================

class EarlyStopping:
    def __init__(self, patience: int = 5, min_delta: float = 0.001):
        self.patience = patience
        self.min_delta = min_delta
        self.counter = 0
        self.best_loss: float | None = None
        self.early_stop = False

    def __call__(self, val_loss: float) -> None:
        if self.best_loss is None:
            self.best_loss = val_loss
        elif val_loss < self.best_loss - self.min_delta:
            self.best_loss = val_loss
            self.counter = 0
        else:
            self.counter += 1
            if self.counter >= self.patience:
                self.early_stop = True


# ===================================================================
# Fine-tuning trainer
# ===================================================================

class FineTuner:
    """
    Encapsulates the fine-tuning loop with:
      - BCEWithLogitsLoss
      - Gradient accumulation
      - CosineAnnealingWarmRestarts scheduler
      - Early stopping
      - Best-model checkpointing
    """

    def __init__(
        self,
        model: DeepfakeDetectorModel,
        optimizer: optim.Optimizer,
        device: str = DEVICE,
        accum_steps: int = GRAD_ACCUM_STEPS,
        patience: int = EARLY_STOPPING_PATIENCE,
    ):
        self.model = model
        self.optimizer = optimizer
        self.device = device
        self.accum_steps = accum_steps
        self.criterion = nn.BCEWithLogitsLoss()
        self.scheduler = CosineAnnealingWarmRestarts(optimizer, T_0=5, T_mult=2)
        self.early_stopping = EarlyStopping(patience=patience)
        self.history: dict[str, list] = {
            "train_loss": [], "train_acc": [],
            "val_loss": [], "val_acc": [],
        }

    # ------------------------------------------------------------------
    def train_epoch(self, loader: DataLoader) -> dict[str, float]:
        self.model.train()
        total_loss = 0.0
        correct = 0
        total = 0
        self.optimizer.zero_grad()

        pbar = tqdm(loader, desc="  train", leave=False)
        for step, (images, labels) in enumerate(pbar):
            images = images.to(self.device)
            labels = labels.to(self.device).float().unsqueeze(1)

            outputs = self.model(images)
            logits = outputs[:, 1:2]  # deepfake class logit
            loss = self.criterion(logits, labels) / self.accum_steps
            loss.backward()

            if (step + 1) % self.accum_steps == 0 or (step + 1) == len(loader):
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
                self.optimizer.step()
                self.optimizer.zero_grad()

            total_loss += loss.item() * self.accum_steps
            preds = (torch.sigmoid(logits) > 0.5).float()
            correct += (preds == labels).sum().item()
            total += labels.size(0)
            pbar.set_postfix(loss=f"{loss.item() * self.accum_steps:.4f}")

        return {"loss": total_loss / len(loader), "accuracy": correct / total}

    # ------------------------------------------------------------------
    @torch.no_grad()
    def validate(self, loader: DataLoader) -> dict[str, float]:
        self.model.eval()
        total_loss = 0.0
        correct = 0
        total = 0

        for images, labels in loader:
            images = images.to(self.device)
            labels = labels.to(self.device).float().unsqueeze(1)

            outputs = self.model(images)
            logits = outputs[:, 1:2]
            loss = self.criterion(logits, labels)

            total_loss += loss.item()
            preds = (torch.sigmoid(logits) > 0.5).float()
            correct += (preds == labels).sum().item()
            total += labels.size(0)

        return {"loss": total_loss / len(loader), "accuracy": correct / total}

    # ------------------------------------------------------------------
    def run(
        self,
        train_loader: DataLoader,
        val_loader: DataLoader,
        num_epochs: int = FT_EPOCHS,
        save_path: str | Path | None = None,
    ) -> dict:
        save_path = Path(save_path) if save_path else MODELS_DIR / "deepfake_finetuned.pth"
        best_val_loss = float("inf")

        logger.info("\n" + "=" * 70)
        logger.info("STARTING FINE-TUNING")
        logger.info("=" * 70)

        for epoch in range(1, num_epochs + 1):
            t0 = time.time()
            train_m = self.train_epoch(train_loader)
            val_m = self.validate(val_loader)
            self.scheduler.step()

            self.history["train_loss"].append(train_m["loss"])
            self.history["train_acc"].append(train_m["accuracy"])
            self.history["val_loss"].append(val_m["loss"])
            self.history["val_acc"].append(val_m["accuracy"])

            elapsed = time.time() - t0
            logger.info(
                f"Epoch {epoch:02d}/{num_epochs} | "
                f"train_loss={train_m['loss']:.4f}  train_acc={train_m['accuracy']:.3f} | "
                f"val_loss={val_m['loss']:.4f}  val_acc={val_m['accuracy']:.3f} | "
                f"{elapsed:.1f}s"
            )

            # Checkpoint best model
            if val_m["loss"] < best_val_loss:
                best_val_loss = val_m["loss"]
                save_path.parent.mkdir(parents=True, exist_ok=True)
                torch.save(
                    {
                        "model_state_dict": self.model.state_dict(),
                        "optimizer_state_dict": self.optimizer.state_dict(),
                        "epoch": epoch,
                        "val_loss": val_m["loss"],
                        "val_acc": val_m["accuracy"],
                    },
                    str(save_path),
                )
                logger.info(f"  -> Best model saved to {save_path}")

            # Early stopping
            self.early_stopping(val_m["loss"])
            if self.early_stopping.early_stop:
                logger.info(f"Early stopping at epoch {epoch}")
                break

        logger.info("\nFine-tuning complete!")
        logger.info(f"Best val_loss: {best_val_loss:.4f}")
        logger.info(f"Model saved to: {save_path}")

        # Save training history
        hist_path = save_path.with_suffix(".json")
        with open(hist_path, "w") as f:
            json.dump(self.history, f, indent=2)
        logger.info(f"History saved to: {hist_path}")

        return self.history


# ===================================================================
# CLI
# ===================================================================

def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune deepfake detector")
    parser.add_argument("--checkpoint", type=str, default=str(BEST_MODEL_PATH),
                        help="Path to existing model checkpoint")
    parser.add_argument("--data_dir", type=str, default=str(FACES_DIR),
                        help="Directory with train/val/test face crops")
    parser.add_argument("--epochs", type=int, default=FT_EPOCHS)
    parser.add_argument("--batch_size", type=int, default=BATCH_SIZE)
    parser.add_argument("--lr", type=float, default=FT_LEARNING_RATE,
                        help="Classifier head learning rate")
    parser.add_argument("--backbone_lr", type=float, default=FT_BACKBONE_LR,
                        help="Backbone learning rate")
    parser.add_argument("--freeze_blocks", type=int, default=FT_FREEZE_BLOCKS,
                        help="Freeze first N of 9 EfficientNet blocks")
    parser.add_argument("--accum_steps", type=int, default=GRAD_ACCUM_STEPS,
                        help="Gradient accumulation steps")
    parser.add_argument("--output", type=str,
                        default=str(MODELS_DIR / "deepfake_finetuned.pth"),
                        help="Output checkpoint path")
    args = parser.parse_args()

    # Reproducibility
    torch.manual_seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)

    # 1. Load pre-trained model
    logger.info("Loading pre-trained model...")
    model = load_pretrained_model(args.checkpoint, DEVICE)

    # 2. Freeze backbone blocks
    freeze_backbone_blocks(model, n_blocks=args.freeze_blocks)

    # 3. Build optimiser with differential LR
    optimizer = build_optimizer(
        model,
        head_lr=args.lr,
        backbone_lr=args.backbone_lr,
    )

    # 4. Build data loaders with augmentation
    train_tf = get_train_transforms()
    val_tf = get_val_transforms()
    train_loader, val_loader, test_loader = build_dataloaders(
        faces_dir=args.data_dir,
        batch_size=args.batch_size,
        train_transform=train_tf,
        val_transform=val_tf,
    )

    if len(train_loader.dataset) == 0:
        logger.error(
            f"No training data found in {args.data_dir}/train/. "
            "Run `python src/dataset_video.py` first to extract faces from videos."
        )
        return

    # 5. Fine-tune
    finetuner = FineTuner(
        model=model,
        optimizer=optimizer,
        device=DEVICE,
        accum_steps=args.accum_steps,
    )
    finetuner.run(
        train_loader=train_loader,
        val_loader=val_loader,
        num_epochs=args.epochs,
        save_path=args.output,
    )

    # 6. Evaluate on test set
    logger.info("\nEvaluating on test set...")
    test_metrics = finetuner.validate(test_loader)
    logger.info(
        f"Test results: loss={test_metrics['loss']:.4f}  "
        f"accuracy={test_metrics['accuracy']:.3f}"
    )


if __name__ == "__main__":
    main()
