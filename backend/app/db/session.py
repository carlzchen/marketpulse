"""数据库会话管理：异步引擎 + 会话工厂 + FastAPI 依赖注入。

当前使用 SQLite(WAL)；未来迁移 PostgreSQL 仅需修改 DATABASE_URL
（SQLAlchemy 方言兼容，见 AD §5.3）。
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from functools import lru_cache

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings
from app.db.base import Base

logger = logging.getLogger(__name__)


@lru_cache
def get_engine() -> AsyncEngine:
    """创建（并缓存）异步数据库引擎。"""
    settings = get_settings()
    connect_args: dict[str, object] = {}
    if settings.database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}

    engine = create_async_engine(settings.database_url, echo=False, connect_args=connect_args)

    if settings.database_url.startswith("sqlite"):
        # SQLite 启用 WAL 模式，提升并发读写能力
        @event.listens_for(engine.sync_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: object, _connection_record: object) -> None:
            cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    logger.info("数据库引擎已创建: %s", settings.database_url.split("://", 1)[0])
    return engine


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """创建（并缓存）异步会话工厂。"""
    return async_sessionmaker(get_engine(), expire_on_commit=False, class_=AsyncSession)


def get_sync_database_url() -> str:
    """同步驱动连接串（APScheduler JobStore / Alembic 使用）。"""
    url = get_settings().database_url
    if url.startswith("sqlite+aiosqlite"):
        return url.replace("sqlite+aiosqlite", "sqlite", 1)
    return url


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖：每个请求一个会话。"""
    async with get_session_factory()() as session:
        yield session


async def init_db() -> None:
    """启动时建表（MVP 用 create_all；正式迁移由 Alembic 管理）。"""
    import app.db.models  # noqa: F401  确保模型注册到 Base.metadata

    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("数据库初始化完成")
