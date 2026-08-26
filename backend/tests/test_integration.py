"""阶段13 集成测试：完整用户旅程 + 架构验收（AC-1~AC-9）。

场景串联（一次登录贯穿全流程）：
登录 → 首屏行情(AC-1) → 预置筛选(AC-2) → 自定义方案(AC-2) →
定时提醒与实时 WS 推送(AC-3) → 历史记录(AC-3) → 字号设置(AC-4) →
数据源配置切换(AC-5)。
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.cache import market_cache
from app.main import app
from app.providers.ashare_provider import AshareProvider
from app.providers.factory import get_provider
from app.security import verify_token

ADMIN = {"username": "dad", "password": "dev-only-change-me"}


def make_quote(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "code": "600519",
        "name": "贵州茅台",
        "price": 1420.0,
        "change_pct": 2.15,
        "change_amt": 30.0,
        "turnover": 3.5,
        "vol_ratio": 4.0,
        "volume": 10000,
        "amount": 1.4e9,
        "amplitude": 3.0,
        "open": 1400.0,
        "high": 1430.0,
        "low": 1390.0,
        "prev_close": 1389.5,
        "updated_at": "2026-08-27T10:00:00+08:00",
    }
    base.update(overrides)
    return base


@pytest.fixture(scope="module", autouse=True)
def _no_network() -> None:
    """避免健康检查触发真实网络（沙箱无外网）。"""
    provider = get_provider()
    provider.health_check = lambda: True  # type: ignore[method-assign]
    market_cache.clear()


@pytest.fixture(autouse=True)
def _clean_cache() -> None:
    market_cache.clear()
    yield
    market_cache.clear()


@pytest.fixture(scope="module")
def client() -> TestClient:
    """启动完整应用（lifespan：建表/装配/预置默认提醒/行情任务）。"""
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def token(client: TestClient) -> str:
    resp = client.post("/api/v1/auth/login", json=ADMIN)
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


@pytest.fixture(scope="module")
def uid(token: str) -> int:
    decoded = verify_token(token)
    assert decoded is not None
    return decoded


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# ── AC-1~AC-4：完整用户旅程 ───────────────────────────────


def test_full_user_journey(client: TestClient, token: str, uid: int) -> None:
    """一次登录串起：行情→筛选→提醒→WS 推送→历史→设置。"""
    headers = auth_header(token)

    # ① 首屏行情（AC-1）：注入 3 只，2 只满足"早盘放量异动"
    market_cache.update(
        [
            make_quote(code="600001", change_pct=3.2, turnover=4.0, vol_ratio=4.5),
            make_quote(code="600002", change_pct=-1.0, turnover=1.0, vol_ratio=1.0),
            make_quote(code="600003", change_pct=5.0, turnover=6.0, vol_ratio=3.5),
        ]
    )
    page = client.get("/api/v1/quotes", params={"sort_by": "change_pct", "desc": "true"})
    assert page.status_code == 200
    body = page.json()
    assert body["total"] == 3
    # 排序（AC-1：首屏可见全部 A 股并按涨幅排序）
    assert [q["code"] for q in body["items"]] == ["600003", "600001", "600002"]

    refresh = client.get("/api/v1/market/refresh").json()
    assert refresh["size"] == 3 and refresh["updated_at"] is not None

    # ② 预置方案（AC-2 + 父亲核心需求：9:35 换手率>3% 且 量比>3）
    presets = client.get("/api/v1/filters/presets").json()
    assert any(p["id"] == "early_volume_spike" for p in presets)
    run = client.post("/api/v1/filters/run", json={"preset_id": "early_volume_spike"})
    assert run.status_code == 200
    assert run.json()["total"] == 2
    assert {q["code"] for q in run.json()["items"]} == {"600001", "600003"}

    # ③ 自定义方案（AC-2：≥3 条件 AND + OR 组合，持久化）
    groups = [
        {
            "and_": [
                {"field": "turnover", "op": ">", "val": 3},
                {"field": "vol_ratio", "op": ">", "val": 3},
                {"field": "change_pct", "op": ">", "val": 2},
            ],
            "or_": [],
        }
    ]
    created = client.post(
        "/api/v1/filters/custom",
        json={"name": "我的放量组合", "groups": groups},
        headers=headers,
    )
    assert created.status_code == 201
    custom_id = created.json()["id"]
    saved = client.get("/api/v1/filters/custom", headers=headers).json()
    assert any(f["id"] == custom_id for f in saved)
    # 自定义方案走同一套执行引擎（AC-7）
    custom_run = client.post("/api/v1/filters/run", json={"groups": groups}).json()
    assert custom_run["total"] == 2

    # ④ 定时提醒（AC-3）：创建 → 立即执行 → WS 实时推送 → 历史
    created_alert = client.post(
        "/api/v1/alerts",
        json={
            "name": "我的提醒",
            "filter_ref": f"custom:{custom_id}",
            "time": "09:35",
            "weekdays": [1, 2, 3, 4, 5],
        },
        headers=headers,
    )
    assert created_alert.status_code == 201
    alert_id = created_alert.json()["id"]

    # 预置默认提醒已自动创建（AC-3：零配置开箱即用）
    alerts = client.get("/api/v1/alerts", headers=headers).json()
    assert any(a["filter_ref"] == "preset:early_volume_spike" for a in alerts)
    assert any(a["name"] == "每日9:35 早盘放量异动" for a in alerts)

    # ⑤ WS 实时推送：连接后立即执行，客户端应收到 alert_result
    with client.websocket_connect(f"/ws/{uid}") as ws:
        resp = client.post(f"/api/v1/alerts/{alert_id}/run", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["match_count"] == 2
        msg = ws.receive_json()
        assert msg["type"] == "alert_result"
        assert msg["title"] == "我的提醒"

    # ⑥ 历史记录（AC-3）
    history = client.get(f"/api/v1/alerts/{alert_id}/history", headers=headers).json()
    assert len(history["items"]) == 1
    assert history["items"][0]["match_count"] == 2

    # ⑦ 暂停 / 恢复（AC-3）
    off = client.put(
        f"/api/v1/alerts/{alert_id}/toggle",
        json={"enabled": False},
        headers=headers,
    ).json()
    assert off["enabled"] is False
    on = client.put(
        f"/api/v1/alerts/{alert_id}/toggle",
        json={"enabled": True},
        headers=headers,
    ).json()
    assert on["enabled"] is True

    # ⑧ 三档字号设置持久化（AC-4）
    updated = client.put(
        "/api/v1/settings",
        json={"font_size": "xlarge", "refresh_sec": 3},
        headers=headers,
    ).json()
    assert updated["font_size"] == "xlarge"
    again = client.get("/api/v1/settings", headers=headers).json()
    assert again["font_size"] == "xlarge"
    assert again["refresh_sec"] == 3

    # ⑨ 清理（提醒 + 自定义方案）
    assert client.delete(f"/api/v1/alerts/{alert_id}", headers=headers).status_code == 204
    assert client.delete(f"/api/v1/filters/custom/{custom_id}", headers=headers).status_code == 204


# ── AC-5：仅配置切换数据源，业务零改动 ────────────────────


def test_ac5_switch_provider_by_config(monkeypatch: pytest.MonkeyPatch) -> None:
    """DATA_PROVIDER=ashare 时，工厂返回 AshareProvider（不碰业务代码）。"""
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "data_provider", "ashare")
    get_provider.cache_clear()
    try:
        assert isinstance(get_provider(), AshareProvider)
    finally:
        get_provider.cache_clear()
