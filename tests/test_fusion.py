"""The fusion test cases from section 6 of the project report."""

import pytest

from ml.fusion import fuse


def img(cocci: float, salmo: float, ncd: float, healthy: float) -> dict[str, float]:
    return {"Coccidiosis": cocci, "Salmonella": salmo, "Newcastle": ncd, "Healthy": healthy}


def snd(healthy: float, sick: float, no_call: float) -> dict[str, float]:
    return {"Healthy": healthy, "Sick": sick, "No call": no_call}


SICK, WELL, SILENT = snd(0.05, 0.90, 0.05), snd(0.90, 0.05, 0.05), snd(0.03, 0.02, 0.95)
NAMED, UNSURE_TYPE = img(0.03, 0.03, 0.91, 0.03), img(0.00, 0.45, 0.50, 0.05)
HEALTHY, UNCLEAR = img(0.03, 0.03, 0.04, 0.90), img(0.10, 0.10, 0.30, 0.50)


@pytest.mark.parametrize(
    ("photo", "sound", "expected"),
    [
        (NAMED, SICK, "HIGH ALERT"),
        (img(0.90, 0.04, 0.03, 0.03), WELL, "ALERT"),
        (UNSURE_TYPE, SICK, "HIGH ALERT"),
        (UNSURE_TYPE, WELL, "ALERT"),
        (HEALTHY, SICK, "WARNING"),
        (HEALTHY, WELL, "OK"),
        (HEALTHY, SILENT, "OK"),
        (NAMED, None, "ALERT"),
        (UNCLEAR, SICK, "RETAKE"),
        (HEALTHY, None, "OK"),
        (UNCLEAR, None, "RETAKE"),
    ],
)
def test_level(photo: dict, sound: dict | None, expected: str) -> None:
    assert fuse(photo, sound)[0] == expected


def test_asks_to_re_record_only_when_sound_was_given() -> None:
    assert "re-record" in fuse(HEALTHY, SILENT)[1]
    assert "re-record" not in fuse(HEALTHY, None)[1]
