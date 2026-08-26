"""阶段6 验证：内存管道 + APScheduler 任务管理器（契约与生命周期）。"""

from __future__ import annotations

import asyncio

import pytest
from apscheduler.jobstores.memory import MemoryJobStore

from app.core.contracts.provider import Quote
from app.core.contracts.scheduler import TaskManager
from app.db.session import get_sync_database_url
from app.queue.memory_queue import InMemoryPipeline
from app.tasks.apscheduler_impl import APSchedulerTaskManager


def make_quote(code: str = "600519") -> Quote:
    return {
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
        "updated_at": "2026-08-27T09:35:00+08:00",
    }


def _make_manager() -> APSchedulerTaskManager:
    return APSchedulerTaskManager(jobstore=MemoryJobStore())


# ── 管道 ──────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_pipeline_publish_consume_in_order() -> None:
    pipe = InMemoryPipeline()
    await pipe.publish([make_quote("600001")])
    await pipe.publish([make_quote("600002")])
    iterator = pipe.consume()
    first = await anext(iterator)
    second = await anext(iterator)
    assert first[0]["code"] == "600001"
    assert second[0]["code"] == "600002"


# ── 同步 URL 转换（JobStore 依赖）──────────────────────────


def test_sync_url_conversion() -> None:
    url = get_sync_database_url()
    assert url.startswith("sqlite://")
    assert "+aiosqlite" not in url


# ── 任务管理器 ────────────────────────────────────────────


@pytest.mark.asyncio
async def test_manager_run_now_and_unschedule() -> None:
    calls: list[str] = []
    manager = _make_manager()
    assert isinstance(manager, TaskManager)  # 契约结构校验
    manager.start()
    try:
        # 远期 cron 不触发，仅用于验证注册/退订/手动触发
        manager.schedule("job_a", "0 0 0 1 1 *", lambda: calls.append("a"))
        assert manager.pending_jobs() == ["job_a"]

        manager.run_now("job_a")
        await asyncio.sleep(2.0)
        assert calls == ["a"], "run_now 应立即触发任务"

        manager.unschedule("job_a")
        assert manager.pending_jobs() == []
        with pytest.raises(KeyError):
            manager.run_now("job_a")
    finally:
        manager.shutdown()


@pytest.mark.asyncio
async def test_manager_cron_fires_repeatedly() -> None:
    calls: list[int] = []
    manager = _make_manager()
    manager.start()
    try:
        # 6 段 crontab（含秒）：每秒触发
        manager.schedule("every_sec", "* * * * * *", lambda: calls.append(1))
        await asyncio.sleep(3.0)
        assert len(calls) >= 1, "cron 任务应被周期触发"
    finally:
        manager.shutdown()


@pytest.mark.asyncio
async def test_manager_schedule_replace_existing() -> None:
    calls: list[str] = []
    manager = _make_manager()
    manager.start()
    try:
        manager.schedule("dup", "* * * * * *", lambda: calls.append("a"))
        manager.schedule("dup", "* * * * * *", lambda: calls.append("b"))  # 覆盖旧回调
        assert manager.pending_jobs().count("dup") == 1
        manager.run_now("dup")
        await asyncio.sleep(2.0)
        assert "b" in calls
        assert "a" not in calls, "replace_existing 应替换旧回调"
    finally:
        manager.shutdown()


@pytest.mark.asyncio
async def test_manager_async_callback_supported() -> None:
    calls: list[str] = []

    async def async_cb() -> None:
        calls.append("async")

    manager = _make_manager()
    manager.start()
    try:
        manager.schedule("async_job", "0 0 0 1 1 *", async_cb)
        manager.run_now("async_job")
        await asyncio.sleep(2.0)
        assert calls == ["async"]
    finally:
        manager.shutdown()
