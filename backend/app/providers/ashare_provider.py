"""Ashare 数据源实现（备选，仅提供历史 K 线）。

Ashare（https://github.com/mpquant/Ashare）为免费源，**不提供全市场实时快照**，
故实时行情仍使用 AKShare；本实现用于"备用源 + 历史数据"场景（AD §3.1）。

安装：pip install Ashare，或从 GitHub 下载 Ashare.py 放入项目根目录。
"""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd  # type: ignore[import-untyped]

from app.core.contracts.provider import KlineBar, Quote
from app.providers.cache import ProviderCache
from app.providers.errors import ProviderError
from app.providers.utils import normalize_a_share_symbol, to_float, to_int

logger = logging.getLogger(__name__)

KLINE_TTL_SECONDS = 24 * 3600


class AshareProvider:
    """Ashare 数据源实现（备选）。"""

    name = "ashare"

    def __init__(self, kline_ttl: float = KLINE_TTL_SECONDS) -> None:
        self._cache = ProviderCache(quotes_ttl=3600.0, kline_ttl=kline_ttl)

    def fetch_realtime_quotes(self) -> list[Quote]:
        raise ProviderError("Ashare 数据源不提供全市场实时快照；请将 data_provider 保持为 akshare")

    def fetch_history_kline(
        self, code: str, period: str = "daily", days: int = 15
    ) -> list[KlineBar]:
        cached = self._cache.fresh_kline(code)
        if cached is not None:
            return cached
        try:
            import importlib

            ashare_module = importlib.import_module("Ashare")
            get_price = ashare_module.get_price
        except (ImportError, AttributeError) as exc:
            raise ProviderError(
                "Ashare 未安装：pip install Ashare 或从 GitHub 下载 Ashare.py"
            ) from exc
        try:
            df = get_price(normalize_a_share_symbol(code), frequency="1d", count=days)
            bars = self._map_hist(df, code, days)
            self._cache.set_kline(code, bars)
            return bars
        except Exception as exc:
            raise ProviderError(f"Ashare K 线获取失败 code={code}: {exc}") from exc

    def _map_hist(self, df: pd.DataFrame, code: str, days: int) -> list[KlineBar]:
        bars: list[KlineBar] = []
        for index, row in df.iterrows():
            date_str = self._index_to_date(index)
            bar: KlineBar = {
                "code": code,
                "date": date_str,
                "open": to_float(row.get("open")),
                "high": to_float(row.get("high")),
                "low": to_float(row.get("low")),
                "close": to_float(row.get("close")),
                "volume": to_int(row.get("volume")),
            }
            bars.append(bar)
        return bars[-days:]

    @staticmethod
    def _index_to_date(index: Any) -> str:
        if hasattr(index, "strftime"):
            return str(index.strftime("%Y-%m-%d"))
        return str(index)[:10]

    def health_check(self) -> bool:
        # 备选源：安装后可通过单只 K 线探测；未安装视为不健康
        return False
