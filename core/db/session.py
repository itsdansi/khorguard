from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from core.config import get_settings
from core.lib.models import Base

# Importing the table module registers every model on `Base.metadata`,
# which is what `init_db` creates. Without this import the database is empty.
from core.db import models as _models  # noqa: F401

settings = get_settings()


def to_async_url(url: str) -> str:
    """Use an async driver when a plain sync URL is given.

    Managed PostgreSQL providers hand out `postgres://` or `postgresql://`
    URLs, which SQLAlchemy would route to the synchronous driver. Rewriting
    them here means the URL can be pasted into `.env` untouched.
    """
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    # SQLite is still accepted, for tests that want a throwaway file.
    if url.startswith("sqlite://") and "+" not in url.split("://")[0]:
        return url.replace("sqlite://", "sqlite+aiosqlite://", 1)

    return url


DATABASE_URL = to_async_url(settings.database_url)
_IS_SQLITE = DATABASE_URL.startswith("sqlite")

# SQLite ignores pool arguments; PostgreSQL needs them.
_engine_kwargs: dict = {"future": True, "echo": settings.db_echo}

if not _IS_SQLITE:
    _engine_kwargs.update(
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_recycle=settings.db_pool_recycle_seconds,
        pool_pre_ping=True,
    )

engine = create_async_engine(DATABASE_URL, **_engine_kwargs)
SessionLocal = async_sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that gives one async database session per request."""
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    """Create all tables that are registered on the core Base."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def dispose_db() -> None:
    """Close the connection pool on shutdown."""
    await engine.dispose()
