"""Download the raw PoultryGuard datasets into data/raw/.

Run:  uv run --no-project scripts/download_data.py [droppings pcr sound] [--limit N]

Uses only the standard library. Safe to re-run: complete files are skipped.
Every file is checked against the size (and SHA-256, when published) of its source.
"""

import argparse
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
WORKERS = 8
ATTEMPTS = 6

# Hugging Face datasets, pinned to an exact revision so everyone gets the same data.
HF = {
    "droppings": (
        "iagovarela/poultry-disease-dataset",
        "eba0534ae62a17bd52b2d3868bdba9a98176c1e6",
    ),
    "pcr": ("Dianyo/fecal-health", "067cc553fd0639316c98689fc6331acf35072f0e"),
}
# SmartEars on Mendeley Data, version 2: class name -> folder id.
MENDELEY = "https://data.mendeley.com/public-api/datasets/dy6gtvt4mk/files"
SOUND_FOLDERS = {
    "Healthy": "5ce54fa3-3a4a-4edc-b8c8-9f22128a3eba",
    "Sick": "07693853-6beb-4c74-9f93-2ba6f2fb3cb7",
    "None": "1ef1d9ac-1414-4ddc-8187-a87a2800f97b",
}


@dataclass(frozen=True)
class Item:
    url: str
    path: Path
    size: int
    sha256: str | None


def fetch(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "dataset-downloader"})
    return urllib.request.urlopen(request, timeout=60)


def with_retries(action):
    for attempt in range(ATTEMPTS):
        try:
            return action()
        except (OSError, ValueError) as exc:  # network errors and failed checks
            code = getattr(exc, "code", None)
            permanent = code is not None and code < 500 and code not in (408, 429)
            if permanent or attempt == ATTEMPTS - 1:
                raise
            wait = 2**attempt
            if isinstance(exc, urllib.error.HTTPError):
                retry_after = exc.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    wait = max(wait, int(retry_after))
            time.sleep(min(wait, 300))


def get_json(url: str):
    def action():
        with fetch(url) as response:
            return json.load(response)

    return with_retries(action)


def safe_path(root: Path, name: str) -> Path:
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()):
        raise SystemExit(f"Refusing unsafe file name: {name}")
    return path


def list_hf(name: str) -> list[Item]:
    repo, revision = HF[name]
    info = get_json(f"https://huggingface.co/api/datasets/{repo}/revision/{revision}?blobs=true")
    return [
        Item(
            url=f"https://huggingface.co/datasets/{repo}/resolve/{revision}/{f['rfilename']}",
            path=safe_path(RAW / name, f["rfilename"]),
            size=f["size"],
            sha256=(f.get("lfs") or {}).get("sha256"),
        )
        for f in info["siblings"]
    ]


def list_sound() -> list[Item]:
    items = {}
    for label, folder in SOUND_FOLDERS.items():
        start = 0
        while True:
            page = get_json(
                f"{MENDELEY}?folder_id={folder}&version=2&$start={start}&$count=1000"
            )
            for f in page:
                details = f["content_details"]
                path = safe_path(RAW / "sound" / label, f["filename"])
                items[path] = Item(
                    details["download_url"], path, f["size"], details["sha256_hash"]
                )
            if len(page) < 1000:
                break
            start += 1000
    return list(items.values())


def download(item: Item) -> str | None:
    """Return None on success, or an error message."""
    if item.path.exists() and item.path.stat().st_size == item.size:
        return None
    item.path.parent.mkdir(parents=True, exist_ok=True)
    partial = item.path.with_name(item.path.name + ".part")

    def action():
        digest, size = hashlib.sha256(), 0
        with fetch(item.url) as response, partial.open("wb") as out:
            while chunk := response.read(1 << 20):
                out.write(chunk)
                digest.update(chunk)
                size += len(chunk)
        if size != item.size:
            raise ValueError(f"expected {item.size} bytes, got {size}")
        if item.sha256 and digest.hexdigest() != item.sha256:
            raise ValueError("SHA-256 mismatch")
        partial.replace(item.path)

    try:
        with_retries(action)
    except (OSError, ValueError) as exc:
        partial.unlink(missing_ok=True)
        return f"{item.path.name}: {exc}"
    return None


def main() -> int:
    names = ["droppings", "pcr", "sound"]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("datasets", nargs="*", help=f"any of: {', '.join(names)} (default: all)")
    parser.add_argument("--limit", type=int, help="only the first N files of each, for testing")
    args = parser.parse_args()
    if unknown := set(args.datasets) - set(names):
        parser.error(f"unknown dataset: {', '.join(sorted(unknown))}")

    failures = 0
    for name in args.datasets or names:
        items = list_sound() if name == "sound" else list_hf(name)
        items = items[: args.limit]
        total = sum(i.size for i in items) / 1e9
        print(f"{name}: {len(items)} files, {total:.2f} GB", flush=True)
        with ThreadPoolExecutor(WORKERS) as pool:
            for done, error in enumerate(pool.map(download, items), 1):
                if error:
                    failures += 1
                    print(f"  FAILED {error}", flush=True)
                if done % 1000 == 0:
                    print(f"  {name}: {done}/{len(items)}", flush=True)
        print(f"{name}: finished", flush=True)
    print(f"Done, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
