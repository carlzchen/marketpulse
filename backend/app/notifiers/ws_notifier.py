"""WebSocket 应用内通知器（⑥ 通知抽象层实现）。

MVP 通道：应用内横幅（WS 推送）。业务层只依赖 Notifier 契约。
"""

from __future__ import annotations

import logging

from app.core.contracts.notifier import NotificationMessage
from app.ws import ConnectionManager, connection_manager

logger = logging.getLogger(__name__)


class WSNotifier:
    """基于 WebSocket 的应用内通知。"""

    name = "ws"

    def __init__(self, manager: ConnectionManager | None = None) -> None:
        self._manager = manager if manager is not None else connection_manager

    async def send(self, user_id: str, message: NotificationMessage) -> bool:
        payload = dict(message)
        payload["type"] = "alert_result"  # 客户端据此与 quote_update 区分
        sent = await self._manager.send_to_user(user_id, payload)
        if sent == 0:
            logger.info("WS 通知未送达（用户离线）: user=%s title=%s", user_id, message["title"])
        return sent > 0

    async def health_check(self) -> bool:
        # WS 通道随服务进程常驻，视为健康
        return True
