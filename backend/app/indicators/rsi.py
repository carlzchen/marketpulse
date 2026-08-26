"""RSI 指标实现：Wilder 平滑（全量计算 + O(1) 增量更新）。

算法（AD §3.2）：
  diff[i] = close[i] - close[i-1]
  初始 AvgGain/AvgLoss = 前 period 期均值
  RS = AvgGain / AvgLoss
  RSI = 100 - 100 / (1 + RS)
  增量递推：AvgGain = (AvgGain*(period-1) + newGain) / period

约定：AvgLoss=0 且 AvgGain>0 → 100；双零（完全横盘）→ 50；AvgGain=0 → 0。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from app.config import get_settings
from app.core.contracts.indicator import IndicatorResult
from app.core.contracts.provider import KlineBar

DEFAULT_PERIOD = 14


def _rsi_from_avg(avg_gain: float, avg_loss: float) -> float:
    """由平滑均值直接计算 RSI 值。"""
    if avg_gain == 0.0 and avg_loss == 0.0:
        return 50.0  # 完全横盘，无方向
    if avg_loss == 0.0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


class RsiIndicator:
    """RSI 指标（Wilder 平滑），实现 Indicator 契约。"""

    name = "rsi"

    def __init__(self, period: int | None = None) -> None:
        self._period = period if period is not None else get_settings().rsi_period
        if self._period < 1:
            raise ValueError("RSI 周期必须 >= 1")

    def calculate(
        self, bars: Sequence[KlineBar], params: dict[str, Any] | None = None
    ) -> IndicatorResult:
        """全量计算：返回最新 RSI 值与可用于增量更新的 seed。"""
        period = int((params or {}).get("period", self._period))
        if period < 1:
            raise ValueError("RSI 周期必须 >= 1")
        closes = [float(bar["close"]) for bar in bars]
        if len(closes) < period + 1:
            return {"value": None, "seed": None}

        gains: list[float] = []
        losses: list[float] = []
        for i in range(1, len(closes)):
            diff = closes[i] - closes[i - 1]
            gains.append(max(diff, 0.0))
            losses.append(max(-diff, 0.0))

        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period
        for i in range(period, len(gains)):  # Wilder 平滑递推
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period

        return {
            "value": _rsi_from_avg(avg_gain, avg_loss),
            "seed": {
                "period": period,
                "avg_gain": avg_gain,
                "avg_loss": avg_loss,
                "prev_close": closes[-1],
                "ready": True,
            },
        }

    def update_incremental(self, state: dict[str, Any], bar: KlineBar) -> IndicatorResult:
        """增量更新：O(1) 递推，无需重算历史。"""
        if not state.get("ready") or state.get("prev_close") is None:
            raise ValueError("增量更新需要先通过 calculate() 得到 seed")
        period = int(state.get("period", self._period))
        diff = float(bar["close"]) - float(state["prev_close"])
        avg_gain = (float(state["avg_gain"]) * (period - 1) + max(diff, 0.0)) / period
        avg_loss = (float(state["avg_loss"]) * (period - 1) + max(-diff, 0.0)) / period
        new_state = {
            "period": period,
            "avg_gain": avg_gain,
            "avg_loss": avg_loss,
            "prev_close": float(bar["close"]),
            "ready": True,
        }
        return {"value": _rsi_from_avg(avg_gain, avg_loss), "seed": new_state}
