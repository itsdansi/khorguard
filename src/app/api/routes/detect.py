from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.schemas.detection import DetectionResponse

router = APIRouter(tags=["detection"])


@router.post("/detect", response_model=DetectionResponse)
async def detect(request: Request, file: UploadFile = File(...)) -> DetectionResponse:
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image.")

    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="File is empty.")

    detector = request.app.state.detector
    try:
        return detector.predict(image_bytes)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
