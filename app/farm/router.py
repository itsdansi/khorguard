from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.farm.schemas import AlertOut, FarmOut, FlockOut
from core.db.models import Alert, Farm, Flock
from core.db.session import get_db

farm_router = APIRouter(prefix="/farm", tags=["Farm"])


@farm_router.get("/farms", response_model=list[FarmOut])
async def list_farms(db: Annotated[AsyncSession, Depends(get_db)]) -> list[FarmOut]:
    rows = (await db.execute(select(Farm).order_by(Farm.name))).scalars().all()
    return [FarmOut.model_validate(row) for row in rows]


@farm_router.get("/flocks", response_model=list[FlockOut])
async def list_flocks(
    db: Annotated[AsyncSession, Depends(get_db)],
    farm_id: Annotated[str | None, Query()] = None,
) -> list[FlockOut]:
    statement = select(Flock).order_by(Flock.created_at.desc())

    if farm_id:
        statement = statement.where(Flock.farm_id == farm_id)

    rows = (await db.execute(statement)).scalars().all()
    return [FlockOut.model_validate(row) for row in rows]


@farm_router.get("/alerts", response_model=list[AlertOut])
async def list_alerts(
    db: Annotated[AsyncSession, Depends(get_db)],
    unread_only: Annotated[bool, Query()] = False,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[AlertOut]:
    statement = select(Alert).order_by(Alert.created_at.desc()).limit(limit)

    if unread_only:
        statement = statement.where(Alert.is_read.is_(False))

    rows = (await db.execute(statement)).scalars().all()
    return [AlertOut.model_validate(row) for row in rows]
