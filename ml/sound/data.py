"""Load the clips listed in splits/sound.csv and turn them into log-mel spectrograms."""

import csv
import wave
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO

import numpy as np
import torch
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parents[2]
CLASSES = ["Healthy", "Sick", "No call"]
SAMPLE_RATE = 16_000
CLIP_SAMPLES = 5 * SAMPLE_RATE
N_FFT = 1024
HOP = 256
N_MELS = 64


def read_clip(path: Path | BinaryIO) -> torch.Tensor:
    """Read a 16 kHz mono 16-bit WAV as exactly 5 seconds of samples in [-1, 1]."""
    with wave.open(str(path) if isinstance(path, Path) else path, "rb") as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (SAMPLE_RATE, 1, 2):
            raise ValueError("Expected a 16 kHz mono 16-bit WAV file")
        samples = np.frombuffer(f.readframes(CLIP_SAMPLES), dtype="<i2")
    audio = torch.from_numpy(samples.astype(np.float32) / 32768)
    return F.pad(audio, (0, CLIP_SAMPLES - len(audio)))


def load_split(split: str) -> tuple[torch.Tensor, torch.Tensor, list[str]]:
    """Return the audio (N, samples), labels and recorder names of one split."""
    with (ROOT / "splits" / "sound.csv").open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] == split]
    if not rows:
        raise ValueError(f"No clips in split {split!r}")
    with ThreadPoolExecutor() as pool:
        clips = list(pool.map(read_clip, [ROOT / "data" / "clean" / r["path"] for r in rows]))
    labels = torch.tensor([CLASSES.index(r["label"]) for r in rows])
    return torch.stack(clips), labels, [r["recorder"] for r in rows]


@lru_cache
def mel_filters() -> torch.Tensor:
    """Triangular mel filters from 50 Hz to 8 kHz, shape (N_MELS, N_FFT // 2 + 1)."""
    low, high = (2595 * np.log10(1 + hz / 700) for hz in (50, SAMPLE_RATE / 2))
    edges = 700 * (10 ** (torch.linspace(low, high, N_MELS + 2) / 2595) - 1)
    bins = torch.linspace(0, SAMPLE_RATE / 2, N_FFT // 2 + 1)
    left, centre, right = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    rising, falling = (bins - left) / (centre - left), (right - bins) / (right - centre)
    return torch.minimum(rising, falling).clamp(min=0)


def log_mel(audio: torch.Tensor) -> torch.Tensor:
    """Audio (N, samples) -> spectrograms (N, 1, N_MELS, frames).

    Each clip is scaled to mean 0 and deviation 1, so overall loudness is removed.
    """
    batches = []
    for clips in audio.split(128):
        spectrum = torch.stft(
            clips, N_FFT, HOP, window=torch.hann_window(N_FFT), return_complex=True
        )
        mel = (mel_filters() @ spectrum.abs().square() + 1e-8).log()
        mean, std = mel.mean((1, 2), keepdim=True), mel.std((1, 2), keepdim=True)
        batches.append(((mel - mean) / std.clamp(min=1e-3)).unsqueeze(1))
    return torch.cat(batches)


def augment(x: torch.Tensor) -> torch.Tensor:
    """Shift in time, tilt the frequency response, and hide one time and one frequency band.

    The tilt imitates different microphones, so the model relies on them less.
    """
    n, _, mels, frames = x.shape
    device = x.device
    shift = torch.randint(frames, (n, 1), device=device)
    index = (torch.arange(frames, device=device) + shift) % frames
    x = x.gather(3, index[:, None, None, :].expand_as(x))

    # A smooth random curve over frequency: five random points, interpolated.
    curve = F.interpolate(
        torch.randn(n, 1, 5, device=device) * 0.3, size=mels, mode="linear", align_corners=True
    )
    x = x + curve.unsqueeze(3)

    for size, widest, shape in ((mels, 10, (n, 1, mels, 1)), (frames, 50, (n, 1, 1, frames))):
        width = torch.randint(widest + 1, (n, 1), device=device)
        start = (torch.rand(n, 1, device=device) * (size - width)).long()
        position = torch.arange(size, device=device)
        hidden = (position >= start) & (position < start + width)
        x = x.masked_fill(hidden.view(shape), 0.0)
    return x
