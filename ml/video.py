"""Split one screening video into droppings photos and bird sound.

The user holds the camera over one dropping for 5 seconds, then records near the birds for about
10 seconds. Both parts go to the existing photo and sound models; there is no separate video model.
"""

import io
import wave
from dataclasses import dataclass
from typing import BinaryIO

import av
import numpy as np
import torch
from PIL import Image

from ml.droppings.data import to_tensor
from ml.sound.data import SAMPLE_RATE
from ml.sound.predict import MAX_SECONDS, MIN_SECONDS

PHOTO_SECONDS = 5  # the close-up part; sound is taken from the rest
MIN_FRAMES = 3
# Quality limits, measured on 224 x 224 grey frames. In a check of 24 validation photos the
# sharpest blurred copy scored 22 and the least sharp original 154; the darkest photo averaged 109.
MIN_SHARPNESS = 30
MIN_BRIGHTNESS = 40


class VideoError(ValueError):
    """The video cannot be used. The message is safe to show to the user."""


@dataclass
class VideoParts:
    frames: torch.Tensor  # uint8 (N, 3, 224, 224), the sharpest usable frame of each second
    sound: io.BytesIO | None  # 16 kHz mono WAV, or None when it is missing or too short


def quality(frame: torch.Tensor) -> tuple[float, float]:
    """Return (sharpness, brightness). Sharpness is the variance of the Laplacian."""
    grey = np.array(Image.fromarray(frame.permute(1, 2, 0).numpy()).convert("L"), dtype=float)
    edges = np.pad(grey, 1, mode="reflect")
    neighbours = edges[:-2, 1:-1] + edges[2:, 1:-1] + edges[1:-1, :-2] + edges[1:-1, 2:]
    return (neighbours - 4 * grey).var(), grey.mean()


def read_frames(file: BinaryIO) -> torch.Tensor:
    """Return the sharpest frame of each of the first 5 seconds, without blurry or dark ones."""
    best: dict[int, tuple[float, torch.Tensor]] = {}
    file.seek(0)
    with av.open(file, "r") as container:
        if not container.streams.video:
            raise VideoError("The file has no video.")
        container.streams.video[0].codec_context.thread_type = "AUTO"
        start = None
        for frame in container.decode(video=0):
            if frame.time is None:
                continue
            start = frame.time if start is None else start
            second = int(frame.time - start)
            if second >= PHOTO_SECONDS:
                break
            tensor = to_tensor(Image.fromarray(frame.to_ndarray(format="rgb24")))
            sharpness, brightness = quality(tensor)
            usable = sharpness >= MIN_SHARPNESS and brightness >= MIN_BRIGHTNESS
            if usable and (second not in best or sharpness > best[second][0]):
                best[second] = sharpness, tensor
    if len(best) < MIN_FRAMES:
        raise VideoError(
            "The close-up is too short, dark or blurry. Hold the camera still over one dropping, "
            f"in good light, for the first {PHOTO_SECONDS} seconds."
        )
    return torch.stack([tensor for _, tensor in best.values()])


def read_sound(file: BinaryIO) -> io.BytesIO | None:
    """Return the sound after the close-up as a WAV file, or None if there is too little."""
    file.seek(0)
    with av.open(file, "r") as container:
        if not container.streams.audio:
            return None
        resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
        chunks = []
        for frame in container.decode(audio=0):
            chunks += [f.to_ndarray()[0] for f in resampler.resample(frame)]
            if sum(map(len, chunks)) >= (PHOTO_SECONDS + MAX_SECONDS) * SAMPLE_RATE:
                break
        chunks += [f.to_ndarray()[0] for f in resampler.resample(None)]
    samples = np.concatenate(chunks)[PHOTO_SECONDS * SAMPLE_RATE :] if chunks else np.empty(0)
    if len(samples) < MIN_SECONDS * SAMPLE_RATE:
        return None
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SAMPLE_RATE)
        f.writeframes(samples.astype("<i2").tobytes())
    buffer.seek(0)
    return buffer


def split_video(file: BinaryIO) -> VideoParts:
    try:
        return VideoParts(frames=read_frames(file), sound=read_sound(file))
    except av.FFmpegError as exc:
        raise VideoError("The file is not a readable video.") from exc
