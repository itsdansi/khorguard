from collections.abc import Callable
from typing import Any

from inference_sdk import InferenceHTTPClient
from inference_sdk.webrtc import VideoFileSource, StreamConfig, VideoMetadata


class RoboflowVideo:
    def __init__(
        self,
        api_key: str,
        workspace: str,
        workflow: str,
        image_input: str = "image",
    ):
        self.client = InferenceHTTPClient.init(
            api_url="https://serverless.roboflow.com",
            api_key=api_key,
        )

        self.workspace = workspace
        self.workflow = workflow
        self.image_input = image_input
        self.session = None

    def process(
        self,
        video_path: str,
        on_data: Callable[[dict[str, Any], VideoMetadata], None],
    ):
        source = VideoFileSource(
            video_path,
            realtime_processing=False,
        )

        config = StreamConfig(
            stream_output=[],
            data_output=["predictions"],
            requested_plan="webrtc-gpu-medium",
            requested_region="us",
        )

        self.session = self.client.webrtc.stream(
            source=source,
            workflow=self.workflow,
            workspace=self.workspace,
            image_input=self.image_input,
            config=config,
        )

        @self.session.on_data()
        def receive_data(data: dict, metadata: VideoMetadata):
            on_data(data, metadata)

        self.session.run()

    def stop(self):
        if self.session is not None:
            self.session.close()
