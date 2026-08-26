"""筛选项字段注册表：字段名 → 取值函数（白名单，防注入）。

所有可筛字段必须在此声明；取值返回 None 表示该股无此数据（不命中）。
RSI 等指标字段不在 Quote 原生结构中，由 Service 层在过滤前注入
（quote 字典中的扩展键），取不到时视为不命中。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

from app.core.contracts.provider import Quote

FieldGetter = Callable[[Quote], float | None]


def _get(quote: Quote, key: str) -> float | None:
    """安全读取 Quote 中的扩展字段（如 rsi），缺失返回 None。"""
    raw = cast(Any, quote).get(key)
    if raw is None:
        return None
    return float(raw)


# 字段名 → (展示名, 取值函数)
FIELD_REGISTRY: dict[str, tuple[str, FieldGetter]] = {
    "price": ("最新价", lambda q: q["price"]),
    "change_pct": ("涨跌幅", lambda q: q["change_pct"]),
    "change_amt": ("涨跌额", lambda q: q["change_amt"]),
    "turnover": ("换手率", lambda q: q["turnover"]),
    "vol_ratio": ("量比", lambda q: q["vol_ratio"]),
    "volume": ("成交量", lambda q: float(q["volume"])),
    "amount": ("成交额", lambda q: q["amount"]),
    "amplitude": ("振幅", lambda q: q["amplitude"]),
    "rsi": ("RSI(14)", lambda q: _get(q, "rsi")),
}
