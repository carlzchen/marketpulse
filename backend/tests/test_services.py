"""阶段8 验证：Service 业务层（Market/Filter/Indicator/Alert/DailyUpdater）。"""

from __future__ import annotations

import datetime
from typing import Any

import pytest
from apscheduler.jobstores.memory import MemoryJobStore
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.cache import MarketCache
from app.core.contracts.provider import KlineBar, Quote
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.models import DailyBar, User
from app.filters.engine import create_filter_engine
from app.notifiers.ws_notifier import WSNotifier
from app.repositories.alert_repo import AlertRepository
from app.repositories.alert_result_repo import AlertResultRepository
from app.repositories.daily_bar_repo import DailyBarRepository
from app.repositories.filter_repo import FilterRepository
from app.services.alert_service import AlertService
from app.services.daily_updater import DailyUpdater
from app.services.filter_service import FilterService
from app.services.indicator_service import IndicatorService
from app.services.market_service import MarketService
from app.tasks.apscheduler_impl import APSchedulerTaskManager
from app.ws import ConnectionManager


def make_quote(**overrides: Any) -> Quote:
    base: dict[str, Any] = {
        "code": "600519",
        "name": "贵州茅台",
        "price": 1420.0,
        "change_pct": 2.15,
        "change_amt": 30.0,
        "turnover": 3.5,
        "vol_ratio": 4.0,
        "volume": 10000,
        "amount": 1.4e9,
        "amplitude": 3.0,
        "open": 1400.0,
        "high": 1430.0,
        "low": 1390.0,
        "prev_close": 1389.5,
        "updated_at": "2026-08-27T09:35:00+08:00",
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


class FakeProvider:
    """假数据源（不联网）：20 根上涨日线。"""

    name = "fake"

    def fetch_realtime_quotes(self) -> list[Quote]:
        return []

    def fetch_history_kline(
        self, code: str, period: str = "daily", days: int = 15
    ) -> list[KlineBar]:
        start = datetime.date(2026, 8, 1)
        bars: list[KlineBar] = []
        for i in range(days + 5):
            d = start + datetime.timedelta(days=i)
            close = 10.0 + i * 0.5
            bars.append(
                {
                    "code": code,
                    "date": d.strftime("%Y-%m-%d"),
                    "open": close - 0.1,
                    "high": close + 0.2,
                    "low": close - 0.2,
                    "close": close,
                    "volume": 1000 + i * 10,
                }
            )
        return bars

    def health_check(self) -> bool:
        return True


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


# ── MarketCache / MarketService ────────────────────────────


def test_market_cache_diff_only_changed() -> None:
    cache = MarketCache()
    q1 = make_quote(code="600001", price=10.0)
    q2 = make_quote(code="600002", price=20.0)
    changed = cache.update([q1, q2])
    assert len(changed) == 2 and cache.size() == 2

    # 仅修改 600001 的价格：diff 只包含该行
    q1_new = make_quote(code="600001", price=10.5)
    changed = cache.update([q1_new, make_quote(code="600002", price=20.0)])
    assert set(changed) == {"600001"}
    assert cache.get("600001")["price"] == 10.5
    assert cache.last_update() is not None


def test_market_service_sort_and_detail() -> None:
    cache = MarketCache()
    cache.update(
        [
            make_quote(code="600001", change_pct=1.0),
            make_quote(code="600002", change_pct=9.0),
            make_quote(code="600003", change_pct=5.0),
        ]
    )
    svc = MarketService(cache)
    top = svc.get_snapshot(sort_by="change_pct", desc=True)
    assert [q["code"] for q in top] == ["600002", "600003", "600001"]
    assert svc.get_detail("600001")["name"] == "贵州茅台"
    assert svc.get_detail("999999") is None
    with pytest.raises(ValueError, match="排序字段"):
        svc.get_snapshot(sort_by="secret")


# ── FilterService ─────────────────────────────────────────


@pytest.mark.asyncio
async def test_filter_service_preset_and_custom(session: AsyncSession) -> None:
    cache = MarketCache()
    cache.update(
        [
            make_quote(code="600001", turnover=5.0, vol_ratio=4.0),  # 命中早盘放量
            make_quote(code="600002", turnover=1.0, vol_ratio=1.0),  # 不命中
        ]
    )
    svc = FilterService(create_filter_engine(), FilterRepository(session), cache)

    presets = svc.get_presets()
    assert len(presets) >= 7

    hits = svc.run_filter(preset_id="early_volume_spike")
    assert [q["code"] for q in hits] == ["600001"]

    custom_hits = svc.run_filter(
        groups=[{"and_": [{"field": "price", "op": ">", "val": 1000}], "or_": []}]
    )
    assert len(custom_hits) == 2

    user = User(username="dad", password_hash="hash")
    session.add(user)
    await session.commit()
    saved = await svc.save_custom_filter(
        user.id, "我的方案", [{"and_": [{"field": "rsi", "op": ">", "val": 70}], "or_": []}]
    )
    assert saved.id is not None
    assert len(await svc.get_user_filters(user.id)) == 1
    await svc.delete_filter(saved.id)
    assert await svc.get_user_filters(user.id) == []


# ── IndicatorService ──────────────────────────────────────


@pytest.mark.asyncio
async def test_indicator_batch_rsi(session: AsyncSession) -> None:
    repo = DailyBarRepository(session)
    base = datetime.datetime(2026, 8, 26)
    await repo.save_many(
        [
            DailyBar(code="600519", time=base, close=1420.0, avg_gain=1.0, avg_loss=0.5),
            DailyBar(code="600520", time=base, close=10.0),  # 无种子
        ]
    )
    svc = IndicatorService(repo)
    quotes = [make_quote(code="600519", price=1430.0), make_quote(code="600520")]
    await svc.batch_update_rsi(quotes)

    rsi_map = {q["code"]: q["rsi"] for q in quotes}
    assert rsi_map["600519"] is not None
    assert abs(rsi_map["600519"] - 78.0) < 0.1  # 种子(1.0,0.5)+1430 → ~78
    assert rsi_map["600520"] is None  # 无种子 → None


@pytest.mark.asyncio
async def test_indicator_get_rsi(session: AsyncSession) -> None:
    repo = DailyBarRepository(session)
    base = datetime.datetime(2026, 8, 1)
    bars = [
        DailyBar(code="600519", time=base + datetime.timedelta(days=i), close=10.0 + i)
        for i in range(20)
    ]
    await repo.save_many(bars)
    svc = IndicatorService(repo)
    rsi = await svc.get_rsi("600519")
    assert rsi is not None
    assert await svc.get_rsi("000000") is None


# ── AlertService ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_alert_service_create_run_toggle_delete(session: AsyncSession) -> None:
    cache = MarketCache()
    cache.update(
        [
            make_quote(code="600001", turnover=5.0, vol_ratio=4.0),
            make_quote(code="600002", turnover=1.0, vol_ratio=1.0),
            make_quote(code="600003", turnover=6.0, vol_ratio=5.0),
        ]
    )
    manager = ConnectionManager()
    ws = FakeWebSocket()
    await manager.connect("1", ws)

    svc = AlertService(
        alert_repo=AlertRepository(session),
        alert_result_repo=AlertResultRepository(session),
        filter_repo=FilterRepository(session),
        engine=create_filter_engine(),
        market=cache,
        scheduler=APSchedulerTaskManager(jobstore=MemoryJobStore()),
        notifiers=[WSNotifier(manager)],
    )

    alert = await svc.create_alert(
        user_id=1,
        name="早盘放量",
        filter_ref="preset:early_volume_spike",
        time="09:35",
    )
    assert alert.id is not None
    assert f"alert_{alert.id}" in svc._scheduler.pending_jobs()  # 已注册调度

    result = await svc.run_alert_now(alert.id)
    assert result.match_count == 2  # 600001 / 600003 命中
    assert len(result.top_codes_json) == 2
    assert ws.sent and ws.sent[0]["title"] == "早盘放量"  # WS 通知已推送

    # 暂停 → 调度移除；恢复 → 调度恢复
    await svc.toggle_alert(alert.id, enabled=False)
    assert f"alert_{alert.id}" not in svc._scheduler.pending_jobs()
    await svc.toggle_alert(alert.id, enabled=True)
    assert f"alert_{alert.id}" in svc._scheduler.pending_jobs()

    await svc.delete_alert(alert.id)
    assert await svc.get_user_alerts(1) == []


@pytest.mark.asyncio
async def test_alert_default_seed_idempotent(session: AsyncSession) -> None:
    cache = MarketCache()
    svc = AlertService(
        alert_repo=AlertRepository(session),
        alert_result_repo=AlertResultRepository(session),
        filter_repo=FilterRepository(session),
        engine=create_filter_engine(),
        market=cache,
        scheduler=APSchedulerTaskManager(jobstore=MemoryJobStore()),
        notifiers=[],
    )
    first = await svc.ensure_default_alert(user_id=1)
    assert first is not None
    assert first.time == "09:35"
    assert first.filter_ref == "preset:early_volume_spike"
    second = await svc.ensure_default_alert(user_id=1)
    assert second is None  # 幂等


# ── DailyUpdater ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_daily_updater_writes_seeds(session: AsyncSession) -> None:
    repo = DailyBarRepository(session)
    updater = DailyUpdater(provider=FakeProvider(), daily_bars=repo, days=15)
    updated = await updater.run(["600519"])
    assert updated == 1

    seeds = await repo.get_latest_seeds()
    assert len(seeds) == 1
    seed = seeds[0]
    assert seed.code == "600519"
    assert seed.avg_gain is not None and seed.avg_loss is not None
    assert seed.rsi is not None and 0 <= seed.rsi <= 100

    # 重跑幂等（整代码替换）
    updated_again = await updater.run(["600519"])
    assert updated_again == 1
    assert len(await repo.get_latest_seeds()) == 1
