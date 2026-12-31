"""YOLO-backed detection and segmentation for poultry.

`ChickenDetection` answers the still-image question the app asks: is there a
chicken in this picture, and how many. `ChickenSegmentation` handles video,
both as a batch upload and frame by frame for the live stream.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import cv2
import numpy as np
from PIL import Image
from ultralytics import YOLO

from core.config import get_settings
from core.lib.models import VisionModel

ImageInput = str | Path | Image.Image
VideoInput = str | Path

settings = get_settings()


def _looks_like_chicken(label: str) -> bool:
    """True when a model label refers to a bird we care about."""
    lowered = label.lower().replace("-", "_")
    return any(token in lowered for token in settings.chicken_class_names)


def _looks_dead(label: str) -> bool:
    lowered = label.lower()
    return "dead" in lowered or "mortality" in lowered or "cull" in lowered


class ChickenDetection(VisionModel):
    """Still-image and single-frame detection."""

    def __init__(
        self,
        model_path: str | Path | None = None,
        confidence: float | None = None,
    ) -> None:
        path = model_path if model_path is not None else settings.yolo_model_path

        try:
            self.model_path = Path(path)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Invalid model path: {path}") from e

        if not self.model_path.is_file():
            raise FileNotFoundError(f"YOLO model not found: {self.model_path}")

        self.confidence = (
            confidence if confidence is not None else settings.detection_confidence
        )
        self.model: YOLO | None = None
        self.load()

    # ---- VisionModel interface -------------------------------------------

    @property
    def is_ready(self) -> bool:
        return self.model is not None

    def load(self) -> None:
        self.model = YOLO(str(self.model_path))

    def predict(self, image: Any) -> Any:
        if self.model is None:
            raise RuntimeError("Model is not loaded.")
        return self.model.predict(source=image, conf=self.confidence, verbose=False)

    # ---- Detection --------------------------------------------------------

    def array_(self, img_array: np.ndarray):
        """Annotate one BGR frame and hand back the drawn image."""
        results = self.model.predict(source=img_array, verbose=False)
        return results[0].plot()

    def analyze(self, image: ImageInput | np.ndarray) -> dict[str, Any]:
        """Run detection and return structured JSON rather than an image.

        This is what the mobile app's "is there a chicken?" screen calls.
        """
        started = time.perf_counter()
        results = self.model.predict(source=image, conf=self.confidence, verbose=False)

        if not results:
            raise RuntimeError("YOLO did not return any detection results.")

        result = results[0]
        height, width = result.orig_shape
        image_area = float(width * height) or 1.0

        items: list[dict[str, Any]] = []
        by_label: dict[str, int] = {}
        dead = 0

        boxes = result.boxes

        if boxes is not None:
            for index in range(len(boxes)):
                class_id = int(boxes.cls[index].item())
                label = str(self.model.names[class_id])
                confidence = float(boxes.conf[index].item())
                x1, y1, x2, y2 = (float(v) for v in boxes.xyxy[index].cpu().tolist())

                is_chicken = _looks_like_chicken(label)
                is_dead = _looks_dead(label)
                dead += int(is_dead)
                by_label[label] = by_label.get(label, 0) + 1

                items.append(
                    {
                        "label": label,
                        "class_id": class_id,
                        "confidence": round(confidence, 4),
                        "box": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                        "is_chicken": is_chicken,
                        "is_dead": is_dead,
                        "box_area_ratio": round(
                            ((x2 - x1) * (y2 - y1)) / image_area, 6
                        ),
                    }
                )

        chickens = [item for item in items if item["is_chicken"]]

        # If the model is a single-class poultry model, every detection counts.
        if not chickens and items and len(self.model.names) == 1:
            chickens = items
            for item in items:
                item["is_chicken"] = True

        top_confidence = max((item["confidence"] for item in chickens), default=0.0)

        return {
            "is_chicken": bool(chickens),
            "chicken_count": len(chickens),
            "top_confidence": top_confidence,
            "detections": items,
            "count": {
                "total": len(items),
                "alive": len(chickens) - dead if len(chickens) >= dead else len(chickens),
                "dead": dead,
                "by_label": by_label,
                "image_width": int(width),
                "image_height": int(height),
            },
            "inference_ms": round((time.perf_counter() - started) * 1000, 2),
            "model": self.model_path.name,
        }

    async def image(self, image: ImageInput) -> Path:
        """Annotate an image on disk and return the path to the drawn copy."""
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


class ChickenSegmentation(VisionModel):
    """Video segmentation, batch and live."""

    def __init__(
        self,
        model_path: str | Path | None = None,
        confidence: float | None = None,
    ) -> None:
        path = model_path if model_path is not None else settings.segmentation_model_path

        try:
            self.model_path = Path(path)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid model path: {path}") from exc

        if not self.model_path.is_file():
            raise FileNotFoundError(f"YOLO model not found: {self.model_path}")

        self.confidence = (
            confidence if confidence is not None else settings.segmentation_confidence
        )
        self.model: YOLO | None = None
        self.load()

    # ---- VisionModel interface -------------------------------------------

    @property
    def is_ready(self) -> bool:
        return self.model is not None

    def load(self) -> None:
        self.model = YOLO(str(self.model_path))

    def predict(self, image: Any) -> Any:
        return self.model.predict(source=image, conf=self.confidence, verbose=False)

    # ---- Shared extraction ------------------------------------------------

    def _extract_details(self, result: Any, frame_number: int) -> list[dict[str, Any]]:
        """Pull bounding boxes and segmentation polygons out of one result."""

        detections: list[dict[str, Any]] = []

        if result.boxes is None:
            return detections

        boxes = result.boxes
        masks = result.masks

        for index in range(len(boxes)):
            class_id = int(boxes.cls[index].item())
            confidence = float(boxes.conf[index].item())
            bbox = boxes.xyxy[index].cpu().tolist()

            polygon: list = []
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

    # ---- Live stream ------------------------------------------------------

    def segment_frame(
        self,
        frame: np.ndarray,
        frame_number: int = 0,
        annotate: bool = True,
    ) -> tuple[np.ndarray, list[dict[str, Any]]]:
        """Segment one BGR frame. Returns the annotated frame and its detections.

        Used by the `/segmentation/stream` WebSocket.
        """
        result = self.model.predict(source=frame, conf=self.confidence, verbose=False)[0]
        detections = self._extract_details(result=result, frame_number=frame_number)
        annotated = result.plot() if annotate else frame
        return annotated, detections

    # ---- Batch video ------------------------------------------------------

    def video(
        self,
        video_path: str | Path,
        output_dir: str | Path = "assets/segmentation",
    ) -> dict[str, Any]:
        """Process a whole video: annotated copy, per-frame details, statistics."""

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

        frames: list[dict[str, Any]] = []
        frame_number = 0

        try:
            while True:
                success, frame = capture.read()

                if not success:
                    break

                frame_number += 1

                annotated_frame, detections = self.segment_frame(
                    frame=frame, frame_number=frame_number
                )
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
        peak = max((frame["detection_count"] for frame in frames), default=0)

        return {
            "video_path": str(output_path),
            "metadata": {
                "total_frames": frame_number,
                "fps": fps,
                "width": width,
                "height": height,
                "total_detections": total_detections,
                "peak_objects": peak,
                "avg_objects_per_frame": round(
                    total_detections / frame_number if frame_number else 0.0, 3
                ),
            },
            "frames": frames,
        }
