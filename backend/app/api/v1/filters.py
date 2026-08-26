"""筛选：预设 / 执行 / 自定义方案管理。"""

from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter, HTTPException

from app.api.v1.deps import ContextDep, CurrentUser
from app.core.contracts.filter import RuleGroup
from app.schemas.filters import (
    CustomFilterIn,
    CustomFilterOut,
    FilterRunRequest,
    FilterRunResponse,
)
from app.schemas.market import QuoteOut

router = APIRouter(prefix="/filters", tags=["筛选"])


@router.get("/presets")
async def list_presets(ctx: ContextDep) -> list[dict[str, Any]]:
    return ctx.filters.get_presets()


@router.post("/run", response_model=FilterRunResponse)
async def run_filter(body: FilterRunRequest, ctx: ContextDep) -> FilterRunResponse:
    try:
        results = ctx.filters.run_filter(
            groups=cast(list[RuleGroup] | None, body.groups),
            preset_id=body.preset_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return FilterRunResponse(
        total=len(results), items=[QuoteOut.model_validate(q) for q in results]
    )


@router.get("/custom", response_model=list[CustomFilterOut])
async def list_custom_filters(user: CurrentUser, ctx: ContextDep) -> list[CustomFilterOut]:
    rows = await ctx.filters.get_user_filters(user)
    return [CustomFilterOut.model_validate(r) for r in rows]


@router.post("/custom", response_model=CustomFilterOut, status_code=201)
async def save_custom_filter(
    body: CustomFilterIn, user: CurrentUser, ctx: ContextDep
) -> CustomFilterOut:
    saved = await ctx.filters.save_custom_filter(
        user, body.name, cast(list[RuleGroup], body.groups)
    )
    return CustomFilterOut.model_validate(saved)


@router.delete("/custom/{filter_id}", status_code=204)
async def delete_custom_filter(filter_id: int, user: CurrentUser, ctx: ContextDep) -> None:
    await ctx.filters.delete_filter(filter_id)
