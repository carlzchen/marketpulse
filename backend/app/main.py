"""应用入口：FastAPI 实例、生命周期与 WS 端点（组合根）。"""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from starlette.responses import Response

from app.api.v1.router import api_v1
from app.bootstrap import bootstrap_defaults
from app.container import build_app_context
from app.db.session import init_db
from app.tasks.jobs import daily_kline_update_job
from app.tasks.manager import get_task_manager, shutdown_scheduler, start_scheduler
from app.ws import websocket_endpoint

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """启动：建表 → 装配 → 调度恢复 → 默认数据 → 行情任务；退出：优雅停止。"""
    await init_db()
    context = build_app_context()
    start_scheduler()
    await context.alerts.register_all()  # 恢复持久化的定时任务
    await bootstrap_defaults(context)  # 管理员用户 + 预置 9:35 早盘放量异动

    # 盘后 15:30 日线 + RSI 种子更新
    get_task_manager().schedule("daily_kline_update", "30 15 * * 1-5", daily_kline_update_job)

    await context.updater.start()
    logger.info("应用启动完成（行情更新已开启）")
    yield
    await context.updater.stop()
    await context.session.close()
    shutdown_scheduler()
    logger.info("应用退出完成")


app = FastAPI(
    title="A股实时行情监控系统",
    description="面向适老化场景的 A 股实时行情监控与筛选服务",
    version="0.1.0",
    lifespan=lifespan,
)

# WebSocket 连接端点（行情/提醒推送走此通道）
app.add_api_websocket_route("/ws/{user_id}", websocket_endpoint)

# 版本化 REST API（破坏性变更时新建 /api/v2 共存）
app.include_router(api_v1)


@app.middleware("http")
async def _reset_db_session(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """共享后台会话：每次请求后回滚，清空失败事务，避免跨请求污染。"""
    response = await call_next(request)
    await build_app_context().session.rollback()
    return response


@app.get("/")
async def root() -> dict[str, str]:
    """存活探针（正式健康检查见阶段10 /api/v1/health）。"""
    return {"service": "stock-market", "status": "ok", "version": app.version}
