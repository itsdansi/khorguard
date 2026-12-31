"""Poultry vision engine built on Ultralytics YOLO.

The file name is `engine.py` so it does not clash with the `yolo` module.

Expected model classes (change the keyword sets below to match your dataset):
  - chicken alive classes, e.g. "alive_chicken", "healthy_chicken"
  - chicken dead classes, e.g. "dead_chicken"
  - any other class, e.g. "predator", is kept in generic detections only
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from core.lib.models import VisionModel

ImageInput = str | Path | Image.Image | np.ndarray

DEFAULT_CHICKEN_KEYWORDS = (
    "chicken",
    "hen",
    "chick",
    "rooster",
    "poultry",
    "broiler",
    "layer",
)
DEFAULT_DEAD_KEYWORDS = ("dead", "carcass", "died", "deceased")


class PoultryYOLO(VisionModel):
    """Detect, classify and count chickens in an image with a YOLO model.

    The model loads lazily on the first prediction call, so creating the
    object does not need weights on disk.
    """

    def __init__(
        self,
        model_path: str | Path = "models/poultry_yolo.pt",
        device: str | None = None,
        chicken_keywords: Iterable[str] = DEFAULT_CHICKEN_KEYWORDS,
        dead_keywords: Iterable[str] = DEFAULT_DEAD_KEYWORDS,
        default_conf: float = 0.25,
        default_iou: float = 0.45,
        default_imgsz: int = 640,
        default_max_det: int = 300,
    ) -> None:
        self.model_path = Path(model_path)
        self.device = device
        self.chicken_keywords = tuple(k.lower() for k in chicken_keywords)
        self.dead_keywords = tuple(k.lower() for k in dead_keywords)
        self.default_conf = default_conf
        self.default_iou = default_iou
        self.default_imgsz = default_imgsz
        self.default_max_det = default_max_det
        self._model: Any | None = None

    # ------------------------------------------------------------------ model
    @property
    def is_ready(self) -> bool:
        return self._model is not None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        """Load the YOLO model now. Raises if the weights file is missing."""
        if self._model is not None:
            return
        if not self.model_path.exists():
            raise FileNotFoundError(f"YOLO weights not found at '{self.model_path}'.")
        from ultralytics import YOLO  # imported here so the module imports fast

        model = YOLO(str(self.model_path))
        if self.device is not None:
            model.to(self.device)
        self._model = model

    def _ensure_loaded(self) -> Any:
        self.load()
        assert self._model is not None
        return self._model

    def predict(self, image: ImageInput, **kwargs: Any) -> Any:
        """Generic predict, as required by VisionModel. See `detect`."""
        return self.detect(image, **kwargs)

    # -------------------------------------------------------------- predicates
    def is_chicken_label(self, label: str) -> bool:
        low = label.lower()
        return any(word in low for word in self.chicken_keywords)

    def is_dead_label(self, label: str) -> bool:
        low = label.lower()
        return any(word in low for word in self.dead_keywords)

    # ---------------------------------------------------------------- detect
    def detect(
        self,
        image: ImageInput,
        *,
        conf: float | None = None,
        iou: float | None = None,
        imgsz: int | None = None,
        max_det: int | None = None,
        classes: list[int] | None = None,
    ) -> tuple[list[ChickenDetection], int, int]:
        """Run YOLO on the image and return (detections, width, height)."""
        model = self._ensure_loaded()
        source, width, height = self._as_source(image)

        results = model.predict(
            source=source,
            conf=conf if conf is not None else self.default_conf,
            iou=iou if iou is not None else self.default_iou,
            imgsz=imgsz if imgsz is not None else self.default_imgsz,
            max_det=max_det if max_det is not None else self.default_max_det,
            classes=classes,
            verbose=False,
        )
        result = results[0]
        names: dict[int, str] = result.names
        image_area = float(width * height)

        detections: list[ChickenDetection] = []
        boxes = result.boxes
        if boxes is not None:
            xyxy = boxes.xyxy.cpu().numpy()
            scores = boxes.conf.cpu().numpy()
            class_ids = boxes.cls.cpu().numpy().astype(int)
            for coords, score, class_id in zip(xyxy, scores, class_ids, strict=True):
                label = str(names.get(int(class_id), f"class_{class_id}"))
                x1, y1, x2, y2 = (float(v) for v in coords)
                area = max(0.0, x2 - x1) * max(0.0, y2 - y1)
                detections.append(
                    ChickenDetection(
                        label=label,
                        confidence=float(score),
                        box=BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
                        is_chicken=self.is_chicken_label(label),
                        is_dead=self.is_dead_label(label),
                        box_area_ratio=min(1.0, area / image_area) if image_area > 0 else 0.0,
                    )
                )
        return detections, width, height

    # ------------------------------------------------------------- chickens
    def detect_chickens(
        self,
        image: ImageInput,
        *,
        conf: float | None = None,
        iou: float | None = None,
        imgsz: int | None = None,
        max_det: int | None = None,
        min_box_area_ratio: float = 0.0,
    ) -> list[ChickenDetection]:
        """Return only chicken detections (alive and dead).

        `min_box_area_ratio` drops tiny boxes, for example far-away birds.
        """
        detections, _, _ = self.detect(image, conf=conf, iou=iou, imgsz=imgsz, max_det=max_det)
        return [d for d in detections if d.is_chicken and d.box_area_ratio >= min_box_area_ratio]

    def has_chicken(
        self,
        image: ImageInput,
        *,
        min_count: int = 1,
        conf: float | None = None,
        iou: float | None = None,
        imgsz: int | None = None,
        max_det: int | None = None,
        min_box_area_ratio: float = 0.0,
    ) -> bool:
        """True if the image has at least `min_count` chickens."""
        chickens = self.detect_chickens(
            image,
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            max_det=max_det,
            min_box_area_ratio=min_box_area_ratio,
        )
        return len(chickens) >= max(1, min_count)

    # ---------------------------------------------------------- dead or alive
    def detect_dead_chickens(
        self,
        image: ImageInput,
        *,
        conf: float | None = None,
        iou: float | None = None,
        imgsz: int | None = None,
        max_det: int | None = None,
        min_box_area_ratio: float = 0.0,
    ) -> list[ChickenDetection]:
        """Return only dead chicken detections."""
        chickens = self.detect_chickens(
            image,
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            max_det=max_det,
            min_box_area_ratio=min_box_area_ratio,
        )
        return [d for d in chickens if d.is_dead]

    def detect_alive_chickens(
        self,
        image: ImageInput,
        *,
        conf: float | None = None,
        iou: float | None = None,
        imgsz: int | None = None,
        max_det: int | None = None,
        min_box_area_ratio: float = 0.0,
    ) -> list[ChickenDetection]:
        """Return only alive chicken detections."""
        chickens = self.detect_chickens(
            image,
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            max_det=max_det,
            min_box_area_ratio=min_box_area_ratio,
        )
        return [d for d in chickens if not d.is_dead]

    def has_dead_chicken(
        self,
        image: ImageInput,
        *,
        min_count: int = 1,
        conf: float | None = None,
        iou: float | None = None,
        imgsz: int | None = None,
        max_det: int | None = None,
        min_box_area_ratio: float = 0.0,
    ) -> bool:
        """True if the image has at least `min_count` dead chickens."""
        dead = self.detect_dead_chickens(
            image,
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            max_det=max_det,
            min_box_area_ratio=min_box_area_ratio,
        )
        return len(dead) >= max(1, min_count)

    # ---------------------------------------------------------------- count
    def count_chickens(
        self,
        image: ImageInput,
        *,
        conf: float | None = None,
        iou: float | None = None,
        imgsz: int | None = None,
        max_det: int | None = None,
        min_box_area_ratio: float = 0.0,
        include_alive: bool = True,
        include_dead: bool = True,
        min_confidence: float | None = None,
    ) -> ChickenCount:
        """Count chickens with tunable YOLO parameters.

        conf / iou / imgsz / max_det are passed to YOLO.
        min_box_area_ratio drops boxes smaller than this part of the image.
        include_alive / include_dead select which health states count.
        min_confidence applies an extra filter after YOLO.
        """
        chickens = self.detect_chickens(
            image,
            conf=conf,
            iou=iou,
            imgsz=imgsz,
            max_det=max_det,
            min_box_area_ratio=min_box_area_ratio,
        )
        if min_confidence is not None:
            chickens = [d for d in chickens if d.confidence >= min_confidence]

        by_label: dict[str, int] = {}
        alive = 0
        dead = 0
        for d in chickens:
            if d.is_dead:
                dead += 1
                if not include_dead:
                    continue
            else:
                alive += 1
                if not include_alive:
                    continue
            by_label[d.label] = by_label.get(d.label, 0) + 1

        width, height = self._image_size(image)
        total = sum(by_label.values())
        return ChickenCount(
            total=total,
            alive=alive if include_alive else 0,
            dead=dead if include_dead else 0,
            by_label=by_label,
            image_width=width,
            image_height=height,
        )

    # --------------------------------------------------------------- helpers
    def _as_source(self, image: ImageInput) -> tuple[Any, int, int]:
        if isinstance(image, (str, Path)):
            path = Path(image)
            if not path.exists():
                raise FileNotFoundError(f"Image not found: '{path}'")
            with Image.open(path) as img:
                width, height = img.size
            return str(path), width, height
        if isinstance(image, Image.Image):
            width, height = image.size
            return np.asarray(image.convert("RGB")), width, height
        if isinstance(image, np.ndarray):
            height, width = image.shape[:2]
            return image, width, height
        raise TypeError("image must be a path, PIL image or numpy array.")

    def _image_size(self, image: ImageInput) -> tuple[int, int]:
        if isinstance(image, (str, Path)):
            with Image.open(image) as img:
                return img.size
        if isinstance(image, Image.Image):
            return image.size
        if isinstance(image, np.ndarray):
            height, width = image.shape[:2]
            return width, height
        raise TypeError("image must be a path, PIL image or numpy array.")
