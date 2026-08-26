"""内置定时任务定义（④ 调度抽象层）：模块级函数，可被 APScheduler 序列化。

依赖经容器在调用时懒加载，避免 import 环。
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


async def scheduled_alert_job(alert_id: int) -> None:
    """定时提醒执行：经组合根取 AlertService。"""
    from app.container import build_app_context

    context = build_app_context()
    await context.alerts.run_alert(alert_id)


async def daily_kline_update_job() -> None:
    """盘后日线更新：基于当前快照股票池。"""
    from app.cache import market_cache
    from app.container import build_app_context

    codes = [q["code"] for q in market_cache.snapshot()]
    if not codes:
        logger.info("盘后日线：无股票池，跳过")
        return
    context = build_app_context()
    updated = await context.daily_updater.run(codes)
    logger.info("盘后日线更新完成: %d 只", updated)
