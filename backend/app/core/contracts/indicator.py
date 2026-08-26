"""② 指标计算引擎抽象：策略模式，每个指标一个独立计算单元。

新增指标（MACD/KDJ/BOLL）只需实现本契约并在 registry 注册，
不影响行情主流程（AC-6）。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol, TypedDict, runtime_checkable

from app.core.contracts.provider import KlineBar


class IndicatorResult(TypedDict, total=False):
    """指标计算结果：value 为对外展示值，seed 为增量计算所需状态。

    数据不足（如 K 线数 < period+1）时 value/seed 为 None。
    """

    value: float | None
    seed: dict[str, Any] | None


@runtime_checkable
class Indicator(Protocol):
    """指标契约：支持全量计算与 O(1) 增量更新。"""

    name: str  # 指标标识，如 "rsi"

    def calculate(
        self, bars: Sequence[KlineBar], params: dict[str, Any] | None = None
    ) -> IndicatorResult:
        """全量计算：给定完整 K 线序列，返回指标值与计算状态。"""

    def update_incremental(self, state: dict[str, Any], bar: KlineBar) -> IndicatorResult:
        """增量更新：给定上一状态与新 K 线，返回新状态与指标值。

        用于盘中收到新 tick 时 O(1) 递推，避免全量重算。
        """
