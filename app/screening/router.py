from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, UploadFile
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel

from core.lib.exceptions import ModelNotLoadedError, UnsupportedMediaTypeError, ValidationError
from ml.droppings.predict import DroppingsClassifier
from ml.fusion import fuse
from ml.sound.predict import SoundClassifier, SoundFormatError, SoundTooShortError

screening_router = APIRouter(prefix="/screening", tags=["Screening"])


class ScreeningResult(BaseModel):
    level: str
    message: str
    probabilities: dict[str, float]


class CombinedScreeningResult(ScreeningResult):
    sound_probabilities: dict[str, float] | None


@lru_cache
def get_classifier() -> DroppingsClassifier:
    return DroppingsClassifier(model_path=Path("models/droppings_cnn.pt"))


@lru_cache
def get_sound_classifier() -> SoundClassifier:
    return SoundClassifier()


def classify_photo(photo: UploadFile) -> dict[str, float]:
    try:
        classifier = get_classifier()
    except FileNotFoundError as exc:
        raise ModelNotLoadedError(
            "Droppings model not found. Run: uv run python -m ml.droppings.train mobilenet"
        ) from exc

    try:
        return classifier.predict(photo.file)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise UnsupportedMediaTypeError("The file is not a readable image.") from exc


def classify_sound(sound: UploadFile) -> dict[str, float]:
    try:
        classifier = get_sound_classifier()
    except FileNotFoundError as exc:
        raise ModelNotLoadedError(
            "Sound model not found. Run: uv run python -m ml.sound.train"
        ) from exc

    try:
        return classifier.predict(sound.file)
    except SoundFormatError as exc:
        raise UnsupportedMediaTypeError(str(exc)) from exc
    except SoundTooShortError as exc:
        raise ValidationError(str(exc)) from exc


@screening_router.post("")
def screen(
    photo: Annotated[UploadFile, File()],
    sound: Annotated[UploadFile | None, File()] = None,
) -> CombinedScreeningResult:
    """Turn a close-up droppings photo and an optional WAV recording into one action.

    A screening aid, not a diagnosis.
    """
    probabilities = classify_photo(photo)
    sound_probabilities = classify_sound(sound) if sound else None
    level, message = fuse(probabilities, sound_probabilities)
    return CombinedScreeningResult(
        level=level,
        message=message,
        probabilities=probabilities,
        sound_probabilities=sound_probabilities,
    )


@screening_router.post("/photo")
def screen_photo(photo: Annotated[UploadFile, File()]) -> ScreeningResult:
    """Turn a close-up droppings photo into one action. A screening aid, not a diagnosis."""
    probabilities = classify_photo(photo)
    level, message = fuse(probabilities)
    return ScreeningResult(level=level, message=message, probabilities=probabilities)
