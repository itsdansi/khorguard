import io
import wave

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.screening import router
from core.main import app
from ml.droppings.predict import MODEL_PATH as PHOTO_MODEL
from ml.sound.predict import MODEL_PATH as SOUND_MODEL

URL = "/api/v1/screening"
client = TestClient(app)
NEWCASTLE = {"Coccidiosis": 0.03, "Salmonella": 0.03, "Newcastle": 0.91, "Healthy": 0.03}
SICK = {"Healthy": 0.05, "Sick": 0.90, "No call": 0.05}


class Fake:
    def __init__(self, probabilities: dict[str, float]) -> None:
        self.probabilities = probabilities

    def predict(self, file) -> dict[str, float]:
        return self.probabilities


def upload(sound: bytes | None = None):
    photo = io.BytesIO()
    Image.new("RGB", (300, 200), "gray").save(photo, "PNG")
    files = {"photo": ("photo.png", photo.getvalue(), "image/png")}
    if sound is not None:
        files["sound"] = ("sound.wav", sound, "audio/wav")
    return client.post(URL, files=files)


def silence(seconds: int) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16_000)
        f.writeframes(bytes(2 * 16_000 * seconds))
    return buffer.getvalue()


def test_photo_and_sound_are_combined(monkeypatch) -> None:
    monkeypatch.setattr(router, "get_classifier", lambda: Fake(NEWCASTLE))
    monkeypatch.setattr(router, "get_sound_classifier", lambda: Fake(SICK))
    body = upload(b"sound").json()
    assert body["level"] == "HIGH ALERT"
    assert body["sound_probabilities"] == SICK


def test_sound_is_optional(monkeypatch) -> None:
    monkeypatch.setattr(router, "get_classifier", lambda: Fake(NEWCASTLE))
    body = upload().json()
    assert body["level"] == "ALERT"
    assert body["sound_probabilities"] is None


def test_missing_sound_model_is_503(monkeypatch) -> None:
    def missing():
        raise FileNotFoundError

    monkeypatch.setattr(router, "get_classifier", lambda: Fake(NEWCASTLE))
    monkeypatch.setattr(router, "get_sound_classifier", missing)
    assert upload(b"sound").status_code == 503


@pytest.mark.skipif(
    not (PHOTO_MODEL.is_file() and SOUND_MODEL.is_file()), reason="needs both trained models"
)
def test_real_models() -> None:
    response = upload(silence(5))
    assert response.status_code == 200
    assert sum(response.json()["sound_probabilities"].values()) == pytest.approx(1, abs=1e-4)
    assert upload(b"not a sound").status_code == 415
    assert upload(silence(1)).status_code == 422
