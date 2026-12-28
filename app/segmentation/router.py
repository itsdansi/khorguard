from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ml.yolo_poultry.main import ChickenSegmentation

segmentation_router = APIRouter(
    prefix="/detection",
    tags=["Detection"],
)


segmenter = ChickenSegmentation()


@segmentation_router.post("/")
async def segment(
    video: Annotated[UploadFile, File()],
) -> FileResponse:
    output_path = await segmenter.video(video.file)
    return FileResponse(path=output_path, media_type="video/mp4")
