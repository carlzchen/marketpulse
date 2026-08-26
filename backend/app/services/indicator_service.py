"""指标业务服务：RSI 批量/单票（盘中 = DB 种子 + 最新价 O(1) 增量）。"""

from __future__ import annotations

from typing import Any, cast

from app.config import get_settings
from app.core.contracts.indicator import Indicator
from app.core.contracts.provider import KlineBar, Quote
from app.core.contracts.repository import DailyBarRepository
from app.db.models import DailyBar
from app.indicators.registry import get_indicator
from app.indicators.rsi import _rsi_from_avg


def _bar_from_quote(quote: Quote) -> KlineBar:
    return {
        "code": quote["code"],
        "date": quote["updated_at"][:10],
        "open": quote["open"],
        "high": quote["high"],
        "low": quote["low"],
        "close": quote["price"],
        "volume": quote["volume"],
    }


def _set_rsi(quote: Quote, value: float | None) -> None:
    """Quote 无 rsi 原生键，通过扩展键注入（filters/fields.py 读取）。"""
    cast(Any, quote)["rsi"] = value


class IndicatorService:
    """指标服务（构造注入仓储与指标实例）。"""

    def __init__(
        self,
        daily_bars: DailyBarRepository[DailyBar],
        indicator: Indicator | None = None,
    ) -> None:
        self._daily_bars = daily_bars
        self._period = get_settings().rsi_period
        self._indicator = indicator if indicator is not None else get_indicator("rsi")

    async def get_rsi(self, code: str, price: float | None = None) -> float | None:
        """单票 RSI：最近 N 根日线 + 可选最新价（详情页用）。"""
        rows = await self._daily_bars.get_latest_bars(code, days=self._period + 1)
        if not rows:
            return None
        bars = [self._to_bar(row) for row in rows]
        if price is not None:
            last = bars[-1]
            bars = [
                *bars[:-1],
                {
                    "code": code,
                    "date": last["date"],
                    "open": price,
                    "high": price,
                    "low": price,
                    "close": price,
                    "volume": 0,
                },
            ]
        result = self._indicator.calculate(bars)
        return result["value"]

    async def get_rsi_history(self, code: str, days: int = 30) -> list[dict[str, Any]]:
        """最近 N 个交易日的 RSI + 收盘价序列（详情页趋势图），Wilder 递推 O(n)。"""
        rows = await self._daily_bars.get_latest_bars(code, days=self._period + days)
        if len(rows) < self._period + 1:
            return []
        bars = [self._to_bar(row) for row in reversed(rows)]  # 时间升序
        closes = [bar["close"] for bar in bars]
        gains: list[float] = []
        losses: list[float] = []
        for i in range(1, len(closes)):
            diff = closes[i] - closes[i - 1]
            gains.append(max(diff, 0.0))
            losses.append(max(-diff, 0.0))
        avg_gain = sum(gains[: self._period]) / self._period
        avg_loss = sum(losses[: self._period]) / self._period
        points: list[dict[str, Any]] = [
            {
                "date": bars[self._period]["date"],
                "close": closes[self._period],
                "rsi": _rsi_from_avg(avg_gain, avg_loss),
            }
        ]
        for i in range(self._period, len(gains)):
            avg_gain = (avg_gain * (self._period - 1) + gains[i]) / self._period
            avg_loss = (avg_loss * (self._period - 1) + losses[i]) / self._period
            points.append(
                {
                    "date": bars[i + 1]["date"],
                    "close": closes[i + 1],
                    "rsi": _rsi_from_avg(avg_gain, avg_loss),
                }
            )
        return points[-days:]

    @staticmethod
    def _to_bar(row: DailyBar) -> KlineBar:
        return {
            "code": row.code,
            "date": row.time.strftime("%Y-%m-%d"),
            "open": row.open,
            "high": row.high,
            "low": row.low,
            "close": row.close,
            "volume": row.volume,
        }

    async def batch_update_rsi(self, quotes: list[Quote]) -> None:
        """批量盘中 RSI：一次查询全部种子，逐只 O(1) 增量（5000 只 < 50ms 量级）。"""
        seeds = await self._daily_bars.get_latest_seeds()
        seed_map = {seed.code: seed for seed in seeds}
        for quote in quotes:
            seed = seed_map.get(quote["code"])
            if seed is None or seed.avg_gain is None or seed.avg_loss is None:
                _set_rsi(quote, None)  # 盘后任务未跑 → 无 RSI
                continue
            state = {
                "period": self._period,
                "avg_gain": seed.avg_gain,
                "avg_loss": seed.avg_loss,
                "prev_close": seed.close,
                "ready": True,
            }
            result = self._indicator.update_incremental(state, _bar_from_quote(quote))
            _set_rsi(quote, result["value"])
