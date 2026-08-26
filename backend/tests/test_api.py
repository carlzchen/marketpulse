"""阶段10 验证：REST API 端到端（含登录鉴权 / 行情 / 筛选 / 提醒 / 设置）。"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.cache import market_cache
from app.main import app
from app.providers.factory import get_provider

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
def _app() -> None:
    """避免健康检查触发真实网络。"""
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
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def token(client: TestClient) -> str:
    resp = client.post("/api/v1/auth/login", json=ADMIN)
    assert resp.status_code == 200, resp.text
    return resp.json()["token"]


def auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# ── 系统与鉴权 ────────────────────────────────────────────


def test_health(client: TestClient) -> None:
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["provider"] == "akshare"
    assert body["provider_ok"] is True
    assert body["quotes_count"] == 0


def test_login_wrong_password(client: TestClient) -> None:
    resp = client.post("/api/v1/auth/login", json={"username": "dad", "password": "wrong"})
    assert resp.status_code == 401


def test_protected_requires_token(client: TestClient) -> None:
    assert client.get("/api/v1/alerts").status_code == 401
    assert client.get("/api/v1/filters/custom").status_code == 401
    assert client.get("/api/v1/settings").status_code == 401


# ── 行情 ──────────────────────────────────────────────────


def test_quotes_pagination_and_sort(client: TestClient) -> None:
    market_cache.update(
        [
            make_quote(code="600001", change_pct=1.0),
            make_quote(code="600002", change_pct=9.0),
            make_quote(code="600003", change_pct=5.0),
        ]
    )
    resp = client.get("/api/v1/quotes", params={"sort_by": "change_pct", "desc": "true"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert [q["code"] for q in body["items"]] == ["600002", "600003", "600001"]

    # 分页
    page = client.get(
        "/api/v1/quotes", params={"sort_by": "code", "page": 2, "page_size": 2}
    ).json()
    assert page["total"] == 3
    assert len(page["items"]) == 1

    # 非法排序字段
    assert client.get("/api/v1/quotes", params={"sort_by": "secret"}).status_code == 400


def test_quote_detail(client: TestClient) -> None:
    market_cache.update([make_quote(code="600519")])
    resp = client.get("/api/v1/quotes/600519")
    assert resp.status_code == 200
    assert resp.json()["name"] == "贵州茅台"
    assert client.get("/api/v1/quotes/999999").status_code == 404


def test_market_refresh(client: TestClient) -> None:
    market_cache.update([make_quote(code="600001")])
    body = client.get("/api/v1/market/refresh").json()
    assert body["size"] == 1
    assert body["updated_at"] is not None


# ── 筛选 ──────────────────────────────────────────────────


def test_presets(client: TestClient) -> None:
    presets = client.get("/api/v1/filters/presets").json()
    assert len(presets) >= 7


def test_run_preset_filter(client: TestClient) -> None:
    market_cache.update(
        [
            make_quote(code="600001", turnover=5.0, vol_ratio=4.0),  # 命中
            make_quote(code="600002", turnover=1.0, vol_ratio=1.0),  # 不命中
            make_quote(code="600003", turnover=6.0, vol_ratio=5.0),  # 命中
        ]
    )
    resp = client.post("/api/v1/filters/run", json={"preset_id": "early_volume_spike"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert {q["code"] for q in body["items"]} == {"600001", "600003"}


def test_custom_filters_crud(client: TestClient, token: str) -> None:
    headers = auth_header(token)
    groups = [{"and_": [{"field": "rsi", "op": ">", "val": 70}], "or_": []}]
    created = client.post(
        "/api/v1/filters/custom", json={"name": "我的方案", "groups": groups}, headers=headers
    )
    assert created.status_code == 201
    filter_id = created.json()["id"]

    rows = client.get("/api/v1/filters/custom", headers=headers).json()
    assert any(r["id"] == filter_id for r in rows)

    assert client.delete(f"/api/v1/filters/custom/{filter_id}", headers=headers).status_code == 204
    rows = client.get("/api/v1/filters/custom", headers=headers).json()
    assert all(r["id"] != filter_id for r in rows)


# ── 提醒 ──────────────────────────────────────────────────


def test_alerts_lifecycle(client: TestClient, token: str) -> None:
    headers = auth_header(token)
    market_cache.update(
        [
            make_quote(code="600001", turnover=5.0, vol_ratio=4.0),
            make_quote(code="600002", turnover=1.0, vol_ratio=1.0),
        ]
    )
    created = client.post(
        "/api/v1/alerts",
        json={
            "name": "早盘放量",
            "filter_ref": "preset:early_volume_spike",
            "time": "09:35",
        },
        headers=headers,
    )
    assert created.status_code == 201
    alert_id = created.json()["id"]

    # 列表含预置默认任务 + 新建
    rows = client.get("/api/v1/alerts", headers=headers).json()
    assert len(rows) >= 2
    assert any(r["id"] == alert_id for r in rows)

    # 立即执行：命中 600001
    run = client.post(f"/api/v1/alerts/{alert_id}/run", headers=headers)
    assert run.status_code == 200
    assert run.json()["match_count"] == 1

    history = client.get(f"/api/v1/alerts/{alert_id}/history", headers=headers).json()
    assert len(history["items"]) == 1
    assert history["items"][0]["match_count"] == 1

    # 暂停/恢复
    off = client.put(f"/api/v1/alerts/{alert_id}/toggle", json={"enabled": False}, headers=headers)
    assert off.json()["enabled"] is False
    on = client.put(f"/api/v1/alerts/{alert_id}/toggle", json={"enabled": True}, headers=headers)
    assert on.json()["enabled"] is True

    assert client.delete(f"/api/v1/alerts/{alert_id}", headers=headers).status_code == 204


# ── 设置 ──────────────────────────────────────────────────


def test_settings_get_update(client: TestClient, token: str) -> None:
    headers = auth_header(token)
    body = client.get("/api/v1/settings", headers=headers).json()
    assert body["font_size"] == "large"

    updated = client.put(
        "/api/v1/settings",
        json={"font_size": "xlarge", "refresh_sec": 3, "notify_app": True, "notify_email": False},
        headers=headers,
    ).json()
    assert updated["font_size"] == "xlarge"
    assert updated["refresh_sec"] == 3

    again = client.get("/api/v1/settings", headers=headers).json()
    assert again["font_size"] == "xlarge"  # 持久化
