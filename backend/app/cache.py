"""行情内存缓存（AD §4.2）：全市场快照 + 更新时间 + 增量 diff。

数据在内存，5 秒一轮全量轮询时开销 O(1) 读取；diff 供 WS 增量推送。
"""

from __future__ import annotations

import threading
from typing import Any, cast

from app.core.contracts.provider import Quote

# 参与增量 diff 的行情字段（updated_at 为批次时间戳，不计入比较）
_DIFF_FIELDS = (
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


def _val(quote: Quote, field: str) -> Any:
    return cast(Any, quote).get(field)


class MarketCache:
    """线程安全的行情缓存（读写均加锁）。"""

    def __init__(self) -> None:
        self._quotes: dict[str, Quote] = {}
        self._last_update: str | None = None
        self._lock = threading.Lock()

    def update(self, quotes: list[Quote]) -> dict[str, Quote]:
        """批量更新快照；返回实际发生变化的行（供 WS 增量推送）。"""
        changed: dict[str, Quote] = {}
        with self._lock:
            for q in quotes:
                code = q["code"]
                old = self._quotes.get(code)
                if old is None or any(_val(q, f) != _val(old, f) for f in _DIFF_FIELDS):
                    self._quotes[code] = q
                    changed[code] = q
            if quotes:
                self._last_update = quotes[0]["updated_at"]
        return changed

    def snapshot(self) -> list[Quote]:
        with self._lock:
            return list(self._quotes.values())

    def get(self, code: str) -> Quote | None:
        with self._lock:
            return self._quotes.get(code)

    def last_update(self) -> str | None:
        with self._lock:
            return self._last_update

    def size(self) -> int:
        with self._lock:
            return len(self._quotes)

    def clear(self) -> None:
        """清空缓存（测试隔离 / 管理操作）。"""
        with self._lock:
            self._quotes.clear()
            self._last_update = None


market_cache = MarketCache()
