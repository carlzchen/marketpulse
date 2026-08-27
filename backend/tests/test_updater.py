"""阶段9 验证：交易时段判断 + 行情后台任务（生产/消费/广播/容错）。"""

from __future__ import annotations

import asyncio
import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.cache import MarketCache
from app.core.contracts.provider import Quote
from app.db import models  # noqa: F401
from app.db.base import Base
from app.providers.errors import ProviderError
from app.queue.memory_queue import InMemoryPipeline
from app.repositories.daily_bar_repo import DailyBarRepository
from app.services.indicator_service import IndicatorService
from app.services.updater import MarketUpdater, is_trading_time
from app.ws import ConnectionManager

TZ = ZoneInfo("Asia/Shanghai")


def make_quote(code: str = "600519", **overrides: Any) -> Quote:
    base: dict[str, Any] = {
        "code": code,
        "name": "测试",
        "price": 10.0,
        "change_pct": 1.0,
        "change_amt": 0.1,
        "turnover": 2.0,
        "vol_ratio": 1.5,
        "volume": 100,
        "amount": 1000.0,
        "amplitude": 2.0,
        "open": 9.9,
        "high": 10.1,
        "low": 9.8,
        "prev_close": 9.9,
        "updated_at": "2026-08-27T10:00:00+08:00",
    }
    base.update(overrides)
    return Quote(**base)  # type: ignore[typeddict-item]


class FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def accept(self) -> None:
        pass

    async def send_json(self, payload: dict[str, Any]) -> None:
        self.sent.append(payload)

    async def close(self) -> None:
        pass


class OkProvider:
    name = "ok"

    def fetch_realtime_quotes(self) -> list[Quote]:
        return [make_quote("600001"), make_quote("600002")]

    def fetch_history_kline(self, code: str, period: str = "daily", days: int = 15) -> list:
        return []

    def health_check(self) -> bool:
        return True


class FailProvider:
    name = "fail"

    def fetch_realtime_quotes(self) -> list[Quote]:
        raise ProviderError("模拟网络故障")

    def fetch_history_kline(self, code: str, period: str = "daily", days: int = 15) -> list:
        return []

    def health_check(self) -> bool:
        return False


def _dt(hour: int, minute: int, weekday: int = 0) -> datetime.datetime:
    """构造指定周几/时刻的 Shanghai 时间（2026-08-24 为周一）。"""
    day = datetime.date(2026, 8, 24) + datetime.timedelta(days=weekday)
    return datetime.datetime(day.year, day.month, day.day, hour, minute, tzinfo=TZ)


# ── 交易时段判断 ──────────────────────────────────────────


def test_trading_time_sessions() -> None:
    assert is_trading_time(_dt(10, 0)) is True
    assert is_trading_time(_dt(9, 29)) is False  # 开盘前
    assert is_trading_time(_dt(9, 30)) is True  # 开盘瞬间
    assert is_trading_time(_dt(11, 35)) is False  # 午休
    assert is_trading_time(_dt(13, 30)) is True
    assert is_trading_time(_dt(15, 0)) is True  # 收盘瞬间
    assert is_trading_time(_dt(15, 1)) is False


def test_trading_time_weekends() -> None:
    assert is_trading_time(_dt(10, 0, weekday=5)) is False  # 周六
    assert is_trading_time(_dt(10, 0, weekday=6)) is False  # 周日


# ── 后台任务 ──────────────────────────────────────────────


@pytest.fixture
async def session() -> AsyncSession:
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


@pytest.mark.asyncio
async def test_updater_pipeline_to_broadcast(session: AsyncSession) -> None:
    cache = MarketCache()
    hub = ConnectionManager()
    ws = FakeWebSocket()
    await hub.connect("dad", ws)

    updater = MarketUpdater(
        provider=OkProvider(),
        pipeline=InMemoryPipeline(),
        indicators=IndicatorService(DailyBarRepository(session)),
        cache=cache,
        hub=hub,
        interval=0.01,
        trading_check=lambda: True,
    )
    await updater.start()
    try:
        await asyncio.sleep(0.3)
    finally:
        await updater.stop()

    assert cache.size() == 2
    assert any(m["type"] == "quote_update" for m in ws.sent)
    assert cache.last_update() is not None


@pytest.mark.asyncio
async def test_updater_tolerates_provider_failure(session: AsyncSession) -> None:
    """数据源故障时任务不崩溃、无脏数据（Provider 侧自行退避）。"""
    cache = MarketCache()
    updater = MarketUpdater(
        provider=FailProvider(),
        pipeline=InMemoryPipeline(),
        indicators=IndicatorService(DailyBarRepository(session)),
        cache=cache,
        hub=ConnectionManager(),
        interval=0.01,
        trading_check=lambda: True,
    )
    await updater.start()
    try:
        await asyncio.sleep(0.2)
    finally:
        await updater.stop()
    assert cache.size() == 0
    assert cache.last_update() is None


@pytest.mark.asyncio
async def test_updater_fetches_once_outside_trading_hours(session: AsyncSession) -> None:
    """非交易时段：仅首次拉取一次（盘后/盘前展示收盘快照），之后不再轮询。"""
    cache = MarketCache()
    updater = MarketUpdater(
        provider=OkProvider(),
        pipeline=InMemoryPipeline(),
        indicators=IndicatorService(DailyBarRepository(session)),
        cache=cache,
        hub=ConnectionManager(),
        interval=0.01,
        trading_check=lambda: False,
    )
    await updater.start()
    try:
        await asyncio.sleep(0.2)
    finally:
        await updater.stop()
    assert cache.size() == 2  # 首次快照已加载（两只测试股票）
