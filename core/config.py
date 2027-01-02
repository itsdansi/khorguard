from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Khor Guard API"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_middleware: str = "http://localhost:8000"
    # Database
    database_url: str = "postgresql+asyncpg://postgres:password@localhost:5432/my_database"

    # Vision model
    model_path: Path = Path("models/khorguard.pt")
    yolo_model_path: Path = Path("models/poultry_yolo.pt")
    model_device: str = "cpu"
    confidence_threshold: float = 0.5
    iou_threshold: float = 0.45
    image_size: int = 640

    # Roboflow streaming
    roboflow_api_key: str = ""
    roboflow_workspace: str = "sujan-u4cjd"
    roboflow_workflow: str = "chicken-peck-detection"

    # Class labels in model output order. Edit to match your trained model.
    class_names: tuple[str, ...] = (
        "healthy_chicken",
        "sick_chicken",
        "predator",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
