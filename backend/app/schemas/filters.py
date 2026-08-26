"""筛选相关 Pydantic 模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.market import QuoteOut


class FilterRunRequest(BaseModel):
    """执行筛选：preset_id 与 groups 二选一（preset 优先）。"""

    preset_id: str | None = None
    groups: list[dict[str, Any]] | None = None


class FilterRunResponse(BaseModel):
    """筛选结果。"""

    total: int = Field(ge=0)
    items: list[QuoteOut]


class CustomFilterIn(BaseModel):
    """保存自定义方案。"""

    name: str = Field(min_length=1, max_length=64)
    groups: list[dict[str, Any]]


class CustomFilterOut(BaseModel):
    """自定义方案响应。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    groups: list[dict[str, Any]] = Field(validation_alias="groups_json")
    created_at: datetime | None = None
