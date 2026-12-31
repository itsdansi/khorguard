import asyncio
import json
from datetime import UTC, datetime
from typing import Annotated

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
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.health.schemas import (
    HealthAnalysisResponse,
    HealthModelStatus,
    HealthRecordOut,
)
from app.health.service import assess_bytes, health_model, to_record
from core.config import get_settings
from core.db.models import HealthRecord
from core.db.session import SessionLocal, get_db

health_analysis_router = APIRouter(
    prefix="/health-analysis",
    tags=["Health Analysis"],
)

settings = get_settings()


@health_analysis_router.get("/status", response_model=HealthModelStatus)
async def model_status() -> HealthModelStatus:
    """Whether the real health model is loaded or the placeholder is running."""
    return HealthModelStatus(
        is_placeholder=health_model.is_placeholder,
        model_version=health_model.model_version,
        model_path=str(health_model.model_path),
        expected_classes=list(settings.health_class_names),
    )


@health_analysis_router.post("/image", response_model=HealthAnalysisResponse)
async def analyze_health(
    image: Annotated[UploadFile, File()],
    db: Annotated[AsyncSession, Depends(get_db)],
    flock_id: Annotated[str | None, Form()] = None,
    bird_count: Annotated[int, Form()] = 0,
    source: Annotated[str, Form()] = "camera",
    save: Annotated[bool, Form()] = True,
) -> HealthAnalysisResponse:
    """Assess flock health from one picture."""
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=415, detail="Only image files are supported.")

    data = await image.read()

    try:
        result = await asyncio.to_thread(assess_bytes, data, bird_count)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Health analysis failed: {exc}") from exc

    record_id: str | None = None

    if save:
        record = to_record(result, flock_id=flock_id, source=source)
        db.add(record)
        await db.commit()
        await db.refresh(record)
        record_id = record.id

    return HealthAnalysisResponse(id=record_id, **result)


@health_analysis_router.get("/records", response_model=list[HealthRecordOut])
async def list_health_records(
    db: Annotated[AsyncSession, Depends(get_db)],
    flock_id: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[HealthRecordOut]:
    statement = select(HealthRecord).order_by(HealthRecord.created_at.desc()).limit(limit)

    if flock_id:
        statement = statement.where(HealthRecord.flock_id == flock_id)

    rows = (await db.execute(statement)).scalars().all()
    return [HealthRecordOut.model_validate(row) for row in rows]


@health_analysis_router.websocket("/stream")
async def stream_health(websocket: WebSocket):
    """Continuous health assessment over a WebSocket.

    Protocol
    --------
    Client -> server
        binary  one JPEG-encoded frame
        text    {"type": "start", "flock_id": "...", "save_every": 30}
                {"type": "stop"}

    Server -> client
        text    {"type": "health", ...the assessment...}
        text    {"type": "summary", "frames": n, "saved": k}

    Only every `save_every`-th frame is written to the database, so a long
    stream does not fill the table with near-identical rows.
    """
    await websocket.accept()

    flock_id: str | None = None
    save_every = 30
    frames = 0
    saved = 0

    try:
        while True:
            message = await websocket.receive()

            if message.get("type") == "websocket.disconnect":
                return

            text = message.get("text")

            if text is not None:
                try:
                    command = json.loads(text)
                except json.JSONDecodeError:
                    continue

                action = command.get("type")

                if action == "start":
                    flock_id = command.get("flock_id") or flock_id
                    save_every = max(1, int(command.get("save_every", save_every)))
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "ready",
                                "is_placeholder": health_model.is_placeholder,
                                "model_version": health_model.model_version,
                            }
                        )
                    )
                elif action == "stop":
                    break

                continue

            frame_bytes = message.get("bytes")

            if not frame_bytes:
                continue

            frames += 1

            try:
                result = await asyncio.to_thread(assess_bytes, frame_bytes, 0)
            except ValueError:
                continue

            record_id = None

            if frames % save_every == 0:
                async with SessionLocal() as db:
                    record = to_record(
                        result, flock_id=flock_id, source="stream", note="live stream sample"
                    )
                    db.add(record)
                    await db.commit()
                    await db.refresh(record)
                    record_id = record.id
                    saved += 1

            await websocket.send_text(
                json.dumps({"type": "health", "id": record_id, "frame": frames, **result})
            )

    except WebSocketDisconnect:
        return

    try:
        await websocket.send_text(
            json.dumps(
                {
                    "type": "summary",
                    "frames": frames,
                    "saved": saved,
                    "ended_at": datetime.now(UTC).isoformat(),
                }
            )
        )
        await websocket.close()
    except RuntimeError:
        pass
