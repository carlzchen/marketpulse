"""AKShare 数据源实现（免费源，东方财富 EastMoney）。

- 实时快照：ak.stock_zh_a_spot_em()（一次调用返回全市场 5000+ 只）
- 历史 K 线：ak.stock_zh_a_hist()
AKShare 为同步库，异步环境请通过 asyncio.to_thread 调用。
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

import akshare as ak  # type: ignore[import-untyped]
import pandas as pd  # type: ignore[import-untyped]

from app.config import get_settings
from app.core.contracts.provider import KlineBar, Quote
from app.providers.cache import ProviderCache
from app.providers.errors import ProviderError
from app.providers.utils import to_float, to_int

logger = logging.getLogger(__name__)

# 历史 K 线缓存 24h
KLINE_TTL_SECONDS = 24 * 3600


class AKShareProvider:
    """东方财富免费数据源实现（满足 DataProvider 契约）。"""

    name = "akshare"

    def __init__(
        self,
        quotes_ttl: float | None = None,
        kline_ttl: float = KLINE_TTL_SECONDS,
    ) -> None:
        settings = get_settings()
        self._cache = ProviderCache(
            quotes_ttl=quotes_ttl if quotes_ttl is not None else float(settings.poll_seconds),
            kline_ttl=kline_ttl,
        )

    # ── 实时快照 ─────────────────────────────────────────
    def fetch_realtime_quotes(self) -> list[Quote]:
        """全市场实时快照；优先返回缓存，退避期内降级返回过期数据。"""
        cached = self._cache.fresh_quotes()
        if cached is not None:
            return cached
        if not self._cache.should_fetch():
            stale = self._cache.stale_quotes()
            if stale is not None:
                logger.warning(
                    "数据源退避中（剩余 %.1fs），返回过期快照", self._cache.backoff_remaining()
                )
                return stale
            raise ProviderError("数据源退避中且无缓存数据")
        try:
            df = ak.stock_zh_a_spot_em()
            quotes = self._map_spot(df)
            self._cache.set_quotes(quotes)
            self._cache.record_success()
            logger.info("快照获取成功: %d 只", len(quotes))
            return quotes
        except Exception as exc:  # 网络/解析异常一律进入退避
            self._cache.record_failure()
            stale = self._cache.stale_quotes()
            if stale is not None:
                logger.warning("快照获取失败，返回过期快照: %s", exc)
                return stale
            raise ProviderError(f"快照获取失败: {exc}") from exc

    def _map_spot(self, df: pd.DataFrame) -> list[Quote]:
        """东方财富 spot 列 → 统一 Quote（'-'/NaN 视为 0）。"""
        rows: list[Quote] = []
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        for _, row in df.iterrows():
            code = str(row.get("代码", "")).strip()
            if not code:
                continue
            quote: Quote = {
                "code": code,
                "name": str(row.get("名称", "")),
                "price": to_float(row.get("最新价")),
                "change_pct": to_float(row.get("涨跌幅")),
                "change_amt": to_float(row.get("涨跌额")),
                "turnover": to_float(row.get("换手率")),
                "vol_ratio": to_float(row.get("量比")),
                "volume": to_int(row.get("成交量")),
                "amount": to_float(row.get("成交额")),
                "amplitude": to_float(row.get("振幅")),
                "open": to_float(row.get("今开")),
                "high": to_float(row.get("最高")),
                "low": to_float(row.get("最低")),
                "prev_close": to_float(row.get("昨收")),
                "updated_at": now,
            }
            rows.append(quote)
        return rows

    # ── 历史 K 线 ────────────────────────────────────────
    def fetch_history_kline(
        self, code: str, period: str = "daily", days: int = 15
    ) -> list[KlineBar]:
        """单只股票历史 K 线（24h 缓存）。"""
        cached = self._cache.fresh_kline(code)
        if cached is not None:
            return cached
        try:
            start = (date.today() - timedelta(days=days * 2 + 15)).strftime("%Y%m%d")
            end = date.today().strftime("%Y%m%d")
            df = ak.stock_zh_a_hist(
                symbol=code, period=period, start_date=start, end_date=end, adjust="qfq"
            )
            bars = self._map_hist(code, df, days)
            self._cache.set_kline(code, bars)
            return bars
        except Exception as exc:
            raise ProviderError(f"K 线获取失败 code={code}: {exc}") from exc

    def _map_hist(self, code: str, df: pd.DataFrame, days: int) -> list[KlineBar]:
        """东方财富 hist 列 → 统一 KlineBar，仅保留最近 days 根。"""
        bars: list[KlineBar] = []
        for _, row in df.iterrows():
            date_str = str(row.get("日期", "")).strip()
            if not date_str:
                continue
            bar: KlineBar = {
                "code": code,
                "date": date_str[:10],
                "open": to_float(row.get("开盘")),
                "high": to_float(row.get("最高")),
                "low": to_float(row.get("最低")),
                "close": to_float(row.get("收盘")),
                "volume": to_int(row.get("成交量")),
            }
            bars.append(bar)
        return bars[-days:]

    # ── 健康检查 ─────────────────────────────────────────
    def health_check(self) -> bool:
        """有新鲜缓存即认为健康；否则做一次轻量 K 线探测。"""
        if self._cache.fresh_quotes() is not None:
            return True
        try:
            start = (date.today() - timedelta(days=3)).strftime("%Y%m%d")
            end = date.today().strftime("%Y%m%d")
            ak.stock_zh_a_hist(symbol="000001", period="daily", start_date=start, end_date=end)
            return True
        except Exception:
            return False
