"""Roboflow serverless WebRTC adapter for the chicken peck-detection workflow.

Wraps a `client.webrtc.stream(...)` session in a background thread so the API can
start it, stop it, and read the most recent predictions without blocking.

Requires the webrtc extra:

    pip install -U "inference-sdk[webrtc]"
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

DEFAULT_API_URL = "https://serverless.roboflow.com"
DEFAULT_RESOLUTION = (1280, 720)
DEFAULT_PLAN = "webrtc-gpu-medium"  # webrtc-gpu-small | webrtc-gpu-medium | webrtc-gpu-large
DEFAULT_REGION = "us"  # us | eu | ap
DEFAULT_TIMEOUT = 3600  # 60 minutes


class RoboflowStreamError(RuntimeError):
    """Raised when the stream cannot be started or is in the wrong state."""


class RoboflowPeckStream:
    """A single webcam -> Roboflow workflow streaming session."""

    def __init__(
        self,
        api_key: str,
        workspace: str,
        workflow: str,
        api_url: str = DEFAULT_API_URL,
        resolution: tuple[int, int] = DEFAULT_RESOLUTION,
        requested_plan: str = DEFAULT_PLAN,
        requested_region: str = DEFAULT_REGION,
        processing_timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        if not api_key:
            raise RoboflowStreamError("Roboflow API key is not configured.")

        self.api_key = api_key
        self.workspace = workspace
        self.workflow = workflow
        self.api_url = api_url
        self.resolution = resolution
        self.requested_plan = requested_plan
        self.requested_region = requested_region
        self.processing_timeout = processing_timeout

        self._lock = threading.Lock()
        self._session: Any | None = None
        self._thread: threading.Thread | None = None
        self._latest: dict[str, Any] | None = None
        self._started_at: datetime | None = None
        self._frames_seen = 0
        self._error: str | None = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def latest(self) -> dict[str, Any] | None:
        with self._lock:
            return self._latest

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "running": self.is_running,
                "workspace": self.workspace,
                "workflow": self.workflow,
                "started_at": self._started_at.isoformat() if self._started_at else None,
                "frames_seen": self._frames_seen,
                "error": self._error,
            }

    def start(self) -> dict[str, Any]:
        if self.is_running:
            raise RoboflowStreamError("Stream is already running.")

        try:
            from inference_sdk import InferenceHTTPClient
            from inference_sdk.webrtc import StreamConfig, VideoMetadata, WebcamSource
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise RoboflowStreamError(
                'inference-sdk is not installed. Run: pip install -U "inference-sdk[webrtc]"'
            ) from exc

        client = InferenceHTTPClient.init(api_url=self.api_url, api_key=self.api_key)
        source = WebcamSource(resolution=self.resolution)
        config = StreamConfig(
            # data_output=["predictions"],  # set to your workflow's data output name
            processing_timeout=self.processing_timeout,
            requested_plan=self.requested_plan,
            requested_region=self.requested_region,
        )

        session = client.webrtc.stream(
            source=source,
            workflow=self.workflow,
            workspace=self.workspace,
            image_input="image",
            config=config,
        )

        @session.on_data()
        def _on_data(data: dict, metadata: "VideoMetadata") -> None:
            with self._lock:
                self._frames_seen += 1
                self._latest = {
                    "frame_id": metadata.frame_id,
                    "received_at": datetime.now(timezone.utc).isoformat(),
                    "data": data,
                }

        with self._lock:
            self._session = session
            self._latest = None
            self._frames_seen = 0
            self._error = None
            self._started_at = datetime.now(timezone.utc)

        def _run() -> None:
            try:
                session.run()  # blocks until the session closes
            except Exception as exc:  # pragma: no cover - network/session failure
                with self._lock:
                    self._error = str(exc)

        self._thread = threading.Thread(target=_run, name="roboflow-peck-stream", daemon=True)
        self._thread.start()
        return self.status()

    def stop(self) -> dict[str, Any]:
        session = self._session
        if session is None:
            raise RoboflowStreamError("Stream is not running.")

        session.close()  # idempotent, ends run()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=10)

        self._session = None
        self._thread = None
        with self._lock:
            self._started_at = None
        return self.status()


if __name__ == "__main__":
    import os
    import time

    stream = RoboflowPeckStream(
        api_key=os.environ["ROBOFLOW_API_KEY"],
        workspace=os.getenv("ROBOFLOW_WORKSPACE", "sujan-u4cjd"),
        workflow=os.getenv("ROBOFLOW_WORKFLOW", "chicken-peck-detection"),
    )
    stream.start()
    try:
        while stream.is_running:
            print(stream.latest)
            time.sleep(1)
    except KeyboardInterrupt:
        stream.stop()
