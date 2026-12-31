"""Classification scores."""

import hashlib
import json
from pathlib import Path

import torch


def scores(predicted: torch.Tensor, actual: torch.Tensor, classes: list[str]) -> dict:
    n = len(classes)
    confusion = torch.bincount(actual * n + predicted, minlength=n * n).view(n, n)
    correct = confusion.diag().float()
    recall = correct / confusion.sum(1).clamp(min=1)
    precision = correct / confusion.sum(0).clamp(min=1)
    f1 = 2 * correct / (confusion.sum(0) + confusion.sum(1)).clamp(min=1)
    return {
        "macro_f1": f1.mean().item(),
        "accuracy": (correct.sum() / confusion.sum()).item(),
        "recall": dict(zip(classes, recall.tolist(), strict=True)),
        "precision": dict(zip(classes, precision.tolist(), strict=True)),
        "confusion": confusion.tolist(),  # rows = actual, columns = predicted
    }


def save_evaluation(path: Path, model_path: Path, split: str, result: dict, rules: dict) -> None:
    """Save scores with the model file's hash, so a result can be matched to its model."""
    report = {
        "split": split,
        "model": model_path.name,
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        **result,
        "by_cutoff": rules,
    }
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {path}")
