"""API v1 路由汇总：统一前缀 /api/v1。"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import alerts, auth, filters, health, market, settings

api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(auth.router)
api_v1.include_router(health.router)
api_v1.include_router(market.router)
api_v1.include_router(filters.router)
api_v1.include_router(alerts.router)
api_v1.include_router(settings.router)
