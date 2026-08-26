"""行情：列表分页 / 详情 / 刷新状态。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.api.v1.deps import ContextDep
from app.schemas.market import PaginatedQuotes, QuoteOut, RefreshOut, RsiPoint

router = APIRouter(tags=["行情"])


@router.get("/quotes", response_model=PaginatedQuotes)
async def list_quotes(
    ctx: ContextDep,
    page: int = Query(1, ge=1),
    page_size: int = Query(200, ge=1, le=5000),
    sort_by: str = Query("code"),
    desc: bool = False,
) -> PaginatedQuotes:
    try:
        quotes = ctx.market.get_snapshot(sort_by=sort_by, desc=desc)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    total = len(quotes)
    start = (page - 1) * page_size
    items = [QuoteOut.model_validate(q) for q in quotes[start : start + page_size]]
    return PaginatedQuotes(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        updated_at=ctx.market.get_refresh_time(),
    )


@router.get("/quotes/{code}", response_model=QuoteOut)
async def get_quote(code: str, ctx: ContextDep) -> QuoteOut:
    quote = ctx.market.get_detail(code)
    if quote is None:
        raise HTTPException(status_code=404, detail="股票不存在")
    rsi = await ctx.indicators.get_rsi(code, quote["price"])
    return QuoteOut.model_validate({**quote, "rsi": rsi})


@router.get("/quotes/{code}/history", response_model=list[RsiPoint])
async def quote_history(
    code: str, ctx: ContextDep, days: int = Query(30, ge=10, le=120)
) -> list[RsiPoint]:
    """最近 N 个交易日 RSI + 收盘价序列（详情页趋势图）。"""
    points = await ctx.indicators.get_rsi_history(code, days)
    return [RsiPoint(**p) for p in points]


@router.get("/market/refresh", response_model=RefreshOut)
async def refresh_status(ctx: ContextDep) -> RefreshOut:
    quotes = ctx.market.get_snapshot()
    return RefreshOut(
        updated_at=ctx.market.get_refresh_time(),
        size=len(quotes),
    )
