"""Poultry health model.

This class is deliberately separate from the detection and segmentation models
so the trained health weights can be dropped in without touching anything else.

To plug in the real model:

1. Put the weights at the path in `settings.health_model_path`
   (default `models/khorguard_health.pt`).
2. Fill in `_load_weights` and `_run_inference` below.
3. Restart the API. `is_placeholder` flips to False and every caller,
   including the mobile app, starts reporting real results.

Until then the class runs in placeholder mode: it returns a deterministic,
clearly-labelled assessment so the whole stack - API, WebSocket, database and
app - can be built and tested end to end.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

import numpy as np

from core.config import get_settings
from core.lib.models import VisionModel

settings = get_settings()

HEALTHY = "healthy"
AT_RISK = "at_risk"
SICK = "sick"
UNKNOWN = "unknown"

# Signals the real model is expected to score. Keeping the keys stable here
# means the mobile app's UI does not change when the model lands.
INDICATOR_KEYS = (
    "posture",
    "plumage",
    "activity",
    "comb_colour",
    "crowding",
)


class PoultryHealthModel(VisionModel):
    """Assess the health of birds in a frame."""

    def __init__(self, model_path: str | Path | None = None) -> None:
        path = model_path if model_path is not None else settings.health_model_path
        self.model_path = Path(path)
        self.model: Any | None = None
        self.model_version = "placeholder-0.1"
        self.load()

    # ---- VisionModel interface -------------------------------------------

    @property
    def is_ready(self) -> bool:
        """The placeholder is always ready; that is the point of it."""
        return True

    @property
    def is_placeholder(self) -> bool:
        return self.model is None

    def load(self) -> None:
        if not self.model_path.is_file():
            self.model = None
            self.model_version = "placeholder-0.1"
            return

        self.model = self._load_weights(self.model_path)
        self.model_version = self.model_path.stem

    def predict(self, image: Any) -> Any:
        return self.assess(image)

    # ---- Real model hooks -------------------------------------------------

    def _load_weights(self, path: Path) -> Any:
        """Load the trained health model.

        Replace the body with whatever the model needs, for example:

            from ultralytics import YOLO
            return YOLO(str(path))

        or a TorchScript module:

            import torch
            return torch.jit.load(str(path), map_location=settings.model_device)
        """
        try:
            from ultralytics import YOLO

            return YOLO(str(path))
        except Exception:  # noqa: BLE001 - never let a bad file break the API
            return None

    def _run_inference(self, frame: np.ndarray) -> dict[str, Any] | None:
        """Run the loaded model on one BGR frame.

        Return None to fall back to the placeholder. Fill this in alongside
        `_load_weights` when the trained model is ready.
        """
        if self.model is None:
            return None

        results = self.model.predict(source=frame, verbose=False)
        if not results:
            return None

        result = results[0]
        boxes = getattr(result, "boxes", None)
        if boxes is None or len(boxes) == 0:
            return None

        names = getattr(self.model, "names", {})
        birds: list[dict[str, Any]] = []

        for index in range(len(boxes)):
            class_id = int(boxes.cls[index].item())
            raw_label = str(names.get(class_id, UNKNOWN)).lower()
            confidence = float(boxes.conf[index].item())
            x1, y1, x2, y2 = (float(v) for v in boxes.xyxy[index].cpu().tolist())

            if "sick" in raw_label or "unhealthy" in raw_label or "dead" in raw_label:
                status = SICK
            elif "risk" in raw_label or "weak" in raw_label:
                status = AT_RISK
            elif "healthy" in raw_label or "normal" in raw_label:
                status = HEALTHY
            else:
                status = UNKNOWN

            birds.append(
                {
                    "status": status,
                    "confidence": round(confidence, 4),
                    "box": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                    "indicators": {},
                }
            )

        return {"birds": birds}

    # ---- Placeholder ------------------------------------------------------

    def _placeholder(self, frame: np.ndarray, bird_count: int) -> dict[str, Any]:
        """A stable stand-in result.

        Derived from the frame's own pixels so the same image always gives the
        same answer, which keeps the app and its tests predictable. It is not a
        medical judgement and is always flagged as a placeholder.
        """
        digest = hashlib.sha256(
            np.ascontiguousarray(frame[:: max(1, frame.shape[0] // 32)]).tobytes()
        ).digest()

        indicators = {
            key: round(0.55 + (digest[position] % 45) / 100.0, 3)
            for position, key in enumerate(INDICATOR_KEYS)
        }

        score = round(sum(indicators.values()) / len(indicators) * 100, 1)

        if score >= 80:
            status = HEALTHY
        elif score >= 65:
            status = AT_RISK
        else:
            status = SICK

        count = max(bird_count, 1)
        sick = round(count * (1 - score / 100) * 0.6)
        at_risk = round(count * (1 - score / 100) * 0.4)
        healthy = max(0, count - sick - at_risk)

        birds = [
            {
                "status": status,
                "confidence": round(0.5 + (digest[index % len(digest)] % 40) / 100.0, 3),
                "box": None,
                "indicators": indicators,
            }
            for index in range(min(count, 10))
        ]

        return {
            "status": status,
            "score": score,
            "confidence": round(min(0.95, 0.55 + score / 300), 3),
            "birds_assessed": count,
            "healthy_count": healthy,
            "at_risk_count": at_risk,
            "sick_count": sick,
            "birds": birds,
            "indicators": indicators,
            "note": (
                "Placeholder result. No trained health model is loaded, so this "
                "is a deterministic stand-in and must not be used for decisions."
            ),
        }

    # ---- Public API -------------------------------------------------------

    def assess(self, frame: np.ndarray, bird_count: int = 0) -> dict[str, Any]:
        """Assess one BGR frame and return a health payload."""
        started = time.perf_counter()

        payload: dict[str, Any] | None = None

        if not self.is_placeholder:
            raw = self._run_inference(frame)

            if raw and raw.get("birds"):
                birds = raw["birds"]
                healthy = sum(1 for b in birds if b["status"] == HEALTHY)
                at_risk = sum(1 for b in birds if b["status"] == AT_RISK)
                sick = sum(1 for b in birds if b["status"] == SICK)
                total = len(birds)

                score = round((healthy + at_risk * 0.5) / total * 100, 1) if total else 0.0
                status = HEALTHY if score >= 80 else AT_RISK if score >= 65 else SICK

                payload = {
                    "status": status,
                    "score": score,
                    "confidence": round(
                        sum(b["confidence"] for b in birds) / total, 3
                    )
                    if total
                    else 0.0,
                    "birds_assessed": total,
                    "healthy_count": healthy,
                    "at_risk_count": at_risk,
                    "sick_count": sick,
                    "birds": birds,
                    "indicators": {},
                    "note": None,
                }

        if payload is None:
            payload = self._placeholder(frame, bird_count)

        payload["model_version"] = self.model_version
        payload["is_placeholder"] = self.is_placeholder
        payload["inference_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return payload
