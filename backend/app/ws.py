"""WebSocket 连接管理与端点（AD §4.2 ⑦ 通知）。

ConnectionManager：维护 user_id → WebSocket 连接集合，
支持按用户推送（定时提醒结果）与全局广播（行情增量）。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


class ConnectionManager:
    """用户连接管理（单例使用，见模块底部 connection_manager）。"""

    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.setdefault(user_id, set()).add(websocket)
        logger.info("WebSocket 连接: user=%s (在线 %d)", user_id, len(self._connections))

    def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        conns = self._connections.get(user_id)
        if conns is None:
            return
        conns.discard(websocket)
        if not conns:
            self._connections.pop(user_id, None)
        logger.info("WebSocket 断开: user=%s", user_id)

    @property
    def online_users(self) -> list[str]:
        """当前在线用户列表。"""
        return list(self._connections)

    async def send_to_user(self, user_id: str, payload: dict[str, Any]) -> int:
        """向某用户的全部连接推送 JSON，返回成功数（自动清理失效连接）。"""
        sent = 0
        for ws in list(self._connections.get(user_id, ())):
            try:
                await ws.send_json(payload)
                sent += 1
            except Exception:
                self.disconnect(user_id, ws)
        return sent

    async def broadcast(self, payload: dict[str, Any]) -> int:
        """向所有在线用户广播，返回成功数。"""
        total = 0
        for user_id in list(self._connections):
            total += await self.send_to_user(user_id, payload)
        return total


connection_manager = ConnectionManager()


async def websocket_endpoint(websocket: WebSocket, user_id: str) -> None:
    """WS 端点 /ws/{user_id}：登记连接并维持，断开时清理。"""
    await connection_manager.connect(user_id, websocket)
    try:
        while True:
            # 当前不处理业务消息，仅维持连接（receive 阻塞直至断开）
            await websocket.receive_text()
    except WebSocketDisconnect:
        connection_manager.disconnect(user_id, websocket)
    except Exception:
        connection_manager.disconnect(user_id, websocket)
