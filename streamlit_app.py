"""PoultryGuard demo: a droppings photo and optional bird sound, or one video, become one action.

Run:  uv run --extra demo streamlit run streamlit_app.py
"""

import requests
import streamlit as st
from PIL import Image, UnidentifiedImageError

from core.config import get_settings
from ml.droppings.predict import DroppingsClassifier
from ml.fusion import fuse
from ml.sound.predict import SoundClassifier, SoundFormatError, SoundTooShortError
from ml.video import VideoError, split_video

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


API_BASE = f"http://{get_settings().api_host}:{get_settings().api_port}/api/v1/streaming"


def call_api(method: str, path: str) -> tuple[dict | None, str | None]:
    """Return (payload, error message). The API is the only source of live results."""
    try:
        response = requests.request(method, f"{API_BASE}{path}", timeout=30)
    except requests.RequestException:
        return None, f"Cannot reach the API at {API_BASE}. Is uvicorn running?"
    if response.status_code == 404:
        return None, None
    if not response.ok:
        return None, response.json().get("detail", response.text)
    return response.json(), None


@st.fragment(run_every=2)
def live_results() -> None:
    """Poll status and the newest prediction while the stream is open."""
    status, error = call_api("GET", "/status")
    if error:
        st.error(error)
        return

    running = status["running"]
    left, right = st.columns(2)
    left.metric("Stream", "Running" if running else "Stopped")
    right.metric("Frames seen", status["frames_seen"])
    if status["error"]:
        st.error(status["error"])
    if not running:
        st.info("Press start to open the webcam stream.")
        return

    latest, error = call_api("GET", "/latest")
    if error:
        st.error(error)
    elif latest is None:
        st.info("Connected. Waiting for the first prediction.")
    else:
        st.caption(f"Frame {latest['frame_id']} - {latest['received_at']}")
        st.json(latest["data"])


def render_live_tab() -> None:
    st.write(
        "Live peck detection from the webcam, served by the "
        "`chicken-peck-detection` workflow through the API."
    )
    start, stop = st.columns(2)
    if start.button("Start stream", use_container_width=True):
        _, error = call_api("POST", "/start")
        st.error(error) if error else st.rerun()
    if stop.button("Stop stream", use_container_width=True):
        _, error = call_api("POST", "/stop")
        st.error(error) if error else st.rerun()
    live_results()


screening_tab, live_tab = st.tabs(["Screening", "Live video"])

# Rendered first so the screening tab's st.stop() cannot cut it off.
with live_tab:
    render_live_tab()

with screening_tab:
    mode = st.radio("Input", ["Photo and sound", "One video"], horizontal=True, key="mode")
    photo = video = sound = None
    if mode == "One video":
        st.write(
            "Hold the camera still over **one dropping for 5 seconds**, then record "
            "**near the birds for 10 seconds**."
        )
        video = st.file_uploader("Video", type=["mp4", "mov", "webm"], key="video")
    else:
        photo = st.file_uploader("Droppings photo", type=["jpg", "jpeg", "png"], key="photo")
        source = st.radio("Bird sound", ["None", "Record", "Upload"], horizontal=True, key="source")
        if source == "Record":
            sound = st.audio_input("Record about 5 seconds near the birds", sample_rate=16_000)
        elif source == "Upload":
            sound = st.file_uploader("16-bit WAV, at least 3 seconds", type=["wav"], key="sound")
        if sound:
            st.audio(sound)

    if not photo and not video:
        st.info("Add a droppings photo to start." if mode != "One video" else "Add a video to start.")
        st.stop()

    try:
        if video:
            parts = split_video(video)
            sound = parts.sound
            photo_probabilities = photo_model().predict_frames(parts.frames)
            if not sound:
                st.warning("No usable sound after the first 5 seconds, so only the close-up is used.")
        else:
            photo_probabilities = photo_model().predict(photo)
    except FileNotFoundError:
        st.error("Photo model not found. Run: uv run python -m ml.droppings.train mobilenet")
        st.stop()
    except VideoError as exc:
        st.error(str(exc))
        st.stop()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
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
        if video:
            st.image([f.permute(1, 2, 0).numpy() for f in parts.frames], width=100)
            st.caption("Frames used")
        else:
            st.image(photo)
        show_probabilities("Photo", photo_probabilities)
    with right:
        if sound_probabilities:
            show_probabilities("Sound", sound_probabilities)
        else:
            st.write("No sound result.")
