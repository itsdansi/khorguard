import asyncio
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from adapters.roboflow_stream import RoboflowPeckStream, RoboflowStreamError
from core.config import get_settings

streaming_router = APIRouter(prefix="/streaming", tags=["Streaming"])


class StreamStatus(BaseModel):
    running: bool
    workspace: str
    workflow: str
    started_at: str | None
    frames_seen: int
    error: str | None


class StreamPrediction(BaseModel):
    frame_id: int
    received_at: str
    data: dict[str, Any]


@lru_cache
def get_stream() -> RoboflowPeckStream:
    """One stream per process, built from settings on first use."""
    settings = get_settings()
    return RoboflowPeckStream(
        api_key=settings.roboflow_api_key,
        workspace=settings.roboflow_workspace,
        workflow=settings.roboflow_workflow,
    )


def _stream() -> RoboflowPeckStream:
    try:
        return get_stream()
    except RoboflowStreamError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@streaming_router.post("/start", response_model=StreamStatus)
async def start_stream() -> dict[str, Any]:
    stream = _stream()
    try:
        return await asyncio.to_thread(stream.start)
    except RoboflowStreamError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@streaming_router.post("/stop", response_model=StreamStatus)
async def stop_stream() -> dict[str, Any]:
    stream = _stream()
    try:
        return await asyncio.to_thread(stream.stop)
    except RoboflowStreamError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@streaming_router.get("/status", response_model=StreamStatus)
async def stream_status() -> dict[str, Any]:
    return _stream().status()


@streaming_router.get("/latest", response_model=StreamPrediction)
async def latest_prediction() -> dict[str, Any]:
    latest = _stream().latest
    if latest is None:
        raise HTTPException(status_code=404, detail="No predictions received yet.")
    return latest
