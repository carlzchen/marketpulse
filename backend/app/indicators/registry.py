"""指标注册表：新增指标只需实现契约并在此注册（AC-6）。

示例：macd.py 实现 Indicator 后，加入 REGISTRY["macd"] = MacdIndicator 即可。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.core.contracts.indicator import Indicator
from app.indicators.rsi import RsiIndicator

# 工厂签名：名称 → 构造器（kwargs 透传指标参数）
Factory = Callable[..., Indicator]

REGISTRY: dict[str, Factory] = {
    "rsi": RsiIndicator,
}


def get_indicator(name: str, **kwargs: Any) -> Indicator:
    """按名称获取指标实例，并做运行时契约校验。"""
    factory = REGISTRY.get(name.lower())
    if factory is None:
        raise KeyError(f"未知指标: {name}（可用: {', '.join(REGISTRY)}）")
    indicator = factory(**kwargs)
    if not isinstance(indicator, Indicator):
        raise TypeError(f"指标 {name} 未实现 Indicator 契约")
    return indicator
