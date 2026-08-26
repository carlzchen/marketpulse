"""行情业务服务：读取内存缓存（业务组装，只依赖缓存与统一数据结构）。"""

from __future__ import annotations

from typing import Any, cast

from app.cache import MarketCache
from app.core.contracts.provider import Quote

SORTABLE_FIELDS = (
    "code",
    "price",
    "change_pct",
    "change_amt",
    "turnover",
    "vol_ratio",
    "volume",
    "amount",
    "amplitude",
    "rsi",
)


class MarketService:
    """行情查询服务（构造注入缓存，便于测试与后续替换）。"""

    def __init__(self, cache: MarketCache) -> None:
        self._cache = cache

    def get_snapshot(
        self, sort_by: str = "code", desc: bool = False, limit: int | None = None
    ) -> list[Quote]:
        """全量快照（排序字段白名单校验；limit 由 API 层做分页）。"""
        if sort_by not in SORTABLE_FIELDS:
            raise ValueError(f"不支持的排序字段: {sort_by}")
        quotes = self._cache.snapshot()
        quotes.sort(key=lambda q: cast(Any, q).get(sort_by) or 0.0, reverse=desc)
        if limit is not None:
            return quotes[:limit]
        return quotes

    def get_detail(self, code: str) -> Quote | None:
        return self._cache.get(code)

    def get_refresh_time(self) -> str | None:
        return self._cache.last_update()
