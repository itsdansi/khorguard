from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import detect, health
from app.config import get_settings
from app.services.detector import Detector


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.detector = Detector(settings=settings)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(detect.router, prefix="/api/v1")
    return app


app = create_app()
