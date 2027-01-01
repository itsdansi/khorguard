"""PoultryGuard demo: a droppings photo and an optional bird sound become one action.

Run:  uv run --extra demo streamlit run streamlit_app.py
"""

import streamlit as st
from PIL import Image, UnidentifiedImageError

from ml.droppings.predict import DroppingsClassifier
from ml.fusion import fuse
from ml.sound.predict import SoundClassifier, SoundFormatError, SoundTooShortError

BANNERS = {
    "HIGH ALERT": st.error,
    "ALERT": st.error,
    "WARNING": st.warning,
    "RETAKE": st.info,
    "OK": st.success,
}

photo_model = st.cache_resource(DroppingsClassifier)
sound_model = st.cache_resource(SoundClassifier)


def show_probabilities(title: str, probabilities: dict[str, float]) -> None:
    st.subheader(title)
    for name, value in sorted(probabilities.items(), key=lambda item: -item[1]):
        st.progress(min(value, 1.0), text=f"{name}: {value:.0%}")


st.set_page_config(page_title="PoultryGuard", page_icon="🐔")
st.title("PoultryGuard")
st.write("Check a flock from a close-up photo of one dropping and, if you can, the birds' sound.")

photo = st.file_uploader("Droppings photo", type=["jpg", "jpeg", "png"], key="photo")
source = st.radio("Bird sound", ["None", "Record", "Upload"], horizontal=True, key="source")
sound = None
if source == "Record":
    sound = st.audio_input("Record about 5 seconds near the birds", sample_rate=16_000)
elif source == "Upload":
    sound = st.file_uploader("16-bit WAV, at least 3 seconds", type=["wav"], key="sound")
if sound:
    st.audio(sound)

# Preview only: there is no video model yet, so this never reaches fuse().
video = st.file_uploader("Flock video (optional)", type=["mp4", "mov", "webm"], key="video")
if video:
    st.video(video)
    st.info("Video analysis is not available yet. This video does not affect the result.")

if not photo:
    st.info("Add a droppings photo to start.")
    st.stop()

try:
    photo_probabilities = photo_model().predict(photo)
except FileNotFoundError:
    st.error("Photo model not found. Run: uv run python -m ml.droppings.train mobilenet")
    st.stop()
except UnidentifiedImageError, OSError, Image.DecompressionBombError:
    st.error("This file is not a readable image.")
    st.stop()

sound_probabilities = None
if sound:
    try:
        sound_probabilities = sound_model().predict(sound)
    except FileNotFoundError:
        st.warning("Sound model not found, so only the photo is used.")
    except (SoundFormatError, SoundTooShortError) as exc:
        st.warning(f"{exc} Only the photo is used.")

level, message = fuse(photo_probabilities, sound_probabilities)
BANNERS[level](f"**{level}**: {message}")
st.caption(
    "A screening aid, not a diagnosis. OK does not rule out disease, and the app cannot tell "
    "whether a photo really shows droppings."
)

left, right = st.columns(2)
with left:
    st.image(photo)
    show_probabilities("Photo", photo_probabilities)
with right:
    if sound_probabilities:
        show_probabilities("Sound", sound_probabilities)
    else:
        st.write("No sound result.")
