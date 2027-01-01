"""Train the sound CNN. Uses the train and validation splits only, never the test set.

Run:  uv run python -m ml.sound.train

Saves the best epoch (by validation macro-F1) to models/sound_cnn.pt and its scores, including
recall per recorder, to reports/sound_cnn_val.json.
"""

import argparse
import copy
import json
import time
from collections import Counter

import torch
from torch import nn

from ml.droppings.metrics import scores
from ml.droppings.models import SmallCNN
from ml.droppings.train import pick_device
from ml.sound.data import CLASSES, ROOT, augment, load_split, log_mel

BATCH = 32
MIN_CLIPS = 20  # leave out recorder/class pairs with too few clips to give a useful recall


@torch.inference_mode()
def predict(model: nn.Module, x: torch.Tensor, device: str) -> torch.Tensor:
    model.eval()
    return torch.cat([model(b.to(device)).argmax(1).cpu() for b in x.split(128)])


def recall_per_recorder(
    predicted: torch.Tensor, actual: torch.Tensor, recorders: list[str]
) -> dict[str, dict]:
    """{recorder: {class: {recall, clips}}} for pairs with at least MIN_CLIPS clips."""
    pairs = list(zip(recorders, actual.tolist(), strict=True))
    total = Counter(pairs)
    hits = Counter(
        pair for pair, guess in zip(pairs, predicted.tolist(), strict=True) if guess == pair[1]
    )
    result: dict[str, dict] = {}
    for (recorder, label), clips in sorted(total.items()):
        if clips >= MIN_CLIPS:
            result.setdefault(recorder, {})[CLASSES[label]] = {
                "recall": hits[recorder, label] / clips,
                "clips": clips,
            }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--epochs", type=int, default=40, help="maximum epochs (default 40)")
    parser.add_argument("--patience", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = pick_device()
    audio, y, _ = load_split("train")
    x = log_mel(audio)
    audio, val_y, val_recorders = load_split("val")
    val_x = log_mel(audio)
    del audio

    model = SmallCNN(len(CLASSES), channels=1).to(device)
    weights = len(y) / (len(CLASSES) * torch.bincount(y, minlength=len(CLASSES)))
    loss_function = nn.CrossEntropyLoss(weight=weights.to(device), label_smoothing=0.05)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-2)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, max_lr=1e-3, total_steps=args.epochs * -(-len(y) // BATCH)
    )
    best, best_state, history, stale = {"macro_f1": -1.0}, None, [], 0
    for epoch in range(1, args.epochs + 1):
        start, total = time.time(), 0.0
        model.train()
        for index in torch.randperm(len(y)).split(BATCH):
            loss = loss_function(model(augment(x[index].to(device))), y[index].to(device))
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            schedule.step()
            total += loss.item() * len(index)
        predicted = predict(model, val_x, device)
        result = scores(predicted, val_y, CLASSES)
        history.append(
            {
                "epoch": epoch,
                "train_loss": total / len(y),
                "val_macro_f1": result["macro_f1"],
                "val_sick_recall": result["recall"]["Sick"],
            }
        )
        improved = result["macro_f1"] > best["macro_f1"]
        print(
            f"{epoch:2}/{args.epochs}  loss {total / len(y):.3f}  "
            f"val macro-F1 {result['macro_f1']:.3f}  Sick recall {result['recall']['Sick']:.3f}  "
            f"{time.time() - start:.0f}s{'  *' if improved else ''}",
            flush=True,
        )
        stale = 0 if improved else stale + 1
        if improved:
            per_recorder = recall_per_recorder(predicted, val_y, val_recorders)
            best = {**result, "epoch": epoch, "recall_per_recorder": per_recorder}
            best_state = copy.deepcopy(model.state_dict())
        elif stale >= args.patience:
            break

    print(json.dumps(best, indent=1))
    (ROOT / "models").mkdir(exist_ok=True)
    (ROOT / "reports").mkdir(exist_ok=True)
    state = {k: v.cpu() for k, v in best_state.items()}
    torch.save({"classes": CLASSES, "state": state}, ROOT / "models" / "sound_cnn.pt")
    report = {"best": best, "seed": args.seed, "history": history}
    (ROOT / "reports" / "sound_cnn_val.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
