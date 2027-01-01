import io

import av
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.screening import router
from core.main import app
from ml.sound.data import SAMPLE_RATE
from ml.video import PHOTO_SECONDS, VideoError, split_video

FPS = 10


def textured(second: int) -> np.ndarray:
    """A sharp picture whose red level tells which second it came from."""
    picture = np.random.default_rng(0).integers(60, 200, (12, 16, 3), dtype=np.uint8)
    picture[..., 0] = 20 * min(second, 6) + 60
    return picture.repeat(20, 0).repeat(20, 1)


def make_video(seconds: int, picture=textured, tone_from: int | None = 0) -> io.BytesIO:
    """An MP4 with one picture per second, and a 440 Hz tone that starts at `tone_from`."""
    buffer = io.BytesIO()
    with av.open(buffer, "w", format="mp4") as out:
        video = out.add_stream("mpeg4", rate=FPS)
        codec = video.codec_context
        codec.width, codec.height, codec.pix_fmt = 320, 240, "yuv420p"
        codec.bit_rate = 4_000_000
        audio = out.add_stream("aac", rate=44_100, layout="mono") if tone_from is not None else None
        for i in range(seconds * FPS):
            frame = av.VideoFrame.from_ndarray(picture(i // FPS), format="rgb24")
            out.mux(video.encode(frame))
        out.mux(video.encode(None))
        if audio:
            time = np.arange(seconds * 44_100) / 44_100
            tone = np.where(time >= tone_from, 0.5 * np.sin(2 * np.pi * 440 * time), 0)
            frame = av.AudioFrame.from_ndarray(
                tone.astype(np.float32)[None], format="fltp", layout="mono"
            )
            frame.sample_rate = 44_100
            out.mux(audio.encode(frame))
            out.mux(audio.encode(None))
    buffer.seek(0)
    return buffer


def test_takes_one_frame_per_second_of_the_close_up() -> None:
    frames = split_video(make_video(12)).frames
    assert frames.shape == (PHOTO_SECONDS, 3, 224, 224)
    red = frames[:, 0].float().mean((1, 2))
    assert red.diff().min() > 10  # seconds 0 to 4, in order


def test_sound_comes_from_after_the_close_up() -> None:
    sound = split_video(make_video(12, tone_from=PHOTO_SECONDS)).sound
    samples = np.frombuffer(sound.getvalue()[44:], dtype="<i2") / 32768
    assert len(samples) / SAMPLE_RATE == pytest.approx(7, abs=0.2)
    assert np.sqrt((samples[:SAMPLE_RATE] ** 2).mean()) > 0.2


@pytest.mark.parametrize("video", [make_video(6), make_video(12, tone_from=None)])
def test_too_little_sound_is_none(video) -> None:
    assert split_video(video).sound is None


@pytest.mark.parametrize("level", [0, 128])
def test_dark_or_blurry_close_up_is_rejected(level) -> None:
    with pytest.raises(VideoError, match="dark or blurry"):
        split_video(make_video(6, lambda _: np.full((240, 320, 3), level, np.uint8)))


def test_unreadable_file_is_rejected() -> None:
    with pytest.raises(VideoError, match="not a readable video"):
        split_video(io.BytesIO(b"not a video" * 100))


class Fake:
    def __init__(self, probabilities: dict[str, float]) -> None:
        self.probabilities = probabilities

    def predict(self, file) -> dict[str, float]:
        return self.probabilities

    predict_frames = predict


def test_endpoint_combines_both_parts(monkeypatch) -> None:
    newcastle = {"Coccidiosis": 0.03, "Salmonella": 0.03, "Newcastle": 0.91, "Healthy": 0.03}
    sick = {"Healthy": 0.05, "Sick": 0.90, "No call": 0.05}
    monkeypatch.setattr(router, "get_classifier", lambda: Fake(newcastle))
    monkeypatch.setattr(router, "get_sound_classifier", lambda: Fake(sick))
    client = TestClient(app)

    def post(content: bytes):
        return client.post("/api/v1/screening/video", files={"video": ("v.mp4", content)})

    assert post(make_video(12).getvalue()).json()["level"] == "HIGH ALERT"
    assert post(make_video(6).getvalue()).json()["level"] == "ALERT"
    assert post(b"not a video").status_code == 422
