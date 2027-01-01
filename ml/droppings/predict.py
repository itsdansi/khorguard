"""Classify one droppings photo with a trained model."""

from pathlib import Path
from typing import BinaryIO

import torch

from ml.droppings.data import ROOT, normalize, read_image
from ml.droppings.models import build_model

MODEL_PATH = ROOT / "models" / "droppings_mobilenet.pt"


class DroppingsClassifier:
    def __init__(self, model_path: Path = MODEL_PATH) -> None:
        checkpoint = torch.load(model_path, map_location="cpu", weights_only=True)
        self.classes = checkpoint["classes"]
        self.model = build_model(checkpoint["model"], len(self.classes), pretrained=False)
        self.model.load_state_dict(checkpoint["state"])
        self.model.eval()

    @torch.inference_mode()
    def predict_batch(self, images: torch.Tensor) -> torch.Tensor:
        """uint8 (N, 3, 224, 224) -> class probabilities (N, classes)."""
        return torch.cat([self.model(normalize(b)).softmax(1) for b in images.split(64)])

    def predict(self, image: Path | BinaryIO) -> dict[str, float]:
        return self.predict_frames(read_image(image).unsqueeze(0))

    def predict_frames(self, frames: torch.Tensor) -> dict[str, float]:
        """Average the probabilities of several photos of the same dropping."""
        probabilities = self.predict_batch(frames).mean(0)
        return dict(zip(self.classes, probabilities.tolist(), strict=True))
