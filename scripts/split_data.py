# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.1"]
# ///
"""Split the cleaned data: data/clean/ -> splits/. Commit splits/ so everyone uses the same one.

Run:  uv run scripts/split_data.py

  splits/images.csv  70/15/15 per class. PCR images are all "external" (never for training).
  splits/sound.csv   about 70/15/15, with every recorder in exactly one split.
"""

import csv
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CLEAN, SPLITS = ROOT / "data" / "clean", ROOT / "splits"
SEED = 42
NAMES = ["train", "val", "test"]
SHARES = np.array([0.70, 0.15, 0.15])

# Sound: random recorder assignments to try, and the most of any class in val or test
# that may come from a single recorder.
CANDIDATES = 200_000
MAX_RECORDER_SHARE = 0.40


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def split_images(rows: list[dict], rng: np.random.Generator) -> list[dict]:
    by_class = defaultdict(list)
    for row in rows:
        if row["set"] == "main":
            by_class[row["label"]].append(row["path"])
    split = {}
    for label in sorted(by_class):
        paths = rng.permutation(sorted(by_class[label]))
        n_val, n_test = (round(len(paths) * share) for share in SHARES[1:])
        for i, path in enumerate(paths):
            split[path] = "val" if i < n_val else "test" if i < n_val + n_test else "train"
    return [
        {"path": r["path"], "label": r["label"], "split": split.get(r["path"], "external")}
        for r in rows
    ]


def split_sound(rows: list[dict], rng: np.random.Generator) -> list[dict]:
    recorders = sorted({r["recorder"] for r in rows})
    labels = sorted({r["label"] for r in rows})
    counts = np.zeros((len(recorders), len(labels)))
    for r in rows:
        counts[recorders.index(r["recorder"]), labels.index(r["label"])] += 1

    best_score, best = np.inf, None
    for _ in range(CANDIDATES // 1000):
        choice = rng.choice(3, size=(1000, len(recorders)), p=SHARES)
        member = np.stack([choice == s for s in range(3)], axis=1).astype(float)
        per_class = member @ counts  # candidate x split x class
        error = np.abs(per_class / counts.sum(0) - SHARES[None, :, None]).max((1, 2))
        largest = (member[:, 1:, :, None] * counts).max(2)
        dominated = (largest / np.maximum(per_class[:, 1:], 1)).max((1, 2)) > MAX_RECORDER_SHARE
        error[dominated] = np.inf
        if error.min() < best_score:
            best_score, best = error.min(), choice[error.argmin()]
    if best is None:
        raise SystemExit("No recorder split meets MAX_RECORDER_SHARE")
    split = {recorder: NAMES[s] for recorder, s in zip(recorders, best, strict=True)}
    return [
        {
            "path": r["path"],
            "label": r["label"],
            "recorder": r["recorder"],
            "split": split[r["recorder"]],
        }
        for r in rows
    ]


def report(title: str, rows: list[dict]) -> None:
    print(title)
    counts = Counter((r["split"], r["label"]) for r in rows)
    for name in [*NAMES, "external"]:
        classes = {label: n for (split, label), n in sorted(counts.items()) if split == name}
        if classes:
            print(f"  {name:9}{sum(classes.values()):5}  {classes}")


def main() -> None:
    SPLITS.mkdir(exist_ok=True)
    images = split_images(read_csv(CLEAN / "images.csv"), np.random.default_rng(SEED))
    sound = split_sound(read_csv(CLEAN / "sound.csv"), np.random.default_rng(SEED))
    write_csv(SPLITS / "images.csv", images)
    write_csv(SPLITS / "sound.csv", sound)
    report("images", images)
    report("sound", sound)
    for name in NAMES:
        used = Counter(r["recorder"] for r in sound if r["split"] == name)
        print(f"  {name}: {len(used)} recorders, largest {used.most_common(3)}")


if __name__ == "__main__":
    main()
