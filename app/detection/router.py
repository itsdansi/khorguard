from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ml.yolo_poultry.main import ChickenDetection

detection_router = APIRouter(
    prefix="/detection",
    tags=["Detection"],
)


detector = ChickenDetection()


@detection_router.post("/")
async def detect(
    image: Annotated[UploadFile, File()],
) -> FileResponse:

    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(
            status_code=415,
            detail="Only image files are supported.",
        )

    suffix = Path(image.filename or "image.jpg").suffix or ".jpg"

    try:
        with NamedTemporaryFile(suffix=suffix, delete=False) as temp:
            temp.write(await image.read())
            input_path = Path(temp.name)

        output_path = await detector.image(input_path)

        return FileResponse(
            path=output_path,
            media_type="image/jpeg",
            filename="chicken_detection.jpg",
            background=None,
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Detection failed: {str(e)}",
        ) from e

    finally:
        if "input_path" in locals():
            input_path.unlink(missing_ok=True)
