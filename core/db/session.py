from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.config import get_settings
from core.lib.models import Base

settings = get_settings()


def to_async_url(url: str) -> str:
    """Use the async PostgreSQL driver when a plain PostgreSQL URL is given."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)

    return url


engine = create_async_engine(to_async_url(settings.database_url), future=True)
SessionLocal = async_sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession]:
    """FastAPI dependency that gives one async database session per request."""
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    """Create all tables that are registered on the core Base."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
