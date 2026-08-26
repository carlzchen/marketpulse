"""阶段1 验证：六大抽象层契约（Protocol）可导入、可结构匹配。

核心断言：
- 契约可被符合结构的实现匹配（isinstance 通过）
- 缺少方法的实现被拒绝（反向用例）
- 数据结构（Quote/Condition/NotificationMessage）字段语义正确
"""

from __future__ import annotations

from typing import Any

from app.core.contracts.filter import Condition, FilterEngine, RuleGroup
from app.core.contracts.indicator import Indicator, IndicatorResult
from app.core.contracts.notifier import NotificationMessage, Notifier
from app.core.contracts.provider import DataProvider, KlineBar, Quote
from app.core.contracts.repository import BaseRepository, FilterRepository
from app.core.contracts.scheduler import TaskManager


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


def make_bar(**overrides: Any) -> KlineBar:
    base: dict[str, Any] = {
        "code": "600519",
        "date": "2026-08-26",
        "open": 1400.0,
        "high": 1430.0,
        "low": 1390.0,
        "close": 1420.0,
        "volume": 100000,
    }
    base.update(overrides)
    return KlineBar(**base)  # type: ignore[typeddict-item]


# ── 数据结构语义 ─────────────────────────────────────────────


def test_quote_required_fields() -> None:
    q = make_quote()
    assert q["code"] == "600519"
    assert q["turnover"] == 3.5
    assert q["vol_ratio"] == 4.0
    assert q["updated_at"].startswith("2026-08-27")


def test_condition_semantics() -> None:
    """前端传参 {"field":"turnover","op":">","val":3} 可结构化为 Condition。"""
    cond: Condition = {"field": "turnover", "op": ">", "val": 3}
    groups: list[RuleGroup] = [{"and_": [cond], "or_": []}]
    assert groups[0]["and_"][0]["op"] == ">"


def test_notification_message_semantics() -> None:
    msg: NotificationMessage = {
        "title": "早盘放量异动",
        "body": "共 23 只",
        "level": "info",
        "payload": {"alert_id": 1},
    }
    assert msg["payload"]["alert_id"] == 1


# ── ① 数据源契约 ────────────────────────────────────────────


def test_provider_protocol_structural_match() -> None:
    class MockProvider:
        name = "mock"

        def fetch_realtime_quotes(self) -> list[Quote]:
            return [make_quote()]

        def fetch_history_kline(
            self, code: str, period: str = "daily", days: int = 15
        ) -> list[KlineBar]:
            return [make_bar()]

        def health_check(self) -> bool:
            return True

    provider = MockProvider()
    assert isinstance(provider, DataProvider)
    assert provider.fetch_realtime_quotes()[0]["code"] == "600519"


def test_provider_protocol_rejects_missing_method() -> None:
    class BadProvider:
        name = "bad"

    assert not isinstance(BadProvider(), DataProvider)


# ── ② 指标契约 ──────────────────────────────────────────────


def test_indicator_protocol_structural_match() -> None:
    class MockRsi:
        name = "rsi"

        def calculate(
            self, bars: list[KlineBar], params: dict[str, Any] | None = None
        ) -> IndicatorResult:
            return {"value": 68.5, "seed": {}}

        def update_incremental(self, state: dict[str, Any], bar: KlineBar) -> IndicatorResult:
            return {"value": 69.0, "seed": {"avg_gain": 1.0, "avg_loss": 0.5}}

    indicator = MockRsi()
    assert isinstance(indicator, Indicator)
    result = indicator.calculate([make_bar()])
    assert result["value"] == 68.5


# ── ③ 筛选引擎契约 ──────────────────────────────────────────


def test_filter_engine_protocol_structural_match() -> None:
    class SimpleEngine:
        def evaluate(self, quote: Quote, groups: list[RuleGroup]) -> bool:
            return True

        def filter_batch(self, quotes: list[Quote], groups: list[RuleGroup]) -> list[Quote]:
            return list(quotes)

        def register_field(self, name: str, getter: Any) -> None:
            pass

    engine = SimpleEngine()
    assert isinstance(engine, FilterEngine)
    cond: Condition = {"field": "turnover", "op": ">", "val": 3}
    groups: list[RuleGroup] = [{"and_": [cond], "or_": []}]
    assert engine.evaluate(make_quote(), groups) is True


# ── ④ 调度契约 ──────────────────────────────────────────────


def test_task_manager_protocol_structural_match() -> None:
    class MockManager:
        def __init__(self) -> None:
            self._jobs: list[str] = []

        def schedule(self, task_id: str, cron_expr: str, callback: Any) -> None:
            self._jobs.append(task_id)

        def unschedule(self, task_id: str) -> None:
            self._jobs.remove(task_id)

        def run_now(self, task_id: str) -> None:
            pass

        def pending_jobs(self) -> list[str]:
            return self._jobs

    manager = MockManager()
    assert isinstance(manager, TaskManager)
    manager.schedule("alert_1", "0 35 9 * * mon-fri", lambda: None)
    assert manager.pending_jobs() == ["alert_1"]


# ── ⑤ 仓储契约 ──────────────────────────────────────────────


def test_repository_protocol_structural_match() -> None:
    class DictFilterRepo:
        def __init__(self) -> None:
            self._store: dict[int, str] = {}

        def get(self, id: int) -> str | None:
            return self._store.get(id)

        def list_all(self) -> list[str]:
            return list(self._store.values())

        def save(self, entity: str) -> str:
            self._store[len(self._store) + 1] = entity
            return entity

        def delete(self, id: int) -> None:
            self._store.pop(id, None)

        def list_by_user(self, user_id: int) -> list[str]:
            return list(self._store.values())

    repo = DictFilterRepo()
    assert isinstance(repo, BaseRepository)
    assert isinstance(repo, FilterRepository)
    repo.save("方案A")
    assert repo.list_by_user(1) == ["方案A"]


# ── ⑥ 通知契约 ──────────────────────────────────────────────


def test_notifier_protocol_structural_match() -> None:
    class MockNotifier:
        def send(self, user_id: str, message: NotificationMessage) -> bool:
            return True

        def health_check(self) -> bool:
            return True

    notifier = MockNotifier()
    assert isinstance(notifier, Notifier)
    msg: NotificationMessage = {
        "title": "测试",
        "body": "hello",
        "level": "info",
        "payload": {},
    }
    assert notifier.send("dad", msg) is True
