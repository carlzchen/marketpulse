"""阶段4 验证：筛选引擎语义、白名单校验、预设方案、5000 条性能（<50ms）。"""

from __future__ import annotations

import time
from typing import Any

import pytest

from app.core.contracts.provider import Quote
from app.filters.engine import create_filter_engine
from app.filters.presets import find_preset, get_presets


def make_quote(**overrides: Any) -> Quote:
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
        "updated_at": "2026-08-27T09:35:00+08:00",
    }
    base.update(overrides)
    return Quote(**base)  # type: ignore[typeddict-item]


# ── 基础语义 ──────────────────────────────────────────────


def test_single_condition_match() -> None:
    engine = create_filter_engine()
    groups = [{"and_": [{"field": "turnover", "op": ">", "val": 3}], "or_": []}]
    assert engine.evaluate(make_quote(turnover=3.5), groups) is True
    assert engine.evaluate(make_quote(turnover=1.0), groups) is False


def test_group_and_requires_all() -> None:
    engine = create_filter_engine()
    groups = [
        {
            "and_": [
                {"field": "turnover", "op": ">", "val": 3},
                {"field": "vol_ratio", "op": ">", "val": 3},
            ],
            "or_": [],
        }
    ]
    assert engine.evaluate(make_quote(turnover=3.5, vol_ratio=4.0), groups) is True
    assert engine.evaluate(make_quote(turnover=3.5, vol_ratio=1.0), groups) is False


def test_groups_or_semantics() -> None:
    """多组之间 OR：任一组成立即命中。"""
    engine = create_filter_engine()
    groups = [
        {"and_": [{"field": "turnover", "op": ">", "val": 10}], "or_": []},
        {"and_": [{"field": "rsi", "op": ">", "val": 70}], "or_": []},
    ]
    assert engine.evaluate(make_quote(turnover=1.0, rsi=80.0), groups) is True
    assert engine.evaluate(make_quote(turnover=1.0, rsi=50.0), groups) is False


def test_group_inner_or_requires_one() -> None:
    engine = create_filter_engine()
    groups = [{"and_": [], "or_": [{"field": "price", "op": ">", "val": 1000}]}]
    assert engine.evaluate(make_quote(price=1420.0), groups) is True
    assert engine.evaluate(make_quote(price=100.0), groups) is False


def test_between_operator() -> None:
    engine = create_filter_engine()
    groups = [{"and_": [{"field": "price", "op": "between", "val": (1000.0, 1500.0)}], "or_": []}]
    assert engine.evaluate(make_quote(price=1200.0), groups) is True
    assert engine.evaluate(make_quote(price=800.0), groups) is False


def test_rsi_field_via_enriched_quote() -> None:
    """RSI 由 Service 注入为扩展键；缺失时视为不命中。"""
    engine = create_filter_engine()
    groups = [{"and_": [{"field": "rsi", "op": ">", "val": 70}], "or_": []}]
    assert engine.evaluate(make_quote(rsi=80.0), groups) is True
    assert engine.evaluate(make_quote(), groups) is False  # 无 rsi 数据


def test_empty_groups_match_all() -> None:
    engine = create_filter_engine()
    assert engine.evaluate(make_quote(), []) is True
    assert len(engine.filter_batch([make_quote()], [])) == 1


# ── 白名单校验（防注入）────────────────────────────────────


def test_unknown_field_rejected() -> None:
    engine = create_filter_engine()
    groups = [{"and_": [{"field": "secret_col", "op": ">", "val": 1}], "or_": []}]
    with pytest.raises(ValueError, match="未知筛选项"):
        engine.evaluate(make_quote(), groups)


def test_unknown_operator_rejected() -> None:
    engine = create_filter_engine()
    groups = [{"and_": [{"field": "turnover", "op": "LIKE", "val": 1}], "or_": []}]
    with pytest.raises(ValueError, match="未知操作符"):
        engine.evaluate(make_quote(), groups)


def test_engine_is_runtime_checkable_contract() -> None:
    from app.core.contracts.filter import FilterEngine

    assert isinstance(create_filter_engine(), FilterEngine)


# ── 预设方案 ──────────────────────────────────────────────


def test_presets_are_valid_and_semantic() -> None:
    engine = create_filter_engine()
    presets = get_presets()
    assert len(presets) >= 7

    cases = [
        ("early_volume_spike", make_quote(turnover=3.5, vol_ratio=4.0), True),
        ("early_volume_spike", make_quote(turnover=1.0, vol_ratio=4.0), False),
        ("limit_up", make_quote(change_pct=10.0), True),
        ("limit_up", make_quote(change_pct=5.0), False),
        ("limit_down", make_quote(change_pct=-10.0), True),
        ("limit_down", make_quote(change_pct=-5.0), False),
        ("overbought", make_quote(rsi=75.0), True),
        ("overbought", make_quote(rsi=50.0), False),
        ("oversold", make_quote(rsi=25.0), True),
        ("oversold", make_quote(rsi=50.0), False),
        ("volume_up", make_quote(change_pct=5.0, vol_ratio=3.0), True),
        ("volume_up", make_quote(change_pct=1.0, vol_ratio=3.0), False),
        ("high_turnover", make_quote(turnover=6.0), True),
        ("high_turnover", make_quote(turnover=2.0), False),
    ]
    for preset_id, quote, expected in cases:
        preset = find_preset(preset_id)
        assert preset is not None, preset_id
        assert engine.evaluate(quote, preset["groups"]) is expected, preset_id


# ── 性能：5000 条 < 50ms（AC 验收）───────────────────────────


def test_filter_batch_5000_under_50ms() -> None:
    engine = create_filter_engine()
    preset = find_preset("early_volume_spike")
    assert preset is not None
    quotes = [
        make_quote(
            code=f"600{i % 1000:03d}",
            turnover=float(i % 10),
            vol_ratio=0.5 + float(i % 8),
            rsi=float(i % 100),
        )
        for i in range(5000)
    ]
    start = time.perf_counter()
    result = engine.filter_batch(quotes, preset["groups"])
    elapsed_ms = (time.perf_counter() - start) * 1000
    assert elapsed_ms < 50, f"筛选耗时 {elapsed_ms:.1f}ms 超出 50ms"
    assert 0 < len(result) < 5000
