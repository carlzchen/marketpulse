"""筛选规则引擎实现：解释器模式，动态执行条件组合（AD §3.3）。

- 预设方案与自定义方案走同一引擎（AC-7）
- 字段名白名单校验，杜绝任意键注入
- 语义：组内条件 AND，多组之间 OR；组内 or_ 非空时要求至少命中其一
"""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from app.core.contracts.filter import (
    BETWEEN,
    EQ,
    GE,
    GT,
    IN,
    LE,
    LT,
    OPERATORS,
    Condition,
    FilterEngine,
    RuleGroup,
)
from app.core.contracts.provider import Quote
from app.filters.fields import FIELD_REGISTRY


class FilterEngineImpl:
    """基于字段注册表的筛选引擎（实现 FilterEngine 契约）。"""

    def __init__(self) -> None:
        self._fields: dict[str, Callable[[Quote], float | None]] = {}

    # ── 契约方法 ─────────────────────────────────────────
    def register_field(self, name: str, getter: Callable[[Quote], float | None]) -> None:
        self._fields[name] = getter

    def evaluate(self, quote: Quote, groups: list[RuleGroup]) -> bool:
        self._validate(groups)
        if not groups:
            return True
        return any(self._match_group(quote, group) for group in groups)

    def filter_batch(self, quotes: list[Quote], groups: list[RuleGroup]) -> list[Quote]:
        self._validate(groups)
        if not groups:
            return list(quotes)
        return [q for q in quotes if any(self._match_group(q, g) for g in groups)]

    # ── 内部实现 ─────────────────────────────────────────
    def _validate(self, groups: list[RuleGroup]) -> None:
        for group in groups:
            conditions = [*group.get("and_", []), *group.get("or_", [])]
            for cond in conditions:
                if cond["field"] not in self._fields:
                    raise ValueError(f"未知筛选项: {cond['field']}")
                if cond["op"] not in OPERATORS:
                    raise ValueError(f"未知操作符: {cond['op']}")

    def _match_group(self, quote: Quote, group: RuleGroup) -> bool:
        and_ok = all(self._match_cond(quote, c) for c in group.get("and_", []))
        or_list = group.get("or_", [])
        or_ok = any(self._match_cond(quote, c) for c in or_list) if or_list else True
        return and_ok and or_ok

    def _match_cond(self, quote: Quote, cond: Condition) -> bool:
        getter = self._fields.get(cond["field"])
        if getter is None:
            raise ValueError(f"未知筛选项: {cond['field']}")
        value = getter(quote)
        if value is None:
            return False  # 无数据（停牌/指标不足）视为不命中
        op = cond["op"]
        val = cond["val"]
        if op == GT:
            return value > cast(float, val)
        if op == GE:
            return value >= cast(float, val)
        if op == LT:
            return value < cast(float, val)
        if op == LE:
            return value <= cast(float, val)
        if op == EQ:
            return abs(value - cast(float, val)) < 1e-9
        if op == BETWEEN:
            lo, hi = cast(tuple[float, float], val)
            return lo <= value <= hi
        if op == IN:
            return value in cast(list[float], val)
        raise ValueError(f"未知操作符: {op}")


def create_filter_engine() -> FilterEngine:
    """装配引擎：注册全部白名单字段（依赖注入入口）。"""
    engine: FilterEngine = FilterEngineImpl()
    for name, (_label, getter) in FIELD_REGISTRY.items():
        engine.register_field(name, getter)
    return engine
