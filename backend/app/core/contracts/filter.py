"""③ 筛选规则引擎抽象：解释器模式，动态加载组合条件。

前端传参（如 {"field":"turnover","op":">","val":3}）与预设方案
都经由本引擎执行，保证逻辑统一（AC-7）。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, TypedDict, runtime_checkable

from app.core.contracts.provider import Quote

# 支持的比较操作符
GT = ">"
GE = ">="
LT = "<"
LE = "<="
EQ = "=="
BETWEEN = "between"
IN = "in"
OPERATORS = (GT, GE, LT, LE, EQ, BETWEEN, IN)


class Condition(TypedDict):
    """单条条件：{"field":"turnover","op":">","val":3}。"""

    field: str  # 字段名（见 filters/fields.py 白名单）
    op: str  # 操作符（OPERATORS 之一）
    val: float | tuple[float, float] | list[float]  # between 时为 (min, max)


class RuleGroup(TypedDict):
    """条件组：组内条件 AND；多个组之间 OR（支持嵌套 or_）。"""

    and_: list[Condition]
    or_: list[Condition]


@runtime_checkable
class FilterEngine(Protocol):
    """筛选引擎契约：对行情执行条件组合过滤。"""

    def evaluate(self, quote: Quote, groups: list[RuleGroup]) -> bool:
        """判断单条行情是否命中条件组合。"""

    def filter_batch(self, quotes: list[Quote], groups: list[RuleGroup]) -> list[Quote]:
        """批量过滤，返回命中列表。"""

    def register_field(self, name: str, getter: Callable[[Quote], float | None]) -> None:
        """注册可筛字段（白名单校验防注入）。"""
