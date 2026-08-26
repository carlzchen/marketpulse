"""启动默认数据：管理员用户 + 预置默认定时提醒（PRD UC-10，幂等）。"""

from __future__ import annotations

import logging

from sqlalchemy import select

from app.config import get_settings
from app.container import AppContext
from app.db.models import User
from app.security import hash_password

logger = logging.getLogger(__name__)


async def bootstrap_defaults(ctx: AppContext) -> None:
    """确保管理员用户存在，并为该用户预置"每日9:35 早盘放量异动"任务。"""
    settings = get_settings()

    result = await ctx.session.execute(select(User).where(User.username == settings.admin_username))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            username=settings.admin_username,
            password_hash=hash_password(settings.admin_password),
        )
        ctx.session.add(user)
        await ctx.session.commit()
        await ctx.session.refresh(user)
        logger.info("已创建管理员用户: %s", settings.admin_username)

    alert = await ctx.alerts.ensure_default_alert(user.id)
    if alert is not None:
        logger.info("已预置默认定时提醒: %s", alert.name)
