import asyncio
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect

from adapters.roboflow import RoboflowVideo
from core.config import get_settings

activity_router = APIRouter(
    prefix="/activity",
    tags=["Activity"],
)

settings = get_settings()

# In-memory job storage.
jobs: dict[str, dict[str, Any]] = {}
subscribers: dict[str, set[asyncio.Queue]] = {}


def publish_event(job_id: str, event: dict):
    """Publish events to connected WebSocket clients."""

    for queue in list(subscribers.get(job_id, set())):
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            try:
                queue.get_nowait()
                queue.put_nowait(event)
            except asyncio.QueueEmpty:
                pass


async def process_video_job(job_id: str, video_path: Path):

    jobs[job_id]["status"] = "processing"

    try:
        worker = RoboflowVideo(
            api_key=settings.roboflow_api_key,
            workspace="sujan-u4cjd",
            workflow="chicken-peck-counter-prototype-1798738115780",
            image_input="image",
        )

        loop = asyncio.get_running_loop()

        def on_data(data, metadata):
            event = {
                "type": "prediction",
                "frame_id": metadata.frame_id,
                "predictions": data,
            }

            loop.call_soon_threadsafe(
                publish_event,
                job_id,
                event,
            )

        await asyncio.to_thread(
            worker.process,
            str(video_path),
            on_data,
        )

        jobs[job_id]["status"] = "completed"

        publish_event(
            job_id,
            {
                "type": "completed",
                "job_id": job_id,
                "message": "Video processing completed.",
            },
        )

    except Exception as exc:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(exc)

        publish_event(
            job_id,
            {
                "type": "error",
                "job_id": job_id,
                "detail": str(exc),
            },
        )

    finally:
        video_path.unlink(missing_ok=True)


@activity_router.post("/video")
async def upload_video(
    video: UploadFile = File(...),
):
    allowed_extensions = {".mp4", ".avi", ".mov", ".mkv"}

    suffix = Path(video.filename or "").suffix.lower()

    if suffix not in allowed_extensions:
        raise HTTPException(
            status_code=415,
            detail="Unsupported video format.",
        )

    content = await video.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded video is empty.",
        )

    job_id = str(uuid4())
    video_path = None

    try:
        with NamedTemporaryFile(
            suffix=suffix,
            delete=False,
        ) as temp:
            temp.write(content)
            video_path = Path(temp.name)

        jobs[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "error": None,
        }

        subscribers[job_id] = set()

        asyncio.create_task(process_video_job(job_id, video_path))

        return {
            "job_id": job_id,
            "status": "queued",
            "message": "Video submitted for processing.",
            "websocket": f"/api/v1/activity/video/{job_id}/events",
        }

    except Exception:
        if video_path:
            video_path.unlink(missing_ok=True)
        raise


@activity_router.get("/video/{job_id}")
async def get_video_status(job_id: str):

    job = jobs.get(job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Video processing job not found.",
        )

    return job


@activity_router.websocket("/video/{job_id}/events")
async def video_events(
    websocket: WebSocket,
    job_id: str,
):
    if job_id not in jobs:
        await websocket.close(code=1008)
        return

    await websocket.accept()

    queue = asyncio.Queue(maxsize=100)
    subscribers[job_id].add(queue)

    try:
        # Immediately communicate current job status.
        await websocket.send_json(
            {
                "type": "status",
                "status": jobs[job_id]["status"],
            }
        )

        while True:
            event = await queue.get()
            await websocket.send_json(event)

            if event["type"] in {"completed", "error"}:
                break

    except WebSocketDisconnect:
        pass

    finally:
        subscribers[job_id].discard(queue)
