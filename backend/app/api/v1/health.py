"""健康检查：数据源连通性 / 缓存状态 / 调度任务数。"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter

from app.api.v1.deps import ContextDep
from app.schemas.misc import HealthOut
from app.tasks.manager import get_task_manager

router = APIRouter(tags=["系统"])


@router.get("/health", response_model=HealthOut)
async def health(ctx: ContextDep) -> HealthOut:
    provider_ok = await asyncio.to_thread(ctx.provider.health_check)
    quotes = ctx.market.get_snapshot()
    return HealthOut(
        status="ok",
        provider=ctx.provider.name,
        provider_ok=provider_ok,
        quotes_count=len(quotes),
        last_update=ctx.market.get_refresh_time(),
        scheduler_jobs=get_task_manager().pending_jobs(),
    )
