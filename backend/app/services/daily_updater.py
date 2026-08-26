"""盘后日线更新服务（AD §4.4）：抓取日线 → 计算 RSI 种子 → 写入 stock_daily。

- Provider 为同步库，经 asyncio.to_thread 并发（信号量限流）
- 保存走 DailyBarRepository.save_many（整代码替换，幂等）
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from app.core.contracts.indicator import Indicator
from app.core.contracts.provider import DataProvider, KlineBar
from app.core.contracts.repository import DailyBarRepository
from app.db.models import DailyBar
from app.indicators.registry import get_indicator

logger = logging.getLogger(__name__)

DEFAULT_DAYS = 15
DEFAULT_CONCURRENCY = 20
DEFAULT_BATCH = 200


class DailyUpdater:
    """盘后 15:30 任务实现（构造注入 Provider/仓储/指标）。"""

    def __init__(
        self,
        provider: DataProvider,
        daily_bars: DailyBarRepository[DailyBar],
        indicator: Indicator | None = None,
        days: int = DEFAULT_DAYS,
        concurrency: int = DEFAULT_CONCURRENCY,
        batch_size: int = DEFAULT_BATCH,
    ) -> None:
        self._provider = provider
        self._daily_bars = daily_bars
        self._indicator = indicator if indicator is not None else get_indicator("rsi")
        self._days = days
        self._concurrency = concurrency
        self._batch_size = batch_size

    async def run(self, codes: list[str]) -> int:
        """更新指定股票池的日线与 RSI 种子，返回成功更新的股票数。"""
        sem = asyncio.Semaphore(self._concurrency)

        async def fetch_one(code: str) -> tuple[str, list[KlineBar]]:
            async with sem:
                bars = await asyncio.to_thread(
                    self._provider.fetch_history_kline, code, "daily", self._days
                )
                return code, bars

        tasks = [asyncio.create_task(fetch_one(code)) for code in codes]
        updated = 0
        pending: list[DailyBar] = []

        async def flush() -> None:
            nonlocal updated, pending
            if not pending:
                return
            await self._daily_bars.save_many(pending)
            updated += len({bar.code for bar in pending})
            pending = []

        for coro in asyncio.as_completed(tasks):
            code, bars = await coro
            try:
                result = self._indicator.calculate(bars)
            except ValueError:
                continue  # 数据不足，跳过该股
            seed = result["seed"] or {}
            rows = self._build_rows(code, bars)
            if rows:
                last = rows[-1]
                last.avg_gain = seed.get("avg_gain")
                last.avg_loss = seed.get("avg_loss")
                last.rsi = result["value"]
            pending.extend(rows)
            if len(pending) >= self._batch_size:
                await flush()
        await flush()
        return updated

    def _build_rows(self, code: str, bars: list[KlineBar]) -> list[DailyBar]:
        rows: list[DailyBar] = []
        for bar in bars[-self._days :]:
            rows.append(
                DailyBar(
                    code=code,
                    time=self._parse_date(bar["date"]),
                    open=bar["open"],
                    high=bar["high"],
                    low=bar["low"],
                    close=bar["close"],
                    volume=bar["volume"],
                )
            )
        return rows

    @staticmethod
    def _parse_date(date_str: str) -> datetime:
        return datetime.strptime(date_str[:10], "%Y-%m-%d")
