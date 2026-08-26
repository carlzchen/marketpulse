"""内置定时任务定义（④ 调度抽象层）。

真实业务逻辑在阶段8（AlertService）/阶段9（DailyUpdater）接入；
此处提供稳定签名与日志占位。
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


async def scheduled_alert_job(alert_id: int) -> None:
    """定时提醒执行任务（阶段8 接入 AlertService.run_alert）。"""
    logger.info("[job] 定时提醒触发 alert_id=%s", alert_id)


async def daily_kline_update_job() -> None:
    """盘后 15:30 日线 + RSI 种子更新（阶段9 接入 DailyUpdater）。"""
    logger.info("[job] 盘后日线更新触发")
