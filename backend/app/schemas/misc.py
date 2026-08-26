"""设置 / 认证 / 健康检查 Pydantic 模型。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SettingsIn(BaseModel):
    """更新用户设置。"""

    font_size: Literal["normal", "large", "xlarge"] = "large"
    refresh_sec: int = Field(default=5, ge=3, le=60)
    notify_app: bool = True
    notify_email: bool = False


class SettingsOut(SettingsIn):
    """用户设置响应。"""

    model_config = ConfigDict(from_attributes=True)

    user_id: int


class LoginRequest(BaseModel):
    """登录请求。"""

    username: str
    password: str


class TokenOut(BaseModel):
    """登录响应。"""

    token: str


class HealthOut(BaseModel):
    """健康检查响应。"""

    status: str
    provider: str
    provider_ok: bool
    quotes_count: int
    last_update: str | None = None
    scheduler_jobs: list[str]
