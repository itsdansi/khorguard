"""Health feature service layer.

Everything that touches the health model goes through here, so the router stays
thin and the model can be swapped without the API changing.
"""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from core.config import get_settings
from core.db.models import HealthRecord, HealthStatus, SourceType
from ml.poultry_health.model import PoultryHealthModel

settings = get_settings()

# One shared instance. Loading weights is expensive and thread-safe reads are
# fine for inference.
health_model = PoultryHealthModel()


def decode_frame(data: bytes) -> np.ndarray | None:
    array = np.frombuffer(data, np.uint8)
    return cv2.imdecode(array, cv2.IMREAD_COLOR)


def assess_bytes(data: bytes, bird_count: int = 0) -> dict[str, Any]:
    frame = decode_frame(data)

    if frame is None:
        raise ValueError("Could not decode the image.")

    return health_model.assess(frame, bird_count=bird_count)


def to_record(
    result: dict[str, Any],
    flock_id: str | None,
    source: str = "camera",
    note: str | None = None,
) -> HealthRecord:
    """Map a model payload onto a database row."""
    try:
        status = HealthStatus(result.get("status", "unknown"))
    except ValueError:
        status = HealthStatus.UNKNOWN

    try:
        source_type = SourceType(source)
    except ValueError:
        source_type = SourceType.CAMERA

    return HealthRecord(
        flock_id=flock_id,
        status=status,
        score=result.get("score", 0.0),
        confidence=result.get("confidence", 0.0),
        birds_assessed=result.get("birds_assessed", 0),
        healthy_count=result.get("healthy_count", 0),
        at_risk_count=result.get("at_risk_count", 0),
        sick_count=result.get("sick_count", 0),
        indicators=result.get("indicators", {}),
        model_version=result.get("model_version", "placeholder"),
        source=source_type,
        note=note or result.get("note"),
    )
