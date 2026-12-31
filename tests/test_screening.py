import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.screening import router
from core.main import app
from ml.droppings.predict import MODEL_PATH

URL = "/api/v1/screening/photo"
client = TestClient(app)


class FakeClassifier:
    def __init__(self, probabilities: dict[str, float]) -> None:
        self.probabilities = probabilities

    def predict(self, image) -> dict[str, float]:
        return self.probabilities


def upload(content: bytes):
    return client.post(URL, files={"photo": ("photo.png", content, "image/png")})


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (300, 200), "gray").save(buffer, "PNG")
    return buffer.getvalue()


def test_probabilities_become_an_action(monkeypatch) -> None:
    probs = {"Coccidiosis": 0.03, "Salmonella": 0.03, "Newcastle": 0.91, "Healthy": 0.03}
    monkeypatch.setattr(router, "get_classifier", lambda: FakeClassifier(probs))
    body = upload(png()).json()
    assert body["level"] == "ALERT"
    assert "Newcastle" in body["message"]
    assert body["probabilities"] == probs


def test_missing_model_is_503(monkeypatch) -> None:
    def missing():
        raise FileNotFoundError

    monkeypatch.setattr(router, "get_classifier", missing)
    assert upload(png()).status_code == 503


@pytest.mark.skipif(not MODEL_PATH.is_file(), reason="needs the trained model")
def test_real_model() -> None:
    response = upload(png())
    assert response.status_code == 200
    assert sum(response.json()["probabilities"].values()) == pytest.approx(1, abs=1e-4)
    assert upload(b"not an image").status_code == 415
