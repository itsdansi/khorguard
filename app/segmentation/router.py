import asyncio
import json
import shutil
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated, Any

import cv2
import numpy as np
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.segmentation.schemas import SegmentationSessionOut
from core.config import get_settings
from core.db.models import SegmentationSession, SourceType
from core.db.session import SessionLocal, get_db
from ml.yolo_poultry.main import ChickenSegmentation

segmentation_router = APIRouter(
    prefix="/segmentation",
    tags=["Segmentation"],
)

settings = get_settings()
segmenter = ChickenSegmentation()


@segmentation_router.post("/video")
async def segment_video(
    video: Annotated[UploadFile, File()],
) -> FileResponse:
    """Segment a whole uploaded video. Returns a zip: annotated.mp4 + JSON."""

    if not video.filename:
        raise HTTPException(400, "Missing video filename.")

    try:
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            input_path = temp_path / f"input{Path(video.filename).suffix}"

            with input_path.open("wb") as buffer:
                shutil.copyfileobj(video.file, buffer)

            result = await asyncio.to_thread(segmenter.video, input_path)

            output_path = Path(result["video_path"])

            zip_path = Path("assets/segmentation") / f"{output_path.stem}.zip"
            zip_path.parent.mkdir(parents=True, exist_ok=True)

            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.write(output_path, arcname="annotated.mp4")
                archive.writestr("segmentation.json", json.dumps(result, indent=4))

            meta = result["metadata"]

            async with SessionLocal() as db:
                db.add(
                    SegmentationSession(
                        source=SourceType.UPLOAD,
                        started_at=datetime.now(UTC),
                        ended_at=datetime.now(UTC),
                        total_frames=meta["total_frames"],
                        total_detections=meta["total_detections"],
                        avg_objects_per_frame=meta.get("avg_objects_per_frame", 0.0),
                        peak_objects=meta.get("peak_objects", 0),
                        avg_fps=meta.get("fps", 0.0),
                        artifact_path=str(zip_path),
                        summary=meta,
                    )
                )
                await db.commit()

            return FileResponse(
                path=zip_path,
                media_type="application/zip",
                filename=f"{output_path.stem}.zip",
            )

    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(400, str(exc)) from exc

    except Exception as exc:
        raise HTTPException(500, f"Segmentation failed: {exc}") from exc

    finally:
        await video.close()


@segmentation_router.get("/sessions", response_model=list[SegmentationSessionOut])
async def list_sessions(
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[SegmentationSessionOut]:
    statement = (
        select(SegmentationSession).order_by(SegmentationSession.created_at.desc()).limit(limit)
    )
    rows = (await db.execute(statement)).scalars().all()
    return [SegmentationSessionOut.model_validate(row) for row in rows]


def _segment_frame_bytes(frame_bytes: bytes, frame_number: int) -> tuple[bytes, dict[str, Any]]:
    """Decode, segment, annotate and re-encode one frame."""
    started = time.perf_counter()

    array = np.frombuffer(frame_bytes, np.uint8)
    image = cv2.imdecode(array, cv2.IMREAD_COLOR)

    if image is None:
        return frame_bytes, {"frame": frame_number, "detections": [], "error": "decode_failed"}

    annotated, detections = segmenter.segment_frame(image, frame_number=frame_number)

    success, encoded = cv2.imencode(
        ".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, settings.stream_jpeg_quality]
    )

    payload = {
        "frame": frame_number,
        "detections": [
            {
                "class_id": d["class_id"],
                "class_name": d["class_name"],
                "confidence": round(d["confidence"], 4),
                "box": d["bounding_box"],
                "polygon": d["segmentation_polygon"],
            }
            for d in detections
        ],
        "inference_ms": round((time.perf_counter() - started) * 1000, 2),
    }

    return (encoded.tobytes() if success else frame_bytes), payload


@segmentation_router.websocket("/stream")
async def stream_segmentation(websocket: WebSocket):
    """Real-time segmentation over a WebSocket.

    Protocol
    --------
    Client -> server
        binary  one JPEG-encoded frame
        text    {"type": "start", "flock_id": "..."} or {"type": "stop"}

    Server -> client, for every frame, in this order
        text    {"type": "frame", "frame": n, "detection_count": k,
                 "detections": [...], "inference_ms": x, "fps": y}
        binary  the annotated JPEG

    On "stop" (or disconnect) the server writes a SegmentationSession row and,
    if the socket is still open, sends a final {"type": "summary", ...}.
    """
    await websocket.accept()

    flock_id: str | None = None
    frame_number = 0
    total_detections = 0
    peak_objects = 0
    started_at = datetime.now(UTC)
    clock_start = time.perf_counter()

    async def persist() -> str | None:
        if frame_number == 0:
            return None

        elapsed = max(time.perf_counter() - clock_start, 1e-6)

        async with SessionLocal() as db:
            session = SegmentationSession(
                flock_id=flock_id,
                source=SourceType.STREAM,
                started_at=started_at,
                ended_at=datetime.now(UTC),
                total_frames=frame_number,
                total_detections=total_detections,
                avg_objects_per_frame=round(total_detections / frame_number, 3),
                peak_objects=peak_objects,
                avg_fps=round(frame_number / elapsed, 2),
                summary={"elapsed_seconds": round(elapsed, 2)},
            )
            db.add(session)
            await db.commit()
            await db.refresh(session)
            return session.id

    try:
        while True:
            message = await websocket.receive()

            if message.get("type") == "websocket.disconnect":
                break

            text = message.get("text")

            if text is not None:
                try:
                    command = json.loads(text)
                except json.JSONDecodeError:
                    continue

                action = command.get("type")

                if action == "start":
                    flock_id = command.get("flock_id") or flock_id
                    await websocket.send_text(json.dumps({"type": "ready"}))
                elif action == "stop":
                    break

                continue

            frame_bytes = message.get("bytes")

            if not frame_bytes:
                continue

            frame_number += 1

            annotated_bytes, payload = await asyncio.to_thread(
                _segment_frame_bytes, frame_bytes, frame_number
            )

            count = len(payload["detections"])
            total_detections += count
            peak_objects = max(peak_objects, count)

            elapsed = max(time.perf_counter() - clock_start, 1e-6)

            await websocket.send_text(
                json.dumps(
                    {
                        "type": "frame",
                        "frame": frame_number,
                        "detection_count": count,
                        "detections": payload["detections"],
                        "inference_ms": payload["inference_ms"],
                        "fps": round(frame_number / elapsed, 2),
                    }
                )
            )
            await websocket.send_bytes(annotated_bytes)

    except WebSocketDisconnect:
        await persist()
        return

    session_id = await persist()
    elapsed = max(time.perf_counter() - clock_start, 1e-6)

    try:
        await websocket.send_text(
            json.dumps(
                {
                    "type": "summary",
                    "session_id": session_id,
                    "total_frames": frame_number,
                    "total_detections": total_detections,
                    "avg_objects_per_frame": round(
                        total_detections / frame_number if frame_number else 0.0, 3
                    ),
                    "peak_objects": peak_objects,
                    "avg_fps": round(frame_number / elapsed, 2),
                }
            )
        )
        await websocket.close()
    except RuntimeError:
        pass
