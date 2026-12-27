import io
from functools import partial

import torch
from PIL import Image, UnidentifiedImageError

from app.config import Settings
from app.ml.preprocessing import preprocess
from app.schemas.detection import BoundingBox, Detection, DetectionResponse


class Detector:
    """Runs object detection on an image. Loads the TorchScript model once at startup."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.device = torch.device(settings.model_device)
        self.model = self._load_model()

    @property
    def is_ready(self) -> bool:
        return self.model is not None

    def _load_model(self) -> torch.nn.Module | None:
        path = self.settings.model_path
        if not path.exists():
            return None
        model = torch.jit.load(str(path), map_location=self.device)
        model.eval()
        return model

    @torch.inference_mode()
    def predict(self, image_bytes: bytes) -> DetectionResponse:
        if self.model is None:
            raise RuntimeError(
                f"Model not loaded. Put model weights at '{self.settings.model_path}'."
            )

        try:
            image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        except UnidentifiedImageError as exc:
            raise ValueError("Could not read image bytes.") from exc

        width, height = image.size
        tensor = preprocess(image, image_size=self.settings.image_size).to(self.device)

        # Expected output: {"boxes": (N, 4) xyxy, "scores": (N,), "labels": (N,)}
        output = self.model([tensor])[0]
        boxes = output["boxes"].cpu()
        scores = output["scores"].cpu()
        labels = output["labels"].cpu()

        detections: list[Detection] = []
        for box, score, label in zip(boxes, scores, labels, strict=True):
            if float(score) < self.settings.confidence_threshold:
                continue
            label_index = int(label)
            label_name = (
                self.settings.class_names[label_index]
                if 0 <= label_index < len(self.settings.class_names)
                else f"class_{label_index}"
            )
            x1, y1, x2, y2 = (float(v) for v in box)
            detections.append(
                Detection(
                    label=label_name,
                    confidence=float(score),
                    box=BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
                )
            )

        return DetectionResponse(
            count=len(detections),
            image_width=width,
            image_height=height,
            detections=detections,
        )
