"""应用入口：FastAPI 实例与生命周期管理。

阶段0 提供最小可运行骨架；路由/WS/后台任务在后续阶段接入。
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.db.session import init_db
from app.ws import websocket_endpoint

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    logger.info("应用启动 (data_provider=%s) ...", settings.data_provider)
    await init_db()
    yield
    logger.info("应用退出 ...")


app = FastAPI(
    title="A股实时行情监控系统",
    description="面向适老化场景的 A 股实时行情监控与筛选服务",
    version="0.1.0",
    lifespan=lifespan,
)

# WebSocket 连接端点（阶段7；行情/提醒推送走此通道）
app.add_api_websocket_route("/ws/{user_id}", websocket_endpoint)


@app.get("/")
async def root() -> dict[str, str]:
    """存活探针（正式健康检查见阶段10 /api/v1/health）。"""
    return {"service": "stock-market", "status": "ok", "version": app.version}
