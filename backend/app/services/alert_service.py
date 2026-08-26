"""定时提醒业务服务：任务 CRUD + 调度注册 + 到点执行推送。

- filter_ref 支持 preset:xxx / custom:{id}
- 调度经 TaskManager 契约注册（未来换 Celery 业务层不变）
- 通知经 Notifier 契约发送（MVP：应用内 WS）
"""

from __future__ import annotations

import logging
from typing import cast

from app.cache import MarketCache
from app.core.contracts.filter import FilterEngine, RuleGroup
from app.core.contracts.notifier import NotificationMessage, Notifier
from app.core.contracts.repository import (
    AlertRepository,
    AlertResultRepository,
    FilterRepository,
)
from app.core.contracts.scheduler import TaskManager
from app.db.models import Alert, AlertResult, Filter
from app.filters.presets import find_preset
from app.tasks.jobs import scheduled_alert_job

logger = logging.getLogger(__name__)

DEFAULT_ALERT_NAME = "每日9:35 早盘放量异动"
DEFAULT_ALERT_REF = "preset:early_volume_spike"
TOP_N = 10


def _job_id(alert_id: int) -> str:
    return f"alert_{alert_id}"


class AlertService:
    """提醒任务服务（构造注入全部依赖）。"""

    def __init__(
        self,
        alert_repo: AlertRepository[Alert],
        alert_result_repo: AlertResultRepository[AlertResult],
        filter_repo: FilterRepository[Filter],
        engine: FilterEngine,
        market: MarketCache,
        scheduler: TaskManager,
        notifiers: list[Notifier],
    ) -> None:
        self._alert_repo = alert_repo
        self._result_repo = alert_result_repo
        self._filter_repo = filter_repo
        self._engine = engine
        self._market = market
        self._scheduler = scheduler
        self._notifiers = notifiers

    # ── CRUD ─────────────────────────────────────────────
    async def create_alert(
        self,
        user_id: int,
        name: str,
        filter_ref: str,
        time: str,
        weekdays: list[int] | None = None,
        notify_app: bool = True,
        notify_email: bool = False,
    ) -> Alert:
        alert = await self._alert_repo.save(
            Alert(
                user_id=user_id,
                name=name,
                filter_ref=filter_ref,
                time=time,
                weekdays=weekdays or [1, 2, 3, 4, 5],
                notify_app=notify_app,
                notify_email=notify_email,
            )
        )
        self._register(alert)
        return alert

    async def get_user_alerts(self, user_id: int) -> list[Alert]:
        return await self._alert_repo.list_by_user(user_id)

    async def get_history(self, alert_id: int, limit: int = 30) -> list[AlertResult]:
        """某任务最近执行记录。"""
        return await self._result_repo.list_by_alert(alert_id, limit)

    async def toggle_alert(self, alert_id: int, enabled: bool) -> Alert:
        alert = await self._alert_repo.get(alert_id)
        if alert is None:
            raise KeyError(f"提醒任务不存在: {alert_id}")
        alert.enabled = enabled
        saved = await self._alert_repo.save(alert)
        self._register(saved)
        return saved

    async def delete_alert(self, alert_id: int) -> None:
        self._scheduler.unschedule(_job_id(alert_id))
        # 先删除执行历史（FK 约束），再删除任务本身
        results = await self._result_repo.list_by_alert(alert_id, limit=1000)
        for result in results:
            await self._result_repo.delete(result.id)
        await self._alert_repo.delete(alert_id)

    # ── 执行 ─────────────────────────────────────────────
    async def run_alert(self, alert_id: int) -> AlertResult:
        """到点执行：筛选 → 存结果 → 多通道通知。"""
        alert = await self._alert_repo.get(alert_id)
        if alert is None:
            raise KeyError(f"提醒任务不存在: {alert_id}")
        groups = await self._resolve_groups(alert)
        matched = self._engine.filter_batch(self._market.snapshot(), groups)
        top = [
            {"code": q["code"], "name": q["name"], "change_pct": q["change_pct"]}
            for q in matched[:TOP_N]
        ]
        result = await self._result_repo.save(
            AlertResult(
                alert_id=alert.id,
                match_count=len(matched),
                top_codes_json=top,
            )
        )
        message: NotificationMessage = {
            "title": alert.name,
            "body": f"共 {len(matched)} 只",
            "level": "info",
            "payload": {"alert_id": alert.id},
        }
        for notifier in self._notifiers:
            try:
                await notifier.send(str(alert.user_id), message)
            except Exception:
                logger.exception("通知发送失败: notifier=%s", getattr(notifier, "name", "?"))
        return result

    async def run_alert_now(self, alert_id: int) -> AlertResult:
        """立即执行一次（无视 enabled 状态）。"""
        return await self.run_alert(alert_id)

    # ── 启动装配 ─────────────────────────────────────────
    async def register_all(self) -> int:
        """启动时注册全部已启用任务（作业持久化保证重启恢复）。"""
        alerts = await self._alert_repo.list_all()
        for alert in alerts:
            self._register(alert)
        return len(alerts)

    async def ensure_default_alert(self, user_id: int) -> Alert | None:
        """预置默认定时任务（PRD UC-10）：每日9:35 早盘放量异动，幂等。"""
        existing = await self._alert_repo.list_by_user(user_id)
        if any(a.filter_ref == DEFAULT_ALERT_REF for a in existing):
            return None
        return await self.create_alert(
            user_id=user_id,
            name=DEFAULT_ALERT_NAME,
            filter_ref=DEFAULT_ALERT_REF,
            time="09:35",
        )

    # ── 内部实现 ─────────────────────────────────────────
    def _register(self, alert: Alert) -> None:
        job_id = _job_id(alert.id)
        self._scheduler.unschedule(job_id)
        if not alert.enabled:
            return
        # 模块级任务函数 + args：保证作业可被 JobStore 持久化序列化
        self._scheduler.schedule(
            job_id,
            self._to_cron(alert.time, alert.weekdays),
            scheduled_alert_job,
            (alert.id,),
        )

    async def _resolve_groups(self, alert: Alert) -> list[RuleGroup]:
        ref = alert.filter_ref
        if ref.startswith("preset:"):
            preset = find_preset(ref.removeprefix("preset:"))
            if preset is None:
                raise ValueError(f"预设方案不存在: {ref}")
            return cast(list[RuleGroup], preset["groups"])
        if ref.startswith("custom:"):
            filter_id = int(ref.removeprefix("custom:"))
            custom = await self._filter_repo.get(filter_id)
            if custom is None:
                raise ValueError(f"自定义方案不存在: {ref}")
            return cast(list[RuleGroup], custom.groups_json)
        raise ValueError(f"未知 filter_ref: {ref}")

    @staticmethod
    def _to_cron(time: str, weekdays: list[int]) -> str:
        """ "09:35" + [1..5] → "35 9 * * 1-5"（分 时 日 月 周）。"""
        hour, minute = time.split(":")
        dow = ",".join(str(d) for d in sorted(set(weekdays))) or "*"
        return f"{int(minute)} {int(hour)} * * {dow}"
