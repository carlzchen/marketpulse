"""定时提醒相关 Pydantic 模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AlertIn(BaseModel):
    """创建提醒任务。"""

    name: str = Field(min_length=1, max_length=64)
    filter_ref: str = Field(pattern=r"^(preset:|custom:)\S+$")
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    weekdays: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5], max_length=7)
    notify_app: bool = True
    notify_email: bool = False


class AlertOut(BaseModel):
    """提醒任务响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    filter_ref: str
    time: str
    weekdays: list[int]
    notify_app: bool
    notify_email: bool
    enabled: bool
    created_at: datetime | None = None


class ToggleIn(BaseModel):
    """启用/暂停。"""

    enabled: bool


class AlertRunOut(BaseModel):
    """单次执行结果。"""

    id: int
    alert_id: int
    executed_at: datetime
    match_count: int
    top: list[dict[str, Any]]


class AlertHistoryOut(BaseModel):
    """执行历史。"""

    items: list[AlertRunOut]
