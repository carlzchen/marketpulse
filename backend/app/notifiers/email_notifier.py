"""邮件通知（占位）：阶段 B 接入 SMTP（.env SMTP_* 配置项）。"""

from __future__ import annotations

import logging

from app.core.contracts.notifier import NotificationMessage

logger = logging.getLogger(__name__)


class EmailNotifier:
    """SMTP 邮件通知（占位实现，返回未配置）。"""

    name = "email"

    async def send(self, user_id: str, message: NotificationMessage) -> bool:
        logger.info("[notifier] 邮件占位（未配置 SMTP）: title=%s", message["title"])
        return False

    async def health_check(self) -> bool:
        return False
