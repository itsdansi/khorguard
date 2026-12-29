from pathlib import Path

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


class ChickenSegmentation(VisionModel):
    def __init__(
        self,
        model_path: str | Path = "models/yolo26s.pt",
    ) -> None:
        try:
            self.model_path = Path(model_path)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Invalid model path: {model_path}") from e

        if not self.model_path.is_file():
            raise FileNotFoundError(
                f"YOLO model not found: {self.model_path}, Please run python3 scripts/yolo_model_downloader/chicken_segmentation.py"
            )

        self.model = YOLO(str(self.model_path))

        async def video(self, video: VideoInput) -> None:
            results = self.model.predict(
                source=video,
                conf=self.confidence,
                save=True,
                project="assets",
                name="chicken_segmentation",
                exist_ok=True,
            )
            if not results:
                raise RuntimeError("YOLO did not return any detection results.")
            return results[0].save_dir
