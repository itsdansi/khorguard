from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.detection.router import detection_router
from app.farm.router import farm_router
from app.health.router import health_analysis_router
from app.health_check.router import health_router
from app.segmentation.router import segmentation_router
from core.config import get_settings
from core.db.session import dispose_db, init_db
from core.lib.exceptions import AppError


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield
    await dispose_db()


def add_cors(app: FastAPI, allowed_origins: str):
    origins: list = [o.strip() for o in allowed_origins.split(",") if o.strip()]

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
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": exc.code, "detail": exc.message},
        )


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        lifespan=lifespan,
    )
    add_cors(app, settings.cors_middleware)
    register_exception_handlers(app)

    app.include_router(health_router, prefix="/api/v1")
    app.include_router(detection_router, prefix="/api/v1")
    app.include_router(segmentation_router, prefix="/api/v1")
    app.include_router(health_analysis_router, prefix="/api/v1")
    app.include_router(farm_router, prefix="/api/v1")

    return app


app = create_app()
