"""阶段5 验证：ORM 模型建表 + 各仓储 CRUD（独立内存库，不污染开发库）。"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db import models  # noqa: F401  注册全部表到 metadata
from app.db.base import Base
from app.db.models import Alert, AlertResult, DailyBar, Filter, Setting, User
from app.repositories.alert_repo import AlertRepository
from app.repositories.alert_result_repo import AlertResultRepository
from app.repositories.daily_bar_repo import DailyBarRepository
from app.repositories.filter_repo import FilterRepository
from app.repositories.setting_repo import SettingRepository


@pytest.fixture
async def session() -> AsyncSession:
    """每个测试一个独立的内存数据库。"""
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


async def _save_user(s: AsyncSession) -> User:
    user = User(username="dad", password_hash="hash")
    s.add(user)
    await s.commit()
    await s.refresh(user)
    return user


# ── User ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_user_crud(session: AsyncSession) -> None:
    user = User(username="dad", password_hash="hash")
    session.add(user)
    await session.commit()
    await session.refresh(user)
    assert user.id is not None
    loaded = await session.get(User, user.id)
    assert loaded is not None and loaded.username == "dad"


# ── Filter ────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_filter_repo(session: AsyncSession) -> None:
    user = await _save_user(session)
    repo = FilterRepository(session)
    groups = [
        {
            "and_": [
                {"field": "turnover", "op": ">", "val": 3.0},
                {"field": "vol_ratio", "op": ">", "val": 3.0},
            ],
            "or_": [],
        }
    ]
    saved = await repo.save(Filter(user_id=user.id, name="早盘放量", groups_json=groups))
    assert saved.id is not None

    rows = await repo.list_by_user(user.id)
    assert len(rows) == 1
    assert rows[0].groups_json == groups

    fetched = await repo.get(saved.id)
    assert fetched is not None and fetched.name == "早盘放量"

    await repo.delete(saved.id)
    assert await repo.get(saved.id) is None


# ── Alert ─────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_alert_repo(session: AsyncSession) -> None:
    user = await _save_user(session)
    repo = AlertRepository(session)
    alert = Alert(
        user_id=user.id,
        name="每日9:35 早盘放量异动",
        filter_ref="preset:early_volume_spike",
        time="09:35",
        notify_app=True,
        notify_email=False,
    )
    saved = await repo.save(alert)
    assert saved.id is not None

    rows = await repo.list_by_user(user.id)
    assert len(rows) == 1
    assert rows[0].filter_ref == "preset:early_volume_spike"
    assert rows[0].enabled is True


# ── AlertResult ───────────────────────────────────────────


@pytest.mark.asyncio
async def test_alert_result_repo(session: AsyncSession) -> None:
    user = await _save_user(session)
    alert = await AlertRepository(session).save(
        Alert(user_id=user.id, name="a", filter_ref="preset:overbought", time="09:35")
    )
    repo = AlertResultRepository(session)
    for i in range(3):
        await repo.save(
            AlertResult(
                alert_id=alert.id,
                match_count=i + 1,
                top_codes_json=[{"code": "600519", "name": "贵州茅台", "change_pct": 2.1}],
            )
        )
    rows = await repo.list_by_alert(alert.id, limit=2)
    assert len(rows) == 2
    assert rows[0].match_count == 3  # 按执行时间倒序，最新在前


# ── DailyBar（时序）───────────────────────────────────────


@pytest.mark.asyncio
async def test_daily_bar_repo(session: AsyncSession) -> None:
    repo = DailyBarRepository(session)
    base = datetime(2026, 8, 25)
    bars = [
        DailyBar(code="600519", time=base, close=1400.0, volume=100),
        DailyBar(code="600519", time=datetime(2026, 8, 26), close=1420.0, volume=120),
        DailyBar(code="600519", time=datetime(2026, 8, 27), close=1430.0, volume=130),
    ]
    await repo.save_many(bars)

    latest2 = await repo.get_latest_bars("600519", days=2)
    assert len(latest2) == 2
    assert latest2[0].close == 1430.0  # 时间倒序最新在前

    # 整代码替换语义：重写同一天会覆盖，重跑幂等
    await repo.save_many(
        [DailyBar(code="600519", time=datetime(2026, 8, 27), close=1450.0, volume=140)]
    )
    remaining = await repo.get_latest_bars("600519", days=3)
    assert len(remaining) == 1
    assert remaining[0].close == 1450.0


# ── Setting ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_setting_repo(session: AsyncSession) -> None:
    user = await _save_user(session)
    repo = SettingRepository(session)
    assert await repo.get_by_user(user.id) is None

    await repo.save(Setting(user_id=user.id, font_size="xlarge", refresh_sec=3))
    loaded = await repo.get_by_user(user.id)
    assert loaded is not None
    assert loaded.font_size == "xlarge"
    assert loaded.refresh_sec == 3
