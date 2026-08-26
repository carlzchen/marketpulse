"""数据源实现层共享工具：鲁棒数值转换 / A 股代码规范化。"""

from __future__ import annotations

from typing import Any

from app.providers.errors import ProviderError


def to_float(value: Any) -> float:
    """鲁棒数值转换：'-' / NaN / None → 0.0（停牌股占位等）。"""
    if value is None:
        return 0.0
    try:
        f = float(value)
        return 0.0 if f != f else f  # NaN 判空
    except (TypeError, ValueError):
        return 0.0


def to_int(value: Any) -> int:
    """鲁棒整数转换。"""
    return int(to_float(value))


def normalize_a_share_symbol(code: str) -> str:
    """6 位 A 股代码 → Ashare 格式（sh/sz/bj 前缀）。

    6/9 开头→沪市；0/2/3 开头→深市；4/8 开头→北交所。
    """
    code = code.strip()
    if code.startswith(("6", "9")):
        return f"sh{code}"
    if code.startswith(("0", "2", "3")):
        return f"sz{code}"
    if code.startswith(("4", "8")):
        return f"bj{code}"
    raise ProviderError(f"无法识别 A 股代码: {code}")
