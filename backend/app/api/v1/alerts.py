"""定时提醒：任务 CRUD / 启停 / 立即执行 / 历史。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.api.v1.deps import ContextDep, CurrentUser
from app.schemas.alerts import (
    AlertHistoryOut,
    AlertIn,
    AlertOut,
    AlertRunOut,
    ToggleIn,
)

router = APIRouter(prefix="/alerts", tags=["提醒"])


@router.get("", response_model=list[AlertOut])
async def list_alerts(user: CurrentUser, ctx: ContextDep) -> list[AlertOut]:
    rows = await ctx.alerts.get_user_alerts(user)
    return [AlertOut.model_validate(r) for r in rows]


@router.post("", response_model=AlertOut, status_code=201)
async def create_alert(body: AlertIn, user: CurrentUser, ctx: ContextDep) -> AlertOut:
    alert = await ctx.alerts.create_alert(
        user_id=user,
        name=body.name,
        filter_ref=body.filter_ref,
        time=body.time,
        weekdays=body.weekdays,
        notify_app=body.notify_app,
        notify_email=body.notify_email,
    )
    return AlertOut.model_validate(alert)


@router.put("/{alert_id}/toggle", response_model=AlertOut)
async def toggle_alert(
    alert_id: int, body: ToggleIn, user: CurrentUser, ctx: ContextDep
) -> AlertOut:
    try:
        alert = await ctx.alerts.toggle_alert(alert_id, body.enabled)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return AlertOut.model_validate(alert)


@router.delete("/{alert_id}", status_code=204)
async def delete_alert(alert_id: int, user: CurrentUser, ctx: ContextDep) -> None:
    await ctx.alerts.delete_alert(alert_id)


@router.post("/{alert_id}/run", response_model=AlertRunOut)
async def run_alert_now(alert_id: int, user: CurrentUser, ctx: ContextDep) -> AlertRunOut:
    try:
        result = await ctx.alerts.run_alert_now(alert_id)
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return AlertRunOut(
        id=result.id,
        alert_id=result.alert_id,
        executed_at=result.executed_at,
        match_count=result.match_count,
        top=result.top_codes_json,
    )


@router.get("/{alert_id}/history", response_model=AlertHistoryOut)
async def alert_history(alert_id: int, user: CurrentUser, ctx: ContextDep) -> AlertHistoryOut:
    rows = await ctx.alerts.get_history(alert_id)
    return AlertHistoryOut(
        items=[
            AlertRunOut(
                id=r.id,
                alert_id=r.alert_id,
                executed_at=r.executed_at,
                match_count=r.match_count,
                top=r.top_codes_json,
            )
            for r in rows
        ]
    )
