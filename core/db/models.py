"""Database tables for Khor Guard.

Six tables, kept deliberately small:

    farm              one physical poultry farm
    flock             one batch of birds inside a farm (a grow cycle)
    detection_record  the result of one still-image detection
    segmentation_session  one real-time or batch segmentation run
    health_record     the result of one health assessment
    alert             anything that needs a human to look at it
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

# JSONB on PostgreSQL - binary, indexable, and far faster to query than the
# text-based JSON type. Falls back to plain JSON on SQLite so the test suite
# can still run against a throwaway file.
JSONType = JSON().with_variant(JSONB, "postgresql")

from core.lib.models import Base, TimestampMixin


def _uuid() -> str:
    return uuid.uuid4().hex


def _enum(enum_cls: type[enum.Enum]) -> Enum:
    """Store the enum's *value* ('at_risk') rather than its name ('AT_RISK'),
    so the database reads the same as the JSON the API returns.

    `native_enum=False` means these become VARCHAR + CHECK rather than real
    PostgreSQL ENUM types. That is deliberate: adding a value to a native PG
    enum needs ALTER TYPE, which does not roll back inside a transaction and
    is awkward in a migration. A CHECK constraint is a plain DDL change.
    """
    return Enum(
        enum_cls,
        native_enum=False,
        values_callable=lambda e: [member.value for member in e],
    )


class FlockStage(str, enum.Enum):
    BROODING = "brooding"
    GROWING = "growing"
    FINISHING = "finishing"
    LAYING = "laying"
    CLOSED = "closed"


class HealthStatus(str, enum.Enum):
    HEALTHY = "healthy"
    AT_RISK = "at_risk"
    SICK = "sick"
    UNKNOWN = "unknown"


class SourceType(str, enum.Enum):
    CAMERA = "camera"
    GALLERY = "gallery"
    STREAM = "stream"
    UPLOAD = "upload"


class AlertSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class Farm(Base, TimestampMixin):
    """A physical farm. The mobile app scopes everything to one of these."""

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    location: Mapped[str | None] = mapped_column(String(200))
    owner_name: Mapped[str | None] = mapped_column(String(120))
    shed_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    flocks: Mapped[list[Flock]] = relationship(
        back_populates="farm", cascade="all, delete-orphan"
    )


class Flock(Base, TimestampMixin):
    """One batch of birds placed on one date. Broiler cycles run ~35-42 days."""

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    farm_id: Mapped[str] = mapped_column(ForeignKey("farm.id", ondelete="CASCADE"), index=True)

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    shed_label: Mapped[str | None] = mapped_column(String(60))
    breed: Mapped[str | None] = mapped_column(String(80))
    stage: Mapped[FlockStage] = mapped_column(
        _enum(FlockStage), default=FlockStage.GROWING, nullable=False
    )

    placed_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    initial_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mortality_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    farm: Mapped[Farm] = relationship(back_populates="flocks")
    detections: Mapped[list[DetectionRecord]] = relationship(
        back_populates="flock", cascade="all, delete-orphan"
    )
    health_records: Mapped[list[HealthRecord]] = relationship(
        back_populates="flock", cascade="all, delete-orphan"
    )
    segmentation_sessions: Mapped[list[SegmentationSession]] = relationship(
        back_populates="flock"
    )
    alerts: Mapped[list[Alert]] = relationship(
        back_populates="flock", cascade="all, delete-orphan"
    )

    @property
    def mortality_rate(self) -> float:
        if not self.initial_count:
            return 0.0
        return round(self.mortality_count / self.initial_count * 100, 2)


class DetectionRecord(Base, TimestampMixin):
    """One still-image detection: the yes/no the app shows, plus the evidence."""

    # Every history query is "newest first, optionally filtered by flock",
    # so the composite index carries both the filter and the sort.
    __table_args__ = (
        Index("ix_detection_record_flock_created", "flock_id", "created_at"),
        Index("ix_detection_record_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    # No index=True here: ix_detection_record_flock_created covers it.
    flock_id: Mapped[str | None] = mapped_column(
        ForeignKey("flock.id", ondelete="CASCADE")
    )

    is_chicken: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    chicken_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    top_confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    source: Mapped[SourceType] = mapped_column(
        _enum(SourceType), default=SourceType.CAMERA, nullable=False
    )
    image_width: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    image_height: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Full per-box payload, exactly as the API returned it.
    boxes: Mapped[list | None] = mapped_column(JSONType, default=list)
    annotated_path: Mapped[str | None] = mapped_column(String(400))
    inference_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)

    flock: Mapped[Flock | None] = relationship(back_populates="detections")


class SegmentationSession(Base, TimestampMixin):
    """One segmentation run, either a live stream or an uploaded video."""

    __table_args__ = (Index("ix_segmentation_session_created", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    flock_id: Mapped[str | None] = mapped_column(
        ForeignKey("flock.id", ondelete="SET NULL"), index=True
    )

    source: Mapped[SourceType] = mapped_column(
        _enum(SourceType), default=SourceType.STREAM, nullable=False
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    total_frames: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_detections: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_objects_per_frame: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    peak_objects: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_fps: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    artifact_path: Mapped[str | None] = mapped_column(String(400))
    summary: Mapped[dict | None] = mapped_column(JSONType, default=dict)

    flock: Mapped[Flock | None] = relationship(back_populates="segmentation_sessions")


class HealthRecord(Base, TimestampMixin):
    """One health assessment. Written by the health API, real model or placeholder."""

    __table_args__ = (
        Index("ix_health_record_flock_created", "flock_id", "created_at"),
        Index("ix_health_record_created", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    # No index=True here: ix_health_record_flock_created covers it.
    flock_id: Mapped[str | None] = mapped_column(
        ForeignKey("flock.id", ondelete="CASCADE")
    )

    status: Mapped[HealthStatus] = mapped_column(
        _enum(HealthStatus), default=HealthStatus.UNKNOWN, nullable=False
    )
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    birds_assessed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    healthy_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    at_risk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sick_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    indicators: Mapped[dict | None] = mapped_column(JSONType, default=dict)
    model_version: Mapped[str] = mapped_column(String(60), default="placeholder", nullable=False)
    source: Mapped[SourceType] = mapped_column(
        _enum(SourceType), default=SourceType.CAMERA, nullable=False
    )
    note: Mapped[str | None] = mapped_column(Text)

    flock: Mapped[Flock | None] = relationship(back_populates="health_records")


class Alert(Base, TimestampMixin):
    """Something a farmer should look at. Raised by any feature."""

    # The dashboard asks for unread alerts, newest first.
    __table_args__ = (Index("ix_alert_unread_created", "is_read", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    flock_id: Mapped[str | None] = mapped_column(
        ForeignKey("flock.id", ondelete="CASCADE"), index=True
    )

    severity: Mapped[AlertSeverity] = mapped_column(
        _enum(AlertSeverity), default=AlertSeverity.INFO, nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    source_feature: Mapped[str] = mapped_column(String(40), default="system", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    flock: Mapped[Flock | None] = relationship(back_populates="alerts")
