"""Train a droppings classifier. Uses the train and validation splits only, never the test sets.

Run:  uv run python -m ml.droppings.train cnn
      uv run python -m ml.droppings.train mobilenet

Saves the best epoch (by validation macro-F1) to models/droppings_<name>.pt and its scores to
reports/droppings_<name>_val.json.
"""

import argparse
import copy
import json
import time

import torch
from torch import nn

from ml.droppings.data import CLASSES, ROOT, augment, load_split, normalize
from ml.droppings.metrics import scores
from ml.droppings.models import build_model

BATCH = 32


def pick_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


@torch.inference_mode()
def predict_logits(model: nn.Module, images: torch.Tensor, device: str) -> torch.Tensor:
    model.eval()
    batches = [model(normalize(b.to(device))).cpu() for b in images.split(128)]
    return torch.cat(batches)


class Trainer:
    def __init__(self, model: nn.Module, device: str, limit: int | None) -> None:
        self.model, self.device = model.to(device), device
        self.x, self.y = load_split("train")
        self.val_x, self.val_y = load_split("val")
        if limit:  # the files are ordered by class, so take a random sample
            index = torch.randperm(len(self.y))[:limit]
            self.x, self.y = self.x[index], self.y[index]
        counts = torch.bincount(self.y, minlength=len(CLASSES)).clamp(min=1)
        # Rare classes (Newcastle) count more in the loss.
        weights = len(self.y) / (len(CLASSES) * counts)
        self.loss = nn.CrossEntropyLoss(weight=weights.to(device), label_smoothing=0.05)
        self.best = {"macro_f1": -1.0}
        self.best_state = None
        self.history = []

    def run(self, stage: str, epochs: int, lr: float, patience: int) -> None:
        """Train the unfrozen layers. Stop after `patience` epochs without improvement."""
        parameters = [p for p in self.model.parameters() if p.requires_grad]
        optimizer = torch.optim.AdamW(parameters, lr=lr, weight_decay=1e-2)
        steps = epochs * -(-len(self.y) // BATCH)
        schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, max_lr=lr, total_steps=steps)
        stale = 0
        for epoch in range(1, epochs + 1):
            start, total = time.time(), 0.0
            self.model.train()
            for module in self.model.modules():
                # Frozen batch-norm layers keep their ImageNet statistics.
                if isinstance(module, nn.BatchNorm2d) and not module.weight.requires_grad:
                    module.eval()
            for index in torch.randperm(len(self.y)).split(BATCH):
                x = normalize(augment(self.x[index].to(self.device)))
                loss = self.loss(self.model(x), self.y[index].to(self.device))
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
                schedule.step()
                total += loss.item() * len(index)
            result = scores(
                predict_logits(self.model, self.val_x, self.device).argmax(1), self.val_y, CLASSES
            )
            train_loss = total / len(self.y)
            self.history.append(
                {
                    "stage": stage,
                    "epoch": epoch,
                    "train_loss": train_loss,
                    "val_macro_f1": result["macro_f1"],
                    "val_newcastle_recall": result["recall"]["Newcastle"],
                }
            )
            improved = result["macro_f1"] > self.best["macro_f1"]
            print(
                f"{stage} {epoch:2}/{epochs}  loss {train_loss:.3f}  "
                f"val macro-F1 {result['macro_f1']:.3f}  "
                f"Newcastle recall {result['recall']['Newcastle']:.3f}  "
                f"{time.time() - start:.0f}s{'  *' if improved else ''}",
                flush=True,
            )
            stale = 0 if improved else stale + 1
            if improved:
                self.best = {**result, "stage": stage, "epoch": epoch}
                self.best_state = copy.deepcopy(self.model.state_dict())
            elif stale >= patience:
                break
        self.model.load_state_dict(self.best_state)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("model", choices=["cnn", "mobilenet"])
    parser.add_argument("--epochs", type=int, default=40, help="maximum epochs (default 40)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--limit", type=int, help="train on N random images and save nothing (testing)"
    )
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    trainer = Trainer(build_model(args.model, len(CLASSES)), pick_device(), args.limit)
    summary = {}
    if args.model == "cnn":
        trainer.run("scratch", args.epochs, lr=1e-3, patience=10)
    else:
        model = trainer.model
        for parameter in model.features.parameters():
            parameter.requires_grad = False
        trainer.run("head", min(8, args.epochs), lr=1e-3, patience=8)
        summary["head_only"] = trainer.best
        # Unfreeze the later blocks, but keep every batch-norm layer frozen.
        for block in model.features[7:]:
            for module in block.modules():
                if isinstance(module, nn.Conv2d):
                    for parameter in module.parameters():
                        parameter.requires_grad = True
        trainer.run("fine-tune", args.epochs, lr=1e-4, patience=8)
    summary["best"] = trainer.best
    print(json.dumps(trainer.best, indent=1))
    if args.limit:
        return

    (ROOT / "models").mkdir(exist_ok=True)
    (ROOT / "reports").mkdir(exist_ok=True)
    state = {k: v.cpu() for k, v in trainer.best_state.items()}
    torch.save(
        {"model": args.model, "classes": CLASSES, "state": state},
        ROOT / "models" / f"droppings_{args.model}.pt",
    )
    summary |= {"seed": args.seed, "history": trainer.history}
    report = ROOT / "reports" / f"droppings_{args.model}_val.json"
    report.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
