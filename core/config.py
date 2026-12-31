from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Khor Guard API"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_middleware: str = "http://localhost:8000"

    # Database. PostgreSQL, via the asyncpg driver.
    # `to_async_url` in core/db/session.py upgrades a plain postgresql:// URL,
    # so a managed-database URL can be pasted in as-is.
    database_url: str = "postgresql+asyncpg://postgres:password@localhost:5432/khorguard"

    # Connection pool. Raise pool_size if the streaming endpoints start
    # queueing - each live socket writes a session row when it closes.
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle_seconds: int = 1800
    db_echo: bool = False

    # Vision models.
    model_path: Path = Path("models/khorguard.pt")
    yolo_model_path: Path = Path("models/yolov11s.pt")
    segmentation_model_path: Path = Path("models/best_high_range.pt")

    # Poultry health model. Drop the trained weights at this path and the
    # health API switches from the placeholder to the real model on restart.
    health_model_path: Path = Path("models/khorguard_health.pt")

    model_device: str = "cpu"
    confidence_threshold: float = 0.5
    detection_confidence: float = 0.8
    segmentation_confidence: float = 0.5
    iou_threshold: float = 0.45
    image_size: int = 640

    # Streaming.
    stream_jpeg_quality: int = 85
    stream_max_fps: int = 15

    # Which class names from the detector count as a chicken.
    chicken_class_names: tuple[str, ...] = ("chicken", "bird", "hen", "poultry", "broiler")

    # Class labels in model output order. Edit to match your trained model.
    class_names: tuple[str, ...] = (
        "healthy_chicken",
        "sick_chicken",
        "predator",
    )

    # Labels the health model can return, in output order.
    health_class_names: tuple[str, ...] = (
        "healthy",
        "at_risk",
        "sick",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
