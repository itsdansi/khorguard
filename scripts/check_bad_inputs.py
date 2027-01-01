"""See what the app answers for poor or unrelated input. Uses validation data only.

Run:  uv run python -m scripts.check_bad_inputs [unrelated photos ...]

Saves reports/bad_inputs.json.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import torch
from torchvision.transforms.functional import gaussian_blur

from ml.droppings.data import CLASSES, ROOT, load_split, read_image
from ml.droppings.predict import DroppingsClassifier
from ml.fusion import SND_CUT, fuse
from ml.sound.data import CLASSES as SOUND_CLASSES
from ml.sound.data import CLIP_SAMPLES
from ml.sound.predict import SoundClassifier

PHOTOS = 200


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("photos", nargs="*", type=Path, help="photos that do not show droppings")
    args = parser.parse_args()
    torch.manual_seed(42)
    model = DroppingsClassifier()
    report: dict[str, dict] = {"photo_quality": {}, "unrelated": {}, "sound": {}}

    images, y = load_split("val")
    index = torch.randperm(len(y))[:PHOTOS]
    images, sick = images[index], y[index] != CLASSES.index("Healthy")
    versions = {
        "original": images,
        "slight blur": gaussian_blur(images, 13, 2.0),
        "strong blur": gaussian_blur(images, 41, 8.0),
        "very dark": (images * 0.15).to(torch.uint8),
    }
    print(f"{PHOTOS} validation photos, {int(sick.sum())} diseased")
    for name, batch in versions.items():
        levels = [
            fuse(dict(zip(CLASSES, p, strict=True)))[0] for p in model.predict_batch(batch).tolist()
        ]
        missed = sum(a == "OK" for a, s in zip(levels, sick.tolist(), strict=True) if s)
        report["photo_quality"][name] = {
            "levels": dict(Counter(levels)),
            "diseased_answered_ok": missed,
        }
        print(f"  {name:12} {dict(Counter(levels))}  diseased answered OK: {missed}")

    unrelated = {path.name: read_image(path) for path in args.photos}
    unrelated["plain grey"] = torch.full((3, 224, 224), 128, dtype=torch.uint8)
    unrelated["random noise"] = torch.randint(256, (3, 224, 224), dtype=torch.uint8)
    print("Unrelated photos")
    for name, image in unrelated.items():
        probs = dict(zip(CLASSES, model.predict_batch(image[None])[0].tolist(), strict=True))
        level, message = fuse(probs)
        report["unrelated"][name] = {"level": level, "message": message, "probabilities": probs}
        print(f"  {name:16} {level}: {message} (top {max(probs.values()):.2f})")

    sounds = {
        "digital silence": torch.zeros(CLIP_SAMPLES),
        "faint hiss": torch.randn(CLIP_SAMPLES) * 0.001,
        "loud hiss": torch.randn(CLIP_SAMPLES) * 0.1,
        "440 Hz tone": torch.sin(2 * torch.pi * 440 * torch.arange(CLIP_SAMPLES) / 16_000) * 0.3,
    }
    print("Sounds without birds")
    for name, clip in sounds.items():
        values = SoundClassifier().predict_batch(clip[None])[0].tolist()
        probs = dict(zip(SOUND_CLASSES, values, strict=True))
        top = max(probs, key=probs.get)
        used = top != "No call" and probs[top] >= SND_CUT
        report["sound"][name] = {"top": top, "used_by_rules": used, "probabilities": probs}
        print(f"  {name:16} {top} {probs[top]:.2f}  used by the rules: {used}")

    path = ROOT / "reports" / "bad_inputs.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
