"""阶段3 验证：RSI 全量计算正确性 + 增量与全量一致性（误差 < 0.01）。"""

from __future__ import annotations

import random

import pytest

from app.core.contracts.provider import KlineBar
from app.indicators.registry import get_indicator
from app.indicators.rsi import RsiIndicator


def make_bar(close: float, date: str = "2026-01-01") -> KlineBar:
    return {
        "code": "600519",
        "date": date,
        "open": close,
        "high": close,
        "low": close,
        "close": close,
        "volume": 0,
    }


def reference_rsi(closes: list[float], period: int = 14) -> float:
    """独立参考实现（用于对拍，与库实现逻辑分开书写）。"""
    if len(closes) < period + 1:
        raise AssertionError("参考实现要求足够数据")
    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_gain == 0.0 and avg_loss == 0.0:
        return 50.0
    if avg_loss == 0.0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)


def random_walk(n: int, seed: int = 42) -> list[float]:
    rng = random.Random(seed)
    closes = [100.0]
    for _ in range(n - 1):
        closes.append(closes[-1] * (1.0 + rng.uniform(-0.03, 0.03)))
    return closes


# ── 全量计算对拍 ────────────────────────────────────────────


def test_calculate_matches_reference() -> None:
    indicator = RsiIndicator(period=14)
    closes = random_walk(80)
    bars = [make_bar(c) for c in closes]
    result = indicator.calculate(bars)
    assert result["value"] is not None
    assert abs(result["value"] - reference_rsi(closes)) < 1e-9


def test_calculate_custom_period_via_params() -> None:
    indicator = RsiIndicator()
    closes = random_walk(40)
    bars = [make_bar(c) for c in closes]
    result = indicator.calculate(bars, params={"period": 5})
    assert abs(result["value"] - reference_rsi(closes, period=5)) < 1e-9


# ── 增量与全量一致性（核心验收：误差 < 0.01）─────────────────


def test_incremental_matches_full() -> None:
    """先全量算前 30 根得到 seed，再逐根增量更新 20 根；
    最终值与直接全量计算全部 50 根一致（误差 < 0.01）。"""
    indicator = RsiIndicator(period=14)
    closes = random_walk(50, seed=7)
    bars = [make_bar(c) for c in closes]

    seed_result = indicator.calculate(bars[:30])
    assert seed_result["seed"] is not None
    state = seed_result["seed"]
    for bar in bars[30:]:
        inc = indicator.update_incremental(state, bar)
        assert inc["seed"] is not None
        state = inc["seed"]

    full = indicator.calculate(bars)
    assert full["value"] is not None and state["ready"]
    assert abs(state["avg_gain"] - full["seed"]["avg_gain"]) < 0.01
    assert abs(state["avg_loss"] - full["seed"]["avg_loss"]) < 0.01
    assert state["prev_close"] == closes[-1]


def test_incremental_requires_seed() -> None:
    indicator = RsiIndicator()
    with pytest.raises(ValueError, match="calculate"):
        indicator.update_incremental({}, make_bar(100.0))


# ── 边界与方向性 ────────────────────────────────────────────


def test_uptrend_rsi_is_high() -> None:
    indicator = RsiIndicator(period=14)
    closes = [100.0 + i for i in range(30)]  # 严格上涨
    result = indicator.calculate([make_bar(c) for c in closes])
    assert result["value"] == 100.0  # 全部为涨，AvgLoss=0 → 100


def test_downtrend_rsi_is_zero() -> None:
    indicator = RsiIndicator(period=14)
    closes = [100.0 - i for i in range(30)]
    result = indicator.calculate([make_bar(c) for c in closes])
    assert result["value"] == 0.0


def test_flat_market_rsi_is_50() -> None:
    indicator = RsiIndicator(period=14)
    closes = [100.0] * 30
    result = indicator.calculate([make_bar(c) for c in closes])
    assert result["value"] == 50.0


def test_insufficient_data_returns_none() -> None:
    indicator = RsiIndicator(period=14)
    closes = [100.0] * 10  # 少于 period+1=15 根
    result = indicator.calculate([make_bar(c) for c in closes])
    assert result["value"] is None
    assert result["seed"] is None


def test_invalid_period_rejected() -> None:
    with pytest.raises(ValueError):
        RsiIndicator(period=0)


# ── 注册表 ──────────────────────────────────────────────────


def test_registry_lookup() -> None:
    indicator = get_indicator("rsi")
    assert isinstance(indicator, RsiIndicator)


def test_registry_unknown_raises() -> None:
    with pytest.raises(KeyError, match="未知指标"):
        get_indicator("macd")
