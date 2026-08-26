"""短信通知（占位）：阶段 B 接入阿里云/腾讯云短信网关。"""

from __future__ import annotations

import logging

from app.core.contracts.notifier import NotificationMessage

logger = logging.getLogger(__name__)


class SmsNotifier:
    """短信通知（占位实现，返回未配置）。"""

    name = "sms"

    async def send(self, user_id: str, message: NotificationMessage) -> bool:
        logger.info("[notifier] 短信占位（未配置网关）: title=%s", message["title"])
        return False

    async def health_check(self) -> bool:
        return False
