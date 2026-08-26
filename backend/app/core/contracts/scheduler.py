"""④ 调度抽象层：任务管理器契约。

当前实现 APScheduler，未来替换为 Celery Beat / Airflow 时业务层不变（AC-8）。
任务回调必须为**模块级函数**（配合 args），以便作业持久化时可序列化。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Protocol, runtime_checkable

# 任务函数：模块级、可序列化；支持同步函数与协程函数
JobFunc = Callable[..., Awaitable[None] | None]


@runtime_checkable
class TaskManager(Protocol):
    """任务调度契约：cron 表达式粒度。"""

    def schedule(
        self,
        task_id: str,
        cron_expr: str,
        func: JobFunc,
        args: tuple[Any, ...] = (),
    ) -> None:
        """注册定时任务（重复注册以 replace 语义覆盖）。"""

    def unschedule(self, task_id: str) -> None:
        """移除定时任务。"""

    def run_now(self, task_id: str) -> None:
        """立即触发一次任务。"""

    def pending_jobs(self) -> list[str]:
        """返回所有已注册任务 id。"""
