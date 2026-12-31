import io
import wave

import pytest
import torch

from ml.sound.data import CLIP_SAMPLES, N_MELS, augment, log_mel, read_clip
from ml.sound.predict import SoundFormatError, SoundTooShortError, read_recording
from ml.sound.train import recall_per_recorder


def wav(samples: int, rate: int = 16_000) -> io.BytesIO:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(b"\x00\x40" * samples)
    buffer.seek(0)
    return buffer


def test_clips_become_five_seconds() -> None:
    short = read_clip(wav(1000))
    assert short.shape == (CLIP_SAMPLES,)
    assert short[999] == 0.5 and short[1000] == 0
    assert read_clip(wav(CLIP_SAMPLES + 1000)).shape == (CLIP_SAMPLES,)


def test_wrong_sample_rate_is_rejected() -> None:
    with pytest.raises(ValueError, match="16 kHz"):
        read_clip(wav(1000, rate=44_100))


def test_mel_finds_the_pitch_and_ignores_loudness() -> None:
    time = torch.arange(CLIP_SAMPLES) / 16_000
    tones = torch.stack([torch.sin(2 * torch.pi * hz * time) for hz in (300, 3000)])
    mel = log_mel(tones)
    assert mel.shape[:3] == (2, 1, N_MELS)
    low, high = mel.mean(3).squeeze(1).argmax(1).tolist()
    assert low < high
    noise = torch.randn(1, CLIP_SAMPLES) * 0.1
    assert torch.allclose(log_mel(noise), log_mel(noise * 0.25), atol=1e-2)


def test_silence_and_augmentation_stay_finite() -> None:
    mel = log_mel(torch.zeros(2, CLIP_SAMPLES))
    assert mel.isfinite().all()
    changed = augment(mel)
    assert changed.shape == mel.shape and changed.isfinite().all()


def test_recall_per_recorder_skips_small_groups() -> None:
    actual = torch.tensor([1] * 20 + [0] * 5)
    predicted = torch.tensor([1] * 15 + [0] * 10)
    result = recall_per_recorder(predicted, actual, ["a"] * 25)
    assert result == {"a": {"Sick": {"recall": 0.75, "clips": 20}}}


def tone(hz: float, seconds: float, rate: int, channels: int = 1) -> io.BytesIO:
    time = torch.arange(int(seconds * rate)) / rate
    samples = (torch.sin(2 * torch.pi * hz * time) * 16_000).short()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as f:
        f.setnchannels(channels)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(samples.repeat_interleave(channels).numpy().tobytes())
    buffer.seek(0)
    return buffer


def test_phone_recording_is_resampled_to_the_same_sound() -> None:
    expected = read_recording(tone(1000, 5, 16_000))
    actual = read_recording(tone(1000, 5, 44_100, channels=2))
    assert actual.shape == (1, CLIP_SAMPLES)
    assert torch.allclose(actual, expected, atol=1e-2)


@pytest.mark.parametrize(("seconds", "pieces"), [(3, 1), (5, 1), (7, 1), (8, 2), (10, 2), (90, 12)])
def test_recording_is_cut_into_pieces(seconds: int, pieces: int) -> None:
    assert read_recording(tone(1000, seconds, 16_000)).shape == (pieces, CLIP_SAMPLES)


def test_bad_recordings_are_rejected() -> None:
    with pytest.raises(SoundTooShortError):
        read_recording(tone(1000, 2, 16_000))
    for content in (io.BytesIO(b""), io.BytesIO(b"not a sound"), tone(1000, 5, 8000)):
        with pytest.raises(SoundFormatError):
            read_recording(content)
