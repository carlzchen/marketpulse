"""数据源缓存与退避：避免高频请求免费源被限流（AD §3.1）。

- 实时快照：内存缓存，TTL = 轮询间隔（3~5s）
- 历史 K 线：内存缓存，TTL = 24h
- 连续失败：指数退避（1s→2s→5s→10s→30s），退避期内返回最后一次有效数据
"""

from __future__ import annotations

import threading
import time

from app.core.contracts.provider import KlineBar, Quote

# 指数退避延迟序列（秒），超过后封顶 30s
BACKOFF_DELAYS = (1, 2, 5, 10, 30)


def _backoff_delay(fail_count: int) -> float:
    return BACKOFF_DELAYS[min(fail_count - 1, len(BACKOFF_DELAYS) - 1)]


class ProviderCache:
    """线程安全的 Provider 缓存（AKShare 为同步库，可能并发调用）。"""

    def __init__(self, quotes_ttl: float, kline_ttl: float) -> None:
        self._lock = threading.Lock()
        self._quotes_ttl = quotes_ttl
        self._kline_ttl = kline_ttl
        self._quotes: list[Quote] | None = None
        self._quotes_ts: float | None = None
        self._kline: dict[str, tuple[float, list[KlineBar]]] = {}
        self._fail_count = 0
        self._next_attempt = 0.0

    # ── 实时快照 ─────────────────────────────────────────
    def fresh_quotes(self) -> list[Quote] | None:
        """返回未过期快照；无或已过期则 None。"""
        with self._lock:
            if self._quotes is None or self._quotes_ts is None:
                return None
            if time.monotonic() - self._quotes_ts <= self._quotes_ttl:
                return self._quotes
            return None

    def stale_quotes(self) -> list[Quote] | None:
        """返回最后一次有效快照（可能已过期，供降级展示）。"""
        with self._lock:
            return self._quotes

    def set_quotes(self, quotes: list[Quote]) -> None:
        with self._lock:
            self._quotes = quotes
            self._quotes_ts = time.monotonic()

    # ── 历史 K 线 ────────────────────────────────────────
    def fresh_kline(self, code: str) -> list[KlineBar] | None:
        with self._lock:
            entry = self._kline.get(code)
            if entry is None:
                return None
            ts, bars = entry
            if time.monotonic() - ts <= self._kline_ttl:
                return bars
            return None

    def set_kline(self, code: str, bars: list[KlineBar]) -> None:
        with self._lock:
            self._kline[code] = (time.monotonic(), bars)

    # ── 退避状态 ─────────────────────────────────────────
    def should_fetch(self) -> bool:
        """是否已过退避期，允许发起新请求。"""
        with self._lock:
            return time.monotonic() >= self._next_attempt

    def backoff_remaining(self) -> float:
        """剩余退避秒数（用于日志）。"""
        with self._lock:
            return max(0.0, self._next_attempt - time.monotonic())

    def record_success(self) -> None:
        with self._lock:
            self._fail_count = 0
            self._next_attempt = 0.0

    def record_failure(self) -> None:
        with self._lock:
            self._fail_count += 1
            self._next_attempt = time.monotonic() + _backoff_delay(self._fail_count)
