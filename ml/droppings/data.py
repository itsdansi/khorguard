"""Load the droppings images listed in splits/images.csv."""

import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import BinaryIO

import numpy as np
import torch
from PIL import Image
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parents[2]
CLASSES = ["Coccidiosis", "Salmonella", "Newcastle", "Healthy"]
IMAGE_SIZE = 224
MEAN = (0.485, 0.456, 0.406)  # ImageNet statistics, expected by MobileNetV2
STD = (0.229, 0.224, 0.225)


def to_tensor(image: Image.Image) -> torch.Tensor:
    """Convert to a (3, 224, 224) uint8 tensor. Resizing squashes, like the dataset."""
    image = image.convert("RGB")
    if image.size != (IMAGE_SIZE, IMAGE_SIZE):
        image = image.resize((IMAGE_SIZE, IMAGE_SIZE), Image.Resampling.BILINEAR)
    return torch.from_numpy(np.array(image)).permute(2, 0, 1)


def read_image(path: Path | BinaryIO) -> torch.Tensor:
    with Image.open(path) as image:
        return to_tensor(image)


def load_split(split: str) -> tuple[torch.Tensor, torch.Tensor]:
    """Return every image (uint8) and label of one split."""
    with (ROOT / "splits" / "images.csv").open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == split]
    if not rows:
        raise ValueError(f"No images in split {split!r}")
    with ThreadPoolExecutor() as pool:
        images = list(pool.map(read_image, [ROOT / "data" / "clean" / r["path"] for r in rows]))
    return torch.stack(images), torch.tensor([CLASSES.index(r["label"]) for r in rows])


def normalize(images: torch.Tensor) -> torch.Tensor:
    """uint8 (N, 3, H, W) -> normalized float."""
    mean = torch.tensor(MEAN, device=images.device).view(1, 3, 1, 1)
    std = torch.tensor(STD, device=images.device).view(1, 3, 1, 1)
    return (images.float() / 255 - mean) / std


def augment(images: torch.Tensor) -> torch.Tensor:
    """Randomly flip, rotate, zoom, shift and relight each image. Input and output are uint8.

    Colour shifts are kept small because dropping colour is a real disease sign.
    """
    n, device = len(images), images.device

    def uniform(low: float, high: float) -> torch.Tensor:
        return torch.rand(n, device=device) * (high - low) + low

    angle, scale = uniform(-torch.pi, torch.pi), uniform(0.75, 1.1)
    flip = torch.where(uniform(0, 1) < 0.5, -1.0, 1.0)
    cos, sin = torch.cos(angle) * scale, torch.sin(angle) * scale
    matrix = torch.stack(
        [
            torch.stack([cos * flip, -sin, uniform(-0.1, 0.1)], dim=1),
            torch.stack([sin * flip, cos, uniform(-0.1, 0.1)], dim=1),
        ],
        dim=1,
    )
    grid = F.affine_grid(matrix, list(images.shape), align_corners=False)
    x = F.grid_sample(images.float(), grid, padding_mode="reflection", align_corners=False)
    mean = x.mean((1, 2, 3), keepdim=True)
    x = (x - mean) * uniform(0.8, 1.2).view(-1, 1, 1, 1) + mean  # contrast
    x = x * uniform(0.75, 1.25).view(-1, 1, 1, 1)  # brightness
    x = x * (torch.rand(n, 3, 1, 1, device=device) * 0.1 + 0.95)  # slight colour cast
    return x.clamp(0, 255).to(torch.uint8)
