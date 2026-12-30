from pathlib import Path
from typing import Any
from uuid import uuid4

import cv2
import numpy as np
from PIL import Image
from ultralytics import YOLO

from core.lib.models import VisionModel

ImageInput = str | Path | Image.Image
VideoInput = str | Path


class ChickenDetection(VisionModel):
    def __init__(
        self,
        model_path: str | Path = "models/yolov11s.pt",
        confidence: float = 0.8,
    ) -> None:
        try:
            self.model_path = Path(model_path)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Invalid model path: {model_path}") from e

        if not self.model_path.is_file():
            raise FileNotFoundError(f"YOLO model not found: {self.model_path}")

        self.confidence = confidence
        self.model = YOLO(str(self.model_path))

    def array_(self, img_array: np.ndarray):
        results = self.model.predict(
            source=img_array,
            verbose=False,
        )
        return results[0].plot()

    async def image(self, image: ImageInput) -> Path:
        results = self.model.predict(
            source=image,
            conf=self.confidence,
            save=True,
            project="assets",
            name="chicken_detection",
            exist_ok=True,
        )
        if not results:
            raise RuntimeError("YOLO did not return any detection results.")

        output_path = Path(results[0].save_dir) / Path(results[0].path).name
        if not output_path.is_file():
            raise FileNotFoundError(f"Detection output not found: {output_path}")
        return output_path


class ChickenSegmentation:
    def __init__(
        self,
        model_path: str | Path = "models/yolo26s.pt",
        confidence: float = 0.5,
    ) -> None:
        try:
            self.model_path = Path(model_path)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid model path: {model_path}") from exc

        if not self.model_path.is_file():
            raise FileNotFoundError(f"YOLO model not found: {self.model_path}")

        self.confidence = confidence
        self.model = YOLO(str(self.model_path))

    def _extract_details(
        self,
        result: Any,
        frame_number: int,
    ) -> list[dict[str, Any]]:
        """Extract bounding boxes and segmentation polygons."""

        detections = []

        if result.boxes is None:
            return detections

        boxes = result.boxes
        masks = result.masks

        for index in range(len(boxes)):
            class_id = int(boxes.cls[index].item())
            confidence = float(boxes.conf[index].item())

            # Bounding box: x1, y1, x2, y2
            bbox = boxes.xyxy[index].cpu().tolist()

            # Segmentation polygon coordinates
            polygon = []

            if masks is not None and index < len(masks.xy):
                polygon = masks.xy[index].tolist()

            detections.append(
                {
                    "frame": frame_number,
                    "class_id": class_id,
                    "class_name": self.model.names[class_id],
                    "confidence": confidence,
                    "bounding_box": {
                        "x1": bbox[0],
                        "y1": bbox[1],
                        "x2": bbox[2],
                        "y2": bbox[3],
                    },
                    "segmentation_polygon": polygon,
                }
            )

        return detections

    def video(
        self,
        video_path: str | Path,
        output_dir: str | Path = "assets/segmentation",
    ) -> dict[str, Any]:
        """
        Process a video and return:
        - Annotated video path
        - Frame-level segmentation details
        - Detection statistics
        """

        video_path = Path(video_path)
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        if not video_path.is_file():
            raise FileNotFoundError(f"Video not found: {video_path}")

        capture = cv2.VideoCapture(str(video_path))

        if not capture.isOpened():
            raise ValueError("Unable to open uploaded video.")

        fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))

        output_path = output_dir / f"{uuid4().hex}.mp4"

        writer = cv2.VideoWriter(
            str(output_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )

        if not writer.isOpened():
            capture.release()
            raise RuntimeError("Unable to create annotated video.")

        frames = []
        frame_number = 0

        try:
            while True:
                success, frame = capture.read()

                if not success:
                    break

                frame_number += 1

                result = self.model.predict(
                    source=frame,
                    conf=self.confidence,
                    verbose=False,
                )[0]

                # Extract segmentation information.
                detections = self._extract_details(
                    result=result,
                    frame_number=frame_number,
                )

                # Annotated frame: bounding boxes + segmentation masks.
                annotated_frame = result.plot()

                writer.write(annotated_frame)

                frames.append(
                    {
                        "frame": frame_number,
                        "detections": detections,
                        "detection_count": len(detections),
                    }
                )

        finally:
            capture.release()
            writer.release()

        total_detections = sum(frame["detection_count"] for frame in frames)

        return {
            "video_path": str(output_path),
            "metadata": {
                "total_frames": frame_number,
                "fps": fps,
                "width": width,
                "height": height,
                "total_detections": total_detections,
            },
            "frames": frames,
        }
