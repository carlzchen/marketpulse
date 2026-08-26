"""行情相关 Pydantic 模型。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class QuoteOut(BaseModel):
    """统一行情响应（含可选 rsi 扩展字段）。"""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str
    price: float
    change_pct: float
    change_amt: float
    turnover: float
    vol_ratio: float
    volume: int
    amount: float
    amplitude: float
    open: float
    high: float
    low: float
    prev_close: float
    updated_at: str
    rsi: float | None = None


class PaginatedQuotes(BaseModel):
    """行情列表分页响应。"""

    items: list[QuoteOut]
    total: int
    page: int
    page_size: int
    updated_at: str | None = None


class RefreshOut(BaseModel):
    """数据刷新状态。"""

    updated_at: str | None = None
    size: int


class RsiPoint(BaseModel):
    """单日 RSI 序列点。"""

    date: str
    close: float
    rsi: float
