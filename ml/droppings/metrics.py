"""Classification scores."""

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
