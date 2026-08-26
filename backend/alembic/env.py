"""Alembic 迁移环境。

连接串从 app.config 统一读取：SQLite 时自动转换为同步驱动；
未来迁移 PostgreSQL 只需修改 DATABASE_URL（AD §5.3）。
"""

from __future__ import annotations

from logging.config import fileConfig

from sqlalchemy import create_engine, pool

import app.db.models  # noqa: F401  模型注册到 metadata（用于 autogenerate）
from alembic import context
from app.db.base import Base
from app.db.session import get_sync_database_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url() -> str:
    """使用统一连接串转换（见 app.db.session.get_sync_database_url）。"""
    return get_sync_database_url()


def run_migrations_offline() -> None:
    """离线模式：输出 SQL 脚本。"""
    context.configure(
        url=get_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：直接连接数据库执行迁移。"""
    engine = create_engine(get_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
