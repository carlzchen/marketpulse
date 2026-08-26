"""⑥ 通知抽象层：消息推送契约。

当前实现 WebSocket 应用内横幅；未来可插拔邮件/短信/飞书/微信（AC-8）。
"""

from __future__ import annotations

from typing import Any, Protocol, TypedDict, runtime_checkable


class NotificationMessage(TypedDict):
    """统一通知消息。"""

    title: str
    body: str
    level: str  # info | warning
    payload: dict[str, Any]  # 如 {"alert_id": 1, "top": [...]}


@runtime_checkable
class Notifier(Protocol):
    """通知器契约（异步）。"""

    async def send(self, user_id: str, message: NotificationMessage) -> bool:
        """发送通知，返回是否成功。"""

    async def health_check(self) -> bool:
        """通知通道连通性检查。"""
