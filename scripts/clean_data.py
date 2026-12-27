# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy>=2.1", "pillow>=11", "pyarrow>=18", "soundfile>=0.13", "soxr>=0.5"]
# ///
"""Clean the raw datasets: data/raw/ -> data/clean/. Raw files are never changed.

Run:  uv run scripts/clean_data.py

Writes to data/clean/ (rebuilt on every run):
  images.csv   path, label, set (main | pcr), original_filename
  sound.csv    path, label, recorder, recorded_at
  removed.csv  every image or clip left out, and why
"""

import csv
import hashlib
import io
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf
import soxr
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "clean"
DROPPINGS = RAW / "droppings"
SAMPLE_RATE = 16_000
WORKERS = 8

# Two images are the same photo if their 32x32 thumbnails correlate above this, in any
# rotation or mirroring. In this data, copies score > 0.98 and different photos < 0.97.
SAME_PHOTO = 0.975

LABELS = {
    "coccidiosis": "Coccidiosis",
    "healthy": "Healthy",
    "newcastle": "Newcastle",
    "salmonella": "Salmonella",
}
PCR_LABELS = ["Coccidiosis", "Healthy", "Newcastle", "Salmonella"]  # index = label id
SOUND_LABELS = {"Healthy": "Healthy", "Sick": "Sick", "None": "No call"}


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fields)
        writer.writeheader()
        writer.writerows(rows)


def thumbnail(image: Image.Image) -> np.ndarray:
    image.draft("RGB", (448, 448))  # decode large photos at reduced size
    image = image.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
    return np.asarray(image.resize((32, 32), Image.Resampling.BOX))


def droppings_thumbnail(filename: str) -> np.ndarray:
    with Image.open(DROPPINGS / "images" / filename) as image:
        return thumbnail(image)


def pcr_records(path: Path) -> list[tuple[str, str, np.ndarray]]:
    records = []
    for batch in pq.ParquetFile(path).iter_batches(16):
        for row in batch.to_pylist():
            with Image.open(io.BytesIO(row["image"]["bytes"])) as image:
                records.append((row["filename"], PCR_LABELS[row["label"]], thumbnail(image)))
    return records


