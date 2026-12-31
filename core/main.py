from contextlib import asynccontextmanager

# from app.api.detection.service import Detector
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.activity_recognition.router import activity_router
from app.detection.router import detection_router
from app.health_check.router import health_router
from app.screening.router import screening_router
from app.segmentation.router import segmentation_router
from core.config import get_settings
from core.db.session import init_db
from core.lib.exceptions import AppError

# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     await init_db()
#     yield


def add_cors(app: FastAPI, allowed_origins: str):
    origins: list = allowed_origins.split(",")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.message)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        # lifespan=lifespan
    )
    add_cors(app, settings.cors_middleware)
    register_exception_handlers(app)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(detection_router, prefix="/api/v1")
    app.include_router(segmentation_router, prefix="/api/v1")
    app.include_router(screening_router, prefix="/api/v1")
    app.include_router(activity_router, prefix="/api/v1")
    # app.state.detector = Detector(settings=settings)
    # app.include_router(detection_router, prefix="/api/v1")
    return app


app = create_app()
