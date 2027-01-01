"""Classify one bird sound recording with the trained model."""

import wave
from pathlib import Path
from typing import BinaryIO

import numpy as np
import torch
from torch.nn import functional as F

from ml.droppings.models import SmallCNN
from ml.sound.data import CLIP_SAMPLES, ROOT, SAMPLE_RATE, log_mel

MODEL_PATH = ROOT / "models" / "sound_cnn.pt"
MIN_SECONDS = 3
MAX_SECONDS = 60  # the rest of a longer recording is ignored


class SoundFormatError(ValueError):
    """The recording cannot be read. The message is safe to show to the user."""


class SoundTooShortError(ValueError):
    """The recording is too short. The message is safe to show to the user."""


def read_recording(file: Path | BinaryIO) -> torch.Tensor:
    """Read a 16-bit PCM WAV as 16 kHz mono 5-second pieces, shape (pieces, samples)."""
    try:
        with wave.open(str(file) if isinstance(file, Path) else file, "rb") as f:
            rate, channels, width = f.getframerate(), f.getnchannels(), f.getsampwidth()
            if width != 2 or not SAMPLE_RATE <= rate <= 192_000:
                raise SoundFormatError("Use a 16-bit WAV file recorded at 16 kHz or higher.")
            data = f.readframes(MAX_SECONDS * rate)
    except (wave.Error, EOFError) as exc:
        raise SoundFormatError("The sound is not a readable 16-bit WAV file.") from exc

    data = data[: len(data) // (2 * channels) * (2 * channels)]  # drop a cut-off last frame
    samples = np.frombuffer(data, dtype="<i2").reshape(-1, channels).astype(np.float32) / 32768
    audio = torch.from_numpy(samples.mean(1))
    if len(audio) < MIN_SECONDS * rate:
        raise SoundTooShortError(f"Record at least {MIN_SECONDS} seconds of sound (5 is best).")
    if rate != SAMPLE_RATE:  # resample by dropping the frequencies above 8 kHz
        length = round(len(audio) * SAMPLE_RATE / rate)
        spectrum = torch.fft.rfft(audio)[: length // 2 + 1]
        audio = torch.fft.irfft(spectrum, n=length) * (length / len(audio))

    if len(audio) < CLIP_SAMPLES:  # repeat the start to fill 5 seconds
        return F.pad(audio[None], (0, CLIP_SAMPLES - len(audio)), mode="circular")
    pieces = list(audio.unfold(0, CLIP_SAMPLES, CLIP_SAMPLES))
    if len(audio) % CLIP_SAMPLES > CLIP_SAMPLES // 2:  # also cover a long remainder
        pieces.append(audio[-CLIP_SAMPLES:])
    return torch.stack(pieces)


class SoundClassifier:
    def __init__(self, model_path: Path = MODEL_PATH) -> None:
        checkpoint = torch.load(model_path, map_location="cpu", weights_only=True)
        self.classes = checkpoint["classes"]
        self.model = SmallCNN(len(self.classes), channels=1)
        self.model.load_state_dict(checkpoint["state"])
        self.model.eval()

    @torch.inference_mode()
    def predict_batch(self, audio: torch.Tensor) -> torch.Tensor:
        """Audio (N, samples) -> class probabilities (N, classes)."""
        return torch.cat([self.model(log_mel(a)).softmax(1) for a in audio.split(64)])

    def predict(self, file: Path | BinaryIO) -> dict[str, float]:
        """Average the probabilities of the recording's 5-second pieces."""
        probabilities = self.predict_batch(read_recording(file)).mean(0)
        return dict(zip(self.classes, probabilities.tolist(), strict=True))
