import asyncio
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

import cv2
import numpy as np
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.detection.schemas import DetectionRecordOut, DetectionResponse
from core.config import get_settings
from core.db.models import DetectionRecord, SourceType
from core.db.session import get_db
from ml.yolo_poultry.main import ChickenDetection

detection_router = APIRouter(
    prefix="/detection",
    tags=["Detection"],
)

settings = get_settings()
detector = ChickenDetection()


def _decode_upload(data: bytes) -> np.ndarray:
    """Turn raw upload bytes into a BGR frame."""
    array = np.frombuffer(data, np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)

    if image is None:
        raise HTTPException(status_code=415, detail="Could not decode the image.")

    return image


@detection_router.post("/analyze", response_model=DetectionResponse)
async def analyze(
    image: Annotated[UploadFile, File()],
    db: Annotated[AsyncSession, Depends(get_db)],
    flock_id: Annotated[str | None, Form()] = None,
    source: Annotated[str, Form()] = "camera",
    save: Annotated[bool, Form()] = True,
) -> DetectionResponse:
    """Detect chickens in one picture and answer yes/no as JSON.

    This is the endpoint the mobile capture screen calls. `POST /detection/image`
    still returns the annotated JPEG for anyone who wants the drawn version.
    """
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Only image files are supported.")

    frame = _decode_upload(await image.read())

    try:
        result = await asyncio.to_thread(detector.analyze, frame)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Detection failed: {exc}") from exc

    record_id: str | None = None

    if save:
        try:
            source_type = SourceType(source)
        except ValueError:
            source_type = SourceType.CAMERA

        record = DetectionRecord(
            flock_id=flock_id,
            is_chicken=result["is_chicken"],
            chicken_count=result["chicken_count"],
            top_confidence=result["top_confidence"],
            source=source_type,
            image_width=result["count"]["image_width"],
            image_height=result["count"]["image_height"],
            boxes=result["detections"],
            inference_ms=result["inference_ms"],
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        record_id = record.id

    return DetectionResponse(id=record_id, **result)


@detection_router.get("/records", response_model=list[DetectionRecordOut])
async def list_records(
    db: Annotated[AsyncSession, Depends(get_db)],
    flock_id: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[DetectionRecordOut]:
    """Detection history, newest first. Backs the app's History tab."""
    statement = select(DetectionRecord).order_by(DetectionRecord.created_at.desc()).limit(limit)

    if flock_id:
        statement = statement.where(DetectionRecord.flock_id == flock_id)

    rows = (await db.execute(statement)).scalars().all()
    return [DetectionRecordOut.model_validate(row) for row in rows]


@detection_router.post("/image")
async def detect(
    image: Annotated[UploadFile, File()],
) -> FileResponse:
    """Return the annotated JPEG for one uploaded picture."""

    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(
            status_code=415,
            detail="Only image files are supported.",
        )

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

    processed_img = detector.array_(img)

    success, encoded_img = cv2.imencode(
        ".jpg",
        processed_img,
        [cv2.IMWRITE_JPEG_QUALITY, settings.stream_jpeg_quality],
    )

    if not success:
        return frame_bytes

    return encoded_img.tobytes()


@detection_router.websocket("/video")
async def video_detect(websocket: WebSocket):
    await websocket.accept()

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
