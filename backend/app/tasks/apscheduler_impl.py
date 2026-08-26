"""APScheduler 实现（④ 调度抽象层实现，AD §3.4）。

- AsyncIOScheduler + SQLAlchemyJobStore：作业持久化，崩溃/重启自动恢复
- misfire_grace_time=300：错过触发时间 5 分钟内补执行
- 未来替换 Celery Beat / Airflow 时业务层不变（AC-8）
"""

from __future__ import annotations

import logging
from typing import Any

from apscheduler.jobstores.base import JobLookupError  # type: ignore[import-untyped]
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore  # type: ignore[import-untyped]
from apscheduler.schedulers.asyncio import AsyncIOScheduler  # type: ignore[import-untyped]
from apscheduler.triggers.cron import CronTrigger  # type: ignore[import-untyped]

from app.core.contracts.scheduler import JobFunc
from app.db.session import get_sync_database_url

logger = logging.getLogger(__name__)

MISFIRE_GRACE_SECONDS = 300
TZ = "Asia/Shanghai"


def _build_trigger(cron_expr: str) -> CronTrigger:
    """解析 cron 表达式：支持 5 段（分粒度）与 6 段（含秒）。"""
    fields = cron_expr.split()
    if len(fields) == 5:
        return CronTrigger.from_crontab(cron_expr)
    if len(fields) == 6:
        second, minute, hour, day, month, dow = fields
        return CronTrigger(
            second=second,
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=dow,
        )
    raise ValueError(f"cron 表达式应为 5 或 6 段: {cron_expr!r}")


class APSchedulerTaskManager:
    """基于 APScheduler 的任务管理器（实现 TaskManager 契约）。"""

    def __init__(self, jobstore: Any | None = None, jobstore_url: str | None = None) -> None:
        store = (
            jobstore
            if jobstore is not None
            else SQLAlchemyJobStore(url=jobstore_url or get_sync_database_url())
        )
        self._scheduler = AsyncIOScheduler(jobstores={"default": store}, timezone=TZ)
        # 内存登记 task_id → (func, args)，供 run_now 复用（不依赖作业序列化）
        self._jobs: dict[str, tuple[JobFunc, tuple[Any, ...]]] = {}

    # ── 生命周期 ─────────────────────────────────────────
    @property
    def is_running(self) -> bool:
        return bool(self._scheduler.running)

    def start(self) -> None:
        if not self._scheduler.running:
            self._scheduler.start()
            logger.info("任务调度器已启动")

    def shutdown(self) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("任务调度器已停止")

    # ── TaskManager 契约 ─────────────────────────────────
    def schedule(
        self,
        task_id: str,
        cron_expr: str,
        func: JobFunc,
        args: tuple[Any, ...] = (),
    ) -> None:
        self._jobs[task_id] = (func, args)
        self._scheduler.add_job(
            func,
            args=args,
            trigger=_build_trigger(cron_expr),
            id=task_id,
            replace_existing=True,
            misfire_grace_time=MISFIRE_GRACE_SECONDS,
            coalesce=True,
        )

    def unschedule(self, task_id: str) -> None:
        self._jobs.pop(task_id, None)
        try:
            self._scheduler.remove_job(task_id)
        except JobLookupError:
            logger.debug("任务 %s 不存在，忽略移除", task_id)

    def run_now(self, task_id: str) -> None:
        job = self._jobs.get(task_id)
        if job is None:
            raise KeyError(f"任务未注册: {task_id}")
        func, args = job
        self._scheduler.add_job(
            func,
            args=args,
            trigger="date",
            id=f"run_now_{task_id}",
            replace_existing=True,
            misfire_grace_time=MISFIRE_GRACE_SECONDS,
        )

    def pending_jobs(self) -> list[str]:
        return [job.id for job in self._scheduler.get_jobs()]
