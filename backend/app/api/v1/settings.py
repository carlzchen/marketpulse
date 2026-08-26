"""设置：查询 / 更新（适老化三档字号等）。"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.deps import ContextDep, CurrentUser
from app.schemas.misc import SettingsIn, SettingsOut

router = APIRouter(prefix="/settings", tags=["设置"])


@router.get("", response_model=SettingsOut)
async def get_settings(user: CurrentUser, ctx: ContextDep) -> SettingsOut:
    setting = await ctx.settings.get_settings(user)
    return SettingsOut.model_validate(setting)


@router.put("", response_model=SettingsOut)
async def update_settings(body: SettingsIn, user: CurrentUser, ctx: ContextDep) -> SettingsOut:
    setting = await ctx.settings.update_settings(
        user,
        font_size=body.font_size,
        refresh_sec=body.refresh_sec,
        notify_app=body.notify_app,
        notify_email=body.notify_email,
    )
    return SettingsOut.model_validate(setting)
