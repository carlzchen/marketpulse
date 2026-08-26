"""阶段0 验证：数据库引擎 / 建表 / 会话。"""

import pytest
from sqlalchemy import text

from app.db.session import get_engine, get_session, init_db


@pytest.mark.asyncio
async def test_engine_connect() -> None:
    """引擎应能建立连接并执行查询。"""
    async with get_engine().connect() as conn:
        result = await conn.execute(text("SELECT 1"))
        assert result.scalar() == 1


@pytest.mark.asyncio
async def test_session_get() -> None:
    """会话工厂应能产出可用会话。"""
    async for session in get_session():
        result = await session.execute(text("SELECT 1"))
        assert result.scalar() == 1


@pytest.mark.asyncio
async def test_init_db_creates_sqlite() -> None:
    """init_db 在无模型（阶段5 前）时应正常执行不报错。"""
    await init_db()
