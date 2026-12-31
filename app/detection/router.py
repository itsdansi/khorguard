import asyncio
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

import cv2
import numpy as np
from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse

from ml.yolo_poultry.main import ChickenDetection

detection_router = APIRouter(
    prefix="/detection",
    tags=["Detection"],
)


@lru_cache
def get_detector() -> ChickenDetection:
    """Load the model on first use, so a missing file does not stop the whole API."""
    return ChickenDetection()


@detection_router.post("/image")
async def detect(
    image: Annotated[UploadFile, File()],
) -> FileResponse:

    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(
            status_code=415,
            detail="Only image files are supported.",
        )

    try:
        detector = await asyncio.to_thread(get_detector)
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e

    suffix = Path(image.filename or "image.jpg").suffix or ".jpg"

    try:
        with NamedTemporaryFile(suffix=suffix, delete=False) as temp:
            temp.write(await image.read())
            input_path = Path(temp.name)

        output_path = await detector.image(input_path)

        return FileResponse(
            path=output_path,
            media_type="image/jpeg",
            filename="chicken_detection.jpg",
            background=None,
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Detection failed: {str(e)}",
        ) from e

    finally:
        if "input_path" in locals():
            input_path.unlink(missing_ok=True)


def process_frame(frame_bytes: bytes) -> bytes:
    """Decode, detect, annotate, and encode a video frame."""

    np_arr = np.frombuffer(frame_bytes, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    if img is None:
        return frame_bytes

    processed_img = get_detector().array_(img)

    success, encoded_img = cv2.imencode(
        ".jpg",
        processed_img,
        [cv2.IMWRITE_JPEG_QUALITY, 85],
    )

    if not success:
        return frame_bytes

    return encoded_img.tobytes()


@detection_router.websocket("/video")
async def video_detect(websocket: WebSocket):
    await websocket.accept()

    try:
        await asyncio.to_thread(get_detector)
    except FileNotFoundError:
        await websocket.close(code=1011, reason="Detection model not found.")
        return

    try:
        while True:
            frame_bytes = await websocket.receive_bytes()

            # Run CPU-bound inference outside the event loop
            processed_bytes = await asyncio.to_thread(
                process_frame,
                frame_bytes,
            )

            await websocket.send_bytes(processed_bytes)

    except WebSocketDisconnect:
        print("Client disconnected from video stream")
