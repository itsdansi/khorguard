from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, UploadFile
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel

from core.lib.exceptions import ModelNotLoadedError, UnsupportedMediaTypeError
from ml.droppings.predict import DroppingsClassifier
from ml.fusion import fuse

screening_router = APIRouter(prefix="/screening", tags=["Screening"])


class ScreeningResult(BaseModel):
    level: str
    message: str
    probabilities: dict[str, float]


@lru_cache
def get_classifier() -> DroppingsClassifier:
    return DroppingsClassifier(model_path=Path("models/droppings_cnn.pt"))


@screening_router.post("/photo")
def screen_photo(photo: Annotated[UploadFile, File()]) -> ScreeningResult:
    """Turn a close-up droppings photo into one action. A screening aid, not a diagnosis."""
    try:
        classifier = get_classifier()
    except FileNotFoundError as exc:
        raise ModelNotLoadedError(
            "Droppings model not found. Run: uv run python -m ml.droppings.train mobilenet"
        ) from exc

    try:
        probabilities = classifier.predict(photo.file)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise UnsupportedMediaTypeError("The file is not a readable image.") from exc

    level, message = fuse(probabilities)
    return ScreeningResult(level=level, message=message, probabilities=probabilities)
