"""Check how well simple shortcuts separate the sound classes, without using the test set.

Run:  uv run python -m ml.sound.shortcuts

  loudness          overall level, peak and level variation only
  average spectrum  the clip's mean level in each frequency band, with no timing. It contains the
                    background and microphone, but also the pitch of any calls.

Each is a linear model trained on the train split and scored on validation. The CNN should beat
both clearly; otherwise it may not be listening to calls. Saves reports/sound_shortcuts_val.json.
"""

import json

import torch
from torch.nn import functional as F

from ml.droppings.metrics import scores
from ml.sound.data import CLASSES, ROOT, load_split, log_mel


def loudness(audio: torch.Tensor) -> torch.Tensor:
    frames = audio.unfold(1, 1600, 1600).square().mean(2).add(1e-10).log10() * 10
    level = audio.square().mean(1).add(1e-10).log10() * 10
    peak = audio.abs().amax(1).add(1e-5).log10() * 20
    return torch.stack([level, peak, frames.std(1)], dim=1)


def linear_probe(train_x: torch.Tensor, train_y: torch.Tensor, val_x: torch.Tensor) -> torch.Tensor:
    """Fit class-weighted logistic regression and return the predicted classes."""
    mean, std = train_x.mean(0), train_x.std(0).clamp(min=1e-6)
    train_x, val_x = (train_x - mean) / std, (val_x - mean) / std
    counts = torch.bincount(train_y, minlength=len(CLASSES)).clamp(min=1)
    class_weights = len(train_y) / (len(CLASSES) * counts)
    weight = torch.zeros(train_x.shape[1], len(CLASSES), requires_grad=True)
    bias = torch.zeros(len(CLASSES), requires_grad=True)
    optimizer = torch.optim.LBFGS([weight, bias], max_iter=300, line_search_fn="strong_wolfe")

    def step() -> torch.Tensor:
        optimizer.zero_grad()
        loss = F.cross_entropy(train_x @ weight + bias, train_y, weight=class_weights)
        loss = loss + 1e-3 * weight.square().sum()
        loss.backward()
        return loss

    optimizer.step(step)
    return (val_x @ weight + bias).argmax(1).detach()


def main() -> None:
    train_audio, train_y, _ = load_split("train")
    val_audio, val_y, _ = load_split("val")
    features = {
        "loudness": loudness,
        "average spectrum": lambda audio: log_mel(audio).mean(3).flatten(1),
    }
    report = {}
    for name, extract in features.items():
        predicted = linear_probe(extract(train_audio), train_y, extract(val_audio))
        report[name] = scores(predicted, val_y, CLASSES)
        recall = "  ".join(f"{k} {v:.3f}" for k, v in report[name]["recall"].items())
        print(f"{name:17} macro-F1 {report[name]['macro_f1']:.3f}  recall: {recall}")
    path = ROOT / "reports" / "sound_shortcuts_val.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
