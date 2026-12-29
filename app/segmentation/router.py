import json
import shutil
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ml.yolo_poultry.main import ChickenSegmentation

segmentation_router = APIRouter(
    prefix="/segmentation",
    tags=["Segmentation"],
)

segmenter = ChickenSegmentation()


@segmentation_router.post("/video")
async def segment_video(
    video: Annotated[UploadFile, File()],
) -> FileResponse:

    if not video.filename:
        raise HTTPException(400, "Missing video filename.")

    try:
        with TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)

            input_path = temp_path / f"input{Path(video.filename).suffix}"

            with input_path.open("wb") as buffer:
                shutil.copyfileobj(video.file, buffer)

            result = segmenter.video(input_path)

            output_path = Path(result["video_path"])

            zip_path = Path("assets/segmentation") / f"{output_path.stem}.zip"
            zip_path.parent.mkdir(parents=True, exist_ok=True)

            with zipfile.ZipFile(
                zip_path,
                "w",
                compression=zipfile.ZIP_DEFLATED,
            ) as archive:
                archive.write(
                    output_path,
                    arcname="annotated.mp4",
                )

                archive.writestr(
                    "segmentation.json",
                    json.dumps(result, indent=4),
                )

            return FileResponse(
                path=zip_path,
                media_type="application/zip",
                filename=f"{output_path.stem}.zip",
            )

    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(400, str(exc)) from exc

    except Exception as exc:
        raise HTTPException(
            500,
            f"Segmentation failed: {exc}",
        ) from exc

    finally:
        await video.close()
