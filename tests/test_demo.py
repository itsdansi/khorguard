import io
import wave
from pathlib import Path

import pytest
from PIL import Image

from ml.droppings.predict import MODEL_PATH as PHOTO_MODEL
from ml.sound.predict import MODEL_PATH as SOUND_MODEL
from tests.test_video import make_video

pytest.importorskip("streamlit", reason="needs the demo extra")
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")
needs_models = pytest.mark.skipif(
    not (PHOTO_MODEL.is_file() and SOUND_MODEL.is_file()), reason="needs both trained models"
)


def png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (300, 200), "gray").save(buffer, "PNG")
    return buffer.getvalue()


def silence(seconds: int) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16_000)
        f.writeframes(bytes(2 * 16_000 * seconds))
    return buffer.getvalue()


def start() -> AppTest:
    return AppTest.from_file(APP, default_timeout=60).run()


def headings(app: AppTest) -> list[str]:
    return [item.value for item in app.subheader]


def test_asks_for_a_photo_first() -> None:
    app = start()
    assert not app.exception
    assert "Add a droppings photo" in app.info[0].value


@needs_models
def test_photo_then_sound() -> None:
    app = start()
    app.file_uploader(key="photo").upload("photo.png", png(), "image/png").run()
    assert not app.exception
    assert headings(app) == ["Photo"]

    app.radio(key="source").set_value("Upload").run()
    app.file_uploader(key="sound").upload("sound.wav", silence(5), "audio/wav").run()
    assert not app.exception
    assert headings(app) == ["Photo", "Sound"]


@needs_models
def test_unusable_files_are_explained() -> None:
    app = start()
    app.file_uploader(key="photo").upload("photo.png", b"not an image", "image/png").run()
    assert not app.exception
    assert "not a readable image" in app.error[0].value

    app = start()
    app.file_uploader(key="photo").upload("photo.png", png(), "image/png").run()
    app.radio(key="source").set_value("Upload").run()
    app.file_uploader(key="sound").upload("sound.wav", silence(1), "audio/wav").run()
    assert not app.exception
    assert "at least 3 seconds" in app.warning[0].value
    assert headings(app) == ["Photo"]


@needs_models
def test_one_video() -> None:
    app = start()
    app.radio(key="mode").set_value("One video").run()
    app.file_uploader(key="video").upload("v.mp4", make_video(12).getvalue(), "video/mp4").run()
    assert not app.exception
    assert headings(app) == ["Photo", "Sound"]

    app.file_uploader(key="video").upload("v.mp4", b"not a video", "video/mp4").run()
    assert not app.exception
    assert "not a readable video" in app.error[0].value
