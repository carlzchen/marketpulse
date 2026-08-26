"""Alembic 迁移环境。

连接串从 app.config 统一读取：SQLite 时自动转换为同步驱动；
未来迁移 PostgreSQL 只需修改 DATABASE_URL（AD §5.3）。
"""
from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.config import get_settings
from app.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 阶段5 后 models 存在时注册到 metadata（用于 autogenerate）
try:
    import app.db.models  # noqa: F401
except ImportError:
    pass

target_metadata = Base.metadata


def get_sync_url() -> str:
    """返回同步驱动连接串（alembic 内部使用）。"""
    url = get_settings().database_url
    if url.startswith("sqlite+aiosqlite"):
        return url.replace("sqlite+aiosqlite", "sqlite", 1)
    return url


def run_migrations_offline() -> None:
    """离线模式：输出 SQL 脚本。"""
    context.configure(
        url=get_sync_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：直接连接数据库执行迁移。"""
    engine = create_engine(get_sync_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
