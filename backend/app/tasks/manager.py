"""④ 调度抽象层门面：全局装配与生命周期管理（组合根）。"""

from __future__ import annotations

from app.core.contracts.scheduler import TaskManager
from app.tasks.apscheduler_impl import APSchedulerTaskManager

_scheduler: TaskManager | None = None


def get_task_manager() -> TaskManager:
    """返回全局任务管理器单例（业务层只依赖 TaskManager 契约）。"""
    global _scheduler
    if _scheduler is None:
        _scheduler = APSchedulerTaskManager()
    return _scheduler


def start_scheduler() -> None:
    """应用启动时调用。"""
    manager = get_task_manager()
    if isinstance(manager, APSchedulerTaskManager):
        manager.start()


def shutdown_scheduler() -> None:
    """应用退出时调用。"""
    manager = get_task_manager()
    if isinstance(manager, APSchedulerTaskManager):
        manager.shutdown()
