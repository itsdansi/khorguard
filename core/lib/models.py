"""Abstract models shared by all features."""

import re
from abc import ABC, abstractmethod
from typing import Any

from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column


class Base(DeclarativeBase):
    """Base class for all database models."""

    @declared_attr.directive
    def __tablename__(cls) -> str:
        name = re.sub(r"(?<!^)(?=[A-Z])", "_", cls.__name__)
        return name.lower()


class TimestampMixin:
    """Adds created_at and updated_at to a database model."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class VisionModel(ABC):
    """Abstract interface for every computer vision model in the app.

    Concrete models live under `ml/`. Implement these three members and the
    routers can swap one model for another without changing.
    """

    @property
    @abstractmethod
    def is_ready(self) -> bool:
        """True when the model is loaded and can predict."""

    @abstractmethod
    def load(self) -> None:
        """Load the model weights."""

    @abstractmethod
    def predict(self, image: Any) -> Any:
        """Run the model on one image."""
