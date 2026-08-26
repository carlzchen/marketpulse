"""内置预设筛选方案（AD §3.3）。

与自定义方案走同一引擎执行（AC-7）；按 ID 引用，便于前端展示与
默认定时任务（9:35 早盘放量异动）绑定。
"""

from __future__ import annotations

from typing import Any

from app.core.contracts.filter import RuleGroup

# 早盘放量异动（父亲核心诉求）：换手率>3% 且 量比>3
EARLY_VOLUME_SPIKE: list[RuleGroup] = [
    {
        "and_": [
            {"field": "turnover", "op": ">", "val": 3.0},
            {"field": "vol_ratio", "op": ">", "val": 3.0},
        ],
        "or_": [],
    }
]

PRESETS: list[dict[str, Any]] = [
    {
        "id": "early_volume_spike",
        "name": "早盘放量异动",
        "description": "换手率 > 3% 且 量比 > 3",
        "groups": EARLY_VOLUME_SPIKE,
    },
    {
        "id": "limit_up",
        "name": "涨停板监控",
        "description": "涨跌幅 ≥ 9.5%",
        "groups": [{"and_": [{"field": "change_pct", "op": ">=", "val": 9.5}], "or_": []}],
    },
    {
        "id": "limit_down",
        "name": "跌停板监控",
        "description": "涨跌幅 ≤ -9.5%",
        "groups": [{"and_": [{"field": "change_pct", "op": "<=", "val": -9.5}], "or_": []}],
    },
    {
        "id": "overbought",
        "name": "超买预警",
        "description": "RSI(14) > 70",
        "groups": [{"and_": [{"field": "rsi", "op": ">", "val": 70.0}], "or_": []}],
    },
    {
        "id": "oversold",
        "name": "超卖机会",
        "description": "RSI(14) < 30",
        "groups": [{"and_": [{"field": "rsi", "op": "<", "val": 30.0}], "or_": []}],
    },
    {
        "id": "volume_up",
        "name": "放量上涨",
        "description": "涨跌幅 > 3% 且 量比 > 2",
        "groups": [
            {
                "and_": [
                    {"field": "change_pct", "op": ">", "val": 3.0},
                    {"field": "vol_ratio", "op": ">", "val": 2.0},
                ],
                "or_": [],
            }
        ],
    },
    {
        "id": "high_turnover",
        "name": "高换手关注",
        "description": "换手率 > 5%",
        "groups": [{"and_": [{"field": "turnover", "op": ">", "val": 5.0}], "or_": []}],
    },
]


def get_presets() -> list[dict[str, Any]]:
    """返回预设方案列表（浅拷贝，防外部修改）。"""
    return [dict(p) for p in PRESETS]


def find_preset(preset_id: str) -> dict[str, Any] | None:
    """按 ID 查找预设方案。"""
    for preset in PRESETS:
        if preset["id"] == preset_id:
            return preset
    return None
