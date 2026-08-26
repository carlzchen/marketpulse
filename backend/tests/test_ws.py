"""阶段7 验证：ConnectionManager / WSNotifier / 通知工厂 / WS 端点。"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.contracts.notifier import NotificationMessage
from app.main import app
from app.notifiers.factory import get_notifiers
from app.notifiers.ws_notifier import WSNotifier
from app.ws import ConnectionManager, connection_manager


class FakeWebSocket:
    """模拟 Starlette WebSocket（无需真实 ASGI/事件循环）。"""

    def __init__(self) -> None:
        self.accepted = False
        self.sent: list[dict[str, Any]] = []
        self.closed = False

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, payload: dict[str, Any]) -> None:
        self.sent.append(payload)

    async def close(self) -> None:
        self.closed = True


def make_message(**overrides: Any) -> NotificationMessage:
    msg: NotificationMessage = {
        "title": "早盘放量异动",
        "body": "共 23 只",
        "level": "info",
        "payload": {"alert_id": 1},
    }
    msg.update(overrides)  # type: ignore[typeddict-item]
    return msg


# ── ConnectionManager ─────────────────────────────────────


@pytest.mark.asyncio
async def test_connect_send_disconnect() -> None:
    manager = ConnectionManager()
    ws = FakeWebSocket()
    await manager.connect("dad", ws)
    assert manager.online_users == ["dad"]

    sent = await manager.send_to_user("dad", {"type": "alert_result"})
    assert sent == 1
    assert ws.sent == [{"type": "alert_result"}]

    manager.disconnect("dad", ws)
    assert manager.online_users == []


@pytest.mark.asyncio
async def test_send_to_offline_user_returns_zero() -> None:
    manager = ConnectionManager()
    assert await manager.send_to_user("nobody", {"type": "x"}) == 0


@pytest.mark.asyncio
async def test_broadcast_all_users() -> None:
    manager = ConnectionManager()
    ws1, ws2 = FakeWebSocket(), FakeWebSocket()
    await manager.connect("dad", ws1)
    await manager.connect("mom", ws2)
    assert await manager.broadcast({"type": "quote_update"}) == 2


# ── WSNotifier ────────────────────────────────────────────


@pytest.mark.asyncio
async def test_ws_notifier_online_delivery() -> None:
    manager = ConnectionManager()
    ws = FakeWebSocket()
    await manager.connect("dad", ws)
    notifier = WSNotifier(manager)
    ok = await notifier.send("dad", make_message())
    assert ok is True
    assert ws.sent[0]["title"] == "早盘放量异动"


@pytest.mark.asyncio
async def test_ws_notifier_offline_returns_false() -> None:
    notifier = WSNotifier(ConnectionManager())
    assert await notifier.send("dad", make_message()) is False


# ── 通知工厂（AC-8：按配置装配）────────────────────────────


def test_notifier_factory_includes_ws() -> None:
    get_notifiers.cache_clear()
    notifiers = get_notifiers()
    assert any(isinstance(n, WSNotifier) for n in notifiers)


# ── WS 端点端到端（TestClient）─────────────────────────────


def test_ws_endpoint_lifecycle() -> None:
    with TestClient(app) as client:
        with client.websocket_connect("/ws/dad") as _ws:
            assert "dad" in connection_manager.online_users
        assert "dad" not in connection_manager.online_users


def test_ws_endpoint_multi_user() -> None:
    with (
        TestClient(app) as client,
        client.websocket_connect("/ws/dad") as _a,
        client.websocket_connect("/ws/dad") as _b,
    ):
        assert connection_manager.online_users.count("dad") == 1  # 同用户集合
