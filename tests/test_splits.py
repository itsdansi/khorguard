"""Guard the committed splits against data leakage."""

import csv
from collections import defaultdict
from pathlib import Path

SPLITS = Path(__file__).resolve().parents[1] / "splits"


def rows(name: str) -> list[dict]:
    with (SPLITS / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_each_file_is_listed_once() -> None:
    for name in ("images.csv", "sound.csv"):
        paths = [r["path"] for r in rows(name)]
        assert len(paths) == len(set(paths))


def test_every_split_has_every_class() -> None:
    for name, splits, classes in (
        ("images.csv", {"train", "val", "test", "external"}, 4),
        ("sound.csv", {"train", "val", "test"}, 3),
    ):
        found = defaultdict(set)
        for r in rows(name):
            found[r["split"]].add(r["label"])
        assert set(found) == splits
        assert all(len(labels) == classes for labels in found.values())


def test_no_recorder_is_in_two_splits() -> None:
    splits = defaultdict(set)
    for r in rows("sound.csv"):
        splits[r["recorder"]].add(r["split"])
    assert all(len(s) == 1 for s in splits.values())
