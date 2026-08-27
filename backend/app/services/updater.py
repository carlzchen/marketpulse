"""后台行情更新任务（AD §4.2 交易时段主链路）。

生产循环：交易时段内按 poll_seconds 拉取快照 → 发布到 Pipeline；
消费循环：出队 → 批量 RSI → 更新 MarketCache → diff → WS 广播。
数据源失败自动降级（Provider 内部缓存/退避），不影响服务可用性。
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from app.cache import MarketCache
from app.core.contracts.provider import DataProvider
from app.providers.errors import ProviderError
from app.queue.pipeline import Pipeline
from app.services.indicator_service import IndicatorService
from app.ws import ConnectionManager

logger = logging.getLogger(__name__)

TZ = ZoneInfo("Asia/Shanghai")

# 交易时段（分钟）：9:30-11:30, 13:00-15:00
_SESSIONS = ((9 * 60 + 30, 11 * 60 + 30), (13 * 60, 15 * 60))


def is_trading_time(now: datetime | None = None) -> bool:
    """交易日（周一至五）+ 交易时段判断（时区 Asia/Shanghai）。"""
    current = now if now is not None else datetime.now(TZ)
    if current.tzinfo is None:
        current = current.replace(tzinfo=TZ)
    if current.weekday() >= 5:
        return False
    minutes = current.hour * 60 + current.minute
    return any(start <= minutes <= end for start, end in _SESSIONS)


class MarketUpdater:
    """行情后台任务：生产（拉取）与消费（计算/缓存/广播）解耦。"""

    def __init__(
        self,
        provider: DataProvider,
        pipeline: Pipeline,
        indicators: IndicatorService,
        cache: MarketCache,
        hub: ConnectionManager,
        interval: float = 5.0,
        trading_check: Callable[[], bool] | None = None,
    ) -> None:
        self._provider = provider
        self._pipeline = pipeline
        self._indicators = indicators
        self._cache = cache
        self._hub = hub
        self._interval = interval
        self._trading_check = trading_check if trading_check is not None else is_trading_time
        self._stop = asyncio.Event()
        self._tasks: list[asyncio.Task[None]] = []

    async def start(self) -> None:
        if self._tasks:
            raise RuntimeError("updater 已启动")
        self._tasks = [
            asyncio.create_task(self._produce()),
            asyncio.create_task(self._consume()),
        ]
        logger.info("行情更新任务已启动（间隔 %ss）", self._interval)

    async def stop(self) -> None:
        self._stop.set()
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = []
        logger.info("行情更新任务已停止")

    # ── 生产：拉取并发布 ──────────────────────────────────
    async def _produce(self) -> None:
        first = True
        while not self._stop.is_set():
            # 首次无条件拉取一次（盘前/盘后也展示收盘快照）；之后仅在交易时段轮询
            if first or self._trading_check():
                first = False
                try:
                    quotes = await asyncio.to_thread(self._provider.fetch_realtime_quotes)
                    if quotes:
                        await self._pipeline.publish(quotes)
                except ProviderError as exc:
                    logger.warning("快照获取失败（自动降级）: %s", exc)
            await asyncio.sleep(self._interval)

    # ── 消费：RSI → 缓存 → diff → 广播 ────────────────────
    async def _consume(self) -> None:
        async for batch in self._pipeline.consume():
            try:
                await self._indicators.batch_update_rsi(batch)
                changed = self._cache.update(batch)
                if changed:
                    await self._hub.broadcast(
                        {
                            "type": "quote_update",
                            "updated_at": batch[0]["updated_at"],
                            "items": list(changed.values()),
                        }
                    )
            except Exception:
                logger.exception("行情消费异常（跳过本批）")
