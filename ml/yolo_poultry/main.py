from pathlib import Path
from threading import Lock

import numpy as np
from PIL import Image
from ultralytics import YOLO

from core.lib.models import VisionModel

ImageInput = str | Path | Image.Image
VideoInput = str | Path


class ChickenDetection(VisionModel):
    def __init__(
        self,
        model_path: str | Path = "models/best_high_range.pt",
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


class ChickenSegmentation(VisionModel):
    def __init__(
        self,
        model_path: str | Path = "models/yolo26s-seg.pt",
        confidence: float = 0.5,
    ) -> None:
        try:
            self.model_path = Path(model_path)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Invalid model path: {model_path}") from e

        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"YOLO model not found: {self.model_path}, Please run python3 scripts/yolo_model_downloader/chicken_segmentation.py"
            )

        self.confidence = confidence
        self.model = YOLO(str(self.model_path))
        self._lock = Lock()  # the model keeps state, so it handles one video at a time

    def video(self, video: VideoInput) -> dict:
        """Save an annotated copy of the video and return its path and the masks per frame."""
        with self._lock:
            results = self.model.predict(
                source=video,
                conf=self.confidence,
                save=True,
                project="assets",
                name="chicken_segmentation",
                exist_ok=True,
                stream=True,  # one frame at a time, so long videos do not fill the memory
                verbose=False,
            )
            frames = [{"frame": i, "objects": self._objects(r)} for i, r in enumerate(results)]
            save_dir = Path(self.model.predictor.save_dir)

        # The extension depends on the system: .mp4 on macOS, .avi elsewhere.
        output_path = next(save_dir.glob(f"{Path(video).stem}.*"), None)
        if output_path is None:
            raise ValueError("The video could not be read.")
        return {"video_path": str(output_path), "frames": frames}

    @staticmethod
    def _objects(result) -> list[dict]:
        """Convert one frame's result to JSON-friendly values. Coordinates are in pixels."""
        if result.masks is None:
            return []
        return [
            {
                "class": result.names[int(box.cls)],
                "confidence": round(float(box.conf), 4),
                "box": [round(v, 1) for v in box.xyxy[0].tolist()],
                "polygon": polygon.round(1).tolist(),
            }
            for box, polygon in zip(result.boxes, result.masks.xy, strict=True)
        ]
