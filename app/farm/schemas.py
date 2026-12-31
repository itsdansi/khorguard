from datetime import datetime

from core.lib.schemas import BaseSchema


class FlockOut(BaseSchema):
    id: str
    farm_id: str
    name: str
    shed_label: str | None = None
    breed: str | None = None
    stage: str
    placed_on: datetime | None = None
    initial_count: int
    current_count: int
    mortality_count: int


class FarmOut(BaseSchema):
    id: str
    name: str
    location: str | None = None
    owner_name: str | None = None
    shed_count: int


class AlertOut(BaseSchema):
    id: str
    flock_id: str | None = None
    severity: str
    title: str
    body: str | None = None
    source_feature: str
    is_read: bool