def group_same_photos(thumbnails: np.ndarray) -> list[list[int]]:
    """Group indexes of images that show the same photo."""

    def unit(x: np.ndarray) -> np.ndarray:
        x = x.reshape(len(x), -1)
        x = x - x.mean(1, keepdims=True)
        return x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-6)

    parent = list(range(len(thumbnails)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    pixels = thumbnails.astype(np.float32)
    base = unit(pixels)
    for turns in range(4):
        for mirrored in (False, True):
            view = np.rot90(pixels, turns, (1, 2))
            view = view[:, :, ::-1] if mirrored else view
            for a, b in np.argwhere(base @ unit(view).T > SAME_PHOTO):
                parent[find(int(a))] = find(int(b))

    groups = defaultdict(list)
    for index in range(len(thumbnails)):
        groups[find(index)].append(index)
    return list(groups.values())


def clean_images(pool: ProcessPoolExecutor) -> tuple[list[dict], list[dict]]:
    labels = {r["filename"]: LABELS[r["label"]] for r in read_csv(DROPPINGS / "labels.csv")}
    images = []  # file (in the droppings download, or None), name, label, origin
    for r in read_csv(DROPPINGS / "sources.csv"):
        if r["original_filename"].startswith("pcr"):
            origin = "pcr copy"
        else:
            origin = "main" if r["source_id"] == "src01_main" else "unknown"
        images.append((r["filename"], r["original_filename"], labels[r["filename"]], origin))
    thumbs = list(pool.map(droppings_thumbnail, [i[0] for i in images], chunksize=50))
    for records in pool.map(pcr_records, sorted((RAW / "pcr" / "data").glob("*.parquet"))):
        for name, label, thumb in records:
            images.append((None, name, label, "pcr"))
            thumbs.append(thumb)

    kept, removed = [], []
    # Prefer the 224x224 version of a photo, so every kept image was shrunk the same way.
    preference = {"main": 0, "pcr copy": 1, "unknown": 2, "pcr": 3}
    for group in group_same_photos(np.stack(thumbs)):
        members = sorted((images[i] for i in group), key=lambda m: (preference[m[3]], m[1]))
        is_pcr = any(m[3].startswith("pcr") for m in members)
        in_main = any(not m[3].startswith("pcr") for m in members)
        best = members[0]
        if len({m[2] for m in members}) > 1:
            reason, best = "same photo has conflicting labels", None
        elif is_pcr and in_main:
            reason = "same photo is in the PCR test set"
            best = next(m for m in members if m[3] == "pcr copy")
        else:
            reason = "duplicate photo"
        for m in members:
            if m is best:
                continue
            # The parquet files only confirm labels; their 224x224 copies are what we keep.
            if m[3] != "pcr":
                removed.append({"file": m[0], "original": m[1], "origin": m[3], "reason": reason})
        if best is None:
            continue
        if best[0] is None:
            raise SystemExit(f"{best[1]} has no 224x224 copy in the droppings download")
        kept.append(
            {
                "path": f"images/{best[0]}",
                "label": best[2],
                "set": "pcr" if is_pcr else "main",
                "original_filename": best[1],
            }
        )
        shutil.copyfile(DROPPINGS / "images" / best[0], CLEAN / "images" / best[0])
    return sorted(kept, key=lambda r: r["path"]), removed


def convert_clip(job: tuple[Path, Path]) -> tuple[str, bool]:
    """Resample one clip to 16 kHz mono. Return its content hash and whether it is silent."""
    source, target = job
    audio, rate = sf.read(source, dtype="int16", always_2d=True)
    digest = hashlib.sha256(audio.tobytes()).hexdigest()
    mono = audio.astype(np.float32).mean(axis=1) / 32768
    sf.write(target, soxr.resample(mono, rate, SAMPLE_RATE), SAMPLE_RATE, subtype="PCM_16")
    return digest, bool(np.ptp(mono) == 0)


def clean_sound(pool: ProcessPoolExecutor) -> tuple[list[dict], list[dict]]:
    clips = []
    for folder, label in SOUND_LABELS.items():
        target = CLEAN / "sound" / label.lower().replace(" ", "_")
        target.mkdir(parents=True)
        clips += [
            (p, target / p.name, label) for p in sorted((RAW / "sound" / folder).glob("*.wav"))
        ]
    results = list(pool.map(convert_clip, [c[:2] for c in clips], chunksize=50))

    labels_by_hash = defaultdict(set)
    for (_, _, label), (digest, _) in zip(clips, results, strict=True):
        labels_by_hash[digest].add(label)
    kept, removed, seen = [], [], set()
    for (source, target, label), (digest, silent) in zip(clips, results, strict=True):
        if len(labels_by_hash[digest]) > 1:
            reason = "same clip has conflicting labels"
        elif digest in seen:
            reason = "duplicate clip"
        elif silent:
            reason = "no signal"
        else:
            seen.add(digest)
            recorder, recorded_at = source.stem.split("-")[:2]
            kept.append(
                {
                    "path": target.relative_to(CLEAN).as_posix(),
                    "label": label,
                    "recorder": recorder,
                    "recorded_at": recorded_at,
                }
            )
            continue
        target.unlink()
        removed.append(
            {"file": source.name, "original": source.name, "origin": "sound", "reason": reason}
        )
    return kept, removed


def main() -> None:
    if CLEAN.exists():
        shutil.rmtree(CLEAN)
    (CLEAN / "images").mkdir(parents=True)
    with ProcessPoolExecutor(WORKERS) as pool:
        images, removed_images = clean_images(pool)
        sound, removed_sound = clean_sound(pool)
    removed = removed_images + removed_sound
    write_csv(CLEAN / "images.csv", ["path", "label", "set", "original_filename"], images)
    write_csv(CLEAN / "sound.csv", ["path", "label", "recorder", "recorded_at"], sound)
    write_csv(CLEAN / "removed.csv", ["file", "original", "origin", "reason"], removed)

    for name in ("main", "pcr"):
        counts = Counter(r["label"] for r in images if r["set"] == name)
        print(f"images/{name}: {counts.total()} {dict(sorted(counts.items()))}")
    counts = Counter(r["label"] for r in sound)
    print(f"sound: {counts.total()} {dict(sorted(counts.items()))}")
    for (origin, reason), n in sorted(Counter((r["origin"], r["reason"]) for r in removed).items()):
        print(f"removed {n} [{origin}]: {reason}")


if __name__ == "__main__":
    main()
