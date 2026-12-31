"""Training and export script for the Poultry Guard model.

Run: python -m app.ml.poultry.model
This exports a TorchScript file that app/api/detection/service.py can load.
"""

from pathlib import Path

import torch
import torchvision
from torchvision.models.detection.faster_rcnn import FastRCNNPredictor

from core.config import get_settings

OUTPUT_PATH = Path("models/khorguard.pt")


def build_model(num_classes: int) -> torch.nn.Module:
    model = torchvision.models.detection.fasterrcnn_mobilenet_v3_large_320_fpn(
        weights=None, weights_backbone=None
    )
    in_features = model.roi_heads.box_predictor.cls_score.in_features
    model.roi_heads.box_predictor = FastRCNNPredictor(in_features, num_classes)
    return model


def export(model: torch.nn.Module, path: Path = OUTPUT_PATH) -> None:
    model.eval()
    path.parent.mkdir(parents=True, exist_ok=True)
    scripted = torch.jit.script(model)
    scripted.save(str(path))
    print(f"Saved TorchScript model to {path}")


if __name__ == "__main__":
    settings = get_settings()
    # +1 for the background class in Faster R-CNN.
    num_classes = len(settings.class_names) + 1
    export(build_model(num_classes))
