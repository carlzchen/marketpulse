"""腾讯行情数据源实现（Tencent qt.gtimg.cn，备选源）。

东财（EastMoney）在部分网络环境不可达（如本地代理/公司网络），
腾讯免费行情接口字段齐全（含换手率/量比，父亲核心需求字段），
作为 akshare 之外的备选数据源（AC-5：仅改配置即可切换）。

- 实时快照：https://qt.gtimg.cn/q=sh600519,sz000001,...（批量，GBK 编码）
- 历史 K 线：https://web.ifzq.gtimg.cn/appstock/app/fqkline/get（前复权日线）
- 代码列表：复用 akshare.stock_info_a_code_name()（仅列表，缓存一天）

同步库，异步环境请通过 asyncio.to_thread 调用（同 AKShareProvider）。
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

import requests

from app.config import get_settings
from app.core.contracts.provider import KlineBar, Quote
from app.providers.cache import ProviderCache
from app.providers.errors import ProviderError
from app.providers.utils import to_float, to_int

logger = logging.getLogger(__name__)

KLINE_TTL_SECONDS = 24 * 3600
LIST_TTL_SECONDS = 24 * 3600  # 全市场代码列表缓存一天
BATCH_SIZE = 60  # 单次批量请求股票数（URL 长度安全）
MAX_WORKERS = 8  # 并发拉取线程数

# 腾讯实时行情字段下标（'~' 分隔，字段定义见腾讯行情接口约定）
_F_PRICE = 3  # 最新价
_F_PREV_CLOSE = 4  # 昨收
_F_OPEN = 5  # 今开
_F_VOLUME = 6  # 成交量（手）
_F_CHANGE_AMT = 31  # 涨跌额
_F_CHANGE_PCT = 32  # 涨跌幅 %
_F_HIGH = 33  # 最高
_F_LOW = 34  # 最低
_F_TURNOVER = 38  # 换手率 %
_F_AMPLITUDE = 43  # 振幅 %
_F_VOL_RATIO = 49  # 量比


class TencentProvider:
    """腾讯免费数据源实现（满足 DataProvider 契约）。"""

    name = "tencent"

    def __init__(
        self,
        quotes_ttl: float | None = None,
        kline_ttl: float = KLINE_TTL_SECONDS,
        list_ttl: float = LIST_TTL_SECONDS,
    ) -> None:
        settings = get_settings()
        self._cache = ProviderCache(
            quotes_ttl=quotes_ttl if quotes_ttl is not None else float(settings.poll_seconds),
            kline_ttl=kline_ttl,
        )
        self._list_ttl = list_ttl
        self._symbols: list[str] | None = None
        self._symbols_ts = 0.0

    # ── 实时快照 ─────────────────────────────────────────
    def fetch_realtime_quotes(self) -> list[Quote]:
        """全市场实时快照（并发批量拉取）；缓存/退避同 AKShareProvider。"""
        cached = self._cache.fresh_quotes()
        if cached is not None:
            return cached
        if not self._cache.should_fetch():
            stale = self._cache.stale_quotes()
            if stale is not None:
                logger.warning(
                    "腾讯源退避中（剩余 %.1fs），返回过期快照", self._cache.backoff_remaining()
                )
                return stale
            raise ProviderError("数据源退避中且无缓存数据")
        try:
            symbols = self._get_symbols()
            quotes = self._fetch_all(symbols)
            if not quotes:
                raise ProviderError("腾讯源返回空快照")
            self._cache.set_quotes(quotes)
            self._cache.record_success()
            logger.info("腾讯快照获取成功: %d 只", len(quotes))
            return quotes
        except Exception as exc:  # 网络/解析异常一律进入退避
            self._cache.record_failure()
            stale = self._cache.stale_quotes()
            if stale is not None:
                logger.warning("腾讯快照获取失败，返回过期快照: %s", exc)
                return stale
            raise ProviderError(f"腾讯快照获取失败: {exc}") from exc

    # ── 历史 K 线 ────────────────────────────────────────
    def fetch_history_kline(
        self, code: str, period: str = "daily", days: int = 15
    ) -> list[KlineBar]:
        """单只股票历史 K 线（24h 缓存）。"""
        cached = self._cache.fresh_kline(code)
        if cached is not None:
            return cached
        try:
            symbol = self._to_symbol(code)
            # 腾讯前复权日线；days*2+15 保证覆盖真实交易日
            url = (
                "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
                f"?param={symbol},day,,,{days * 2 + 15},qfq"
            )
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            data = resp.json().get("data", {}).get(symbol, {})
            raw = data.get("qfqday") or data.get("day") or []
            bars = [self._map_bar(code, k) for k in raw][-days:]
            self._cache.set_kline(code, bars)
            return bars
        except Exception as exc:
            raise ProviderError(f"腾讯 K 线获取失败 code={code}: {exc}") from exc

    # ── 健康检查 ─────────────────────────────────────────
    def health_check(self) -> bool:
        """有新鲜缓存即健康；否则做一次轻量行情探测。"""
        if self._cache.fresh_quotes() is not None:
            return True
        try:
            resp = requests.get("https://qt.gtimg.cn/q=sh600519", timeout=6)
            return resp.status_code == 200 and '="' in resp.text
        except Exception:
            return False

    # ── 内部实现 ─────────────────────────────────────────
    def _get_symbols(self) -> list[str]:
        """全 A 股代码列表（缓存一天；复用 akshare 的列表接口）。"""
        if self._symbols is not None and time.monotonic() - self._symbols_ts < self._list_ttl:
            return self._symbols
        import akshare as ak  # type: ignore[import-untyped]

        df = ak.stock_info_a_code_name()
        symbols = [self._to_symbol(str(c).strip().zfill(6)) for c in df["code"]]
        self._symbols = symbols
        self._symbols_ts = time.monotonic()
        logger.info("腾讯源代码列表已加载: %d 只", len(symbols))
        return symbols

    def _fetch_all(self, symbols: list[str]) -> list[Quote]:
        """并发批量拉取全市场行情。"""
        quotes: list[Quote] = []
        batches = [symbols[i : i + BATCH_SIZE] for i in range(0, len(symbols), BATCH_SIZE)]
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {pool.submit(self._fetch_batch, b): b for b in batches}
            for future in as_completed(futures):
                try:
                    quotes.extend(future.result())
                except Exception:
                    logger.warning("腾讯批量拉取失败（跳过一批 %d 只）", len(futures[future]))
        return quotes

    @staticmethod
    def _fetch_batch(symbols: list[str]) -> list[Quote]:
        url = "https://qt.gtimg.cn/q=" + ",".join(symbols)
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        text = resp.content.decode("gbk", errors="replace")
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        out: list[Quote] = []
        for line in text.split(";"):
            if '="' not in line:
                continue
            quote = TencentProvider._parse_line(line, now)
            if quote is not None:
                out.append(quote)
        return out

    @staticmethod
    def _parse_line(line: str, now: str) -> Quote | None:
        """解析单行 `v_sh600519="1~名称~代码~..."` 为统一 Quote。"""
        try:
            payload = line.split('="', 1)[1]
            if payload.endswith('"'):
                payload = payload[:-1]
            f = payload.split("~")
            if len(f) <= _F_VOL_RATIO:
                return None
            code = f[2].strip()
            if not code:
                return None
            quote: Quote = {
                "code": code,
                "name": f[1],
                "price": to_float(f[_F_PRICE]),
                "change_pct": to_float(f[_F_CHANGE_PCT]),
                "change_amt": to_float(f[_F_CHANGE_AMT]),
                "turnover": to_float(f[_F_TURNOVER]),
                "vol_ratio": to_float(f[_F_VOL_RATIO]),
                "volume": to_int(f[_F_VOLUME]),
                "amount": TencentProvider._amount(f),
                "amplitude": to_float(f[_F_AMPLITUDE]),
                "open": to_float(f[_F_OPEN]),
                "high": to_float(f[_F_HIGH]),
                "low": to_float(f[_F_LOW]),
                "prev_close": to_float(f[_F_PREV_CLOSE]),
                "updated_at": now,
            }
            return quote
        except Exception:
            return None

    @staticmethod
    def _amount(f: list[str]) -> float:
        """成交额（元）：优先取 f[35] 的精确值，兜底 f[37]（万元）。"""
        try:
            parts = f[35].split("/")
            if len(parts) >= 3:
                return to_float(parts[2])
        except (IndexError, AttributeError):
            pass
        return to_float(f[37]) * 10000

    @staticmethod
    def _map_bar(code: str, k: list[str]) -> KlineBar:
        """腾讯 K 线字段顺序：date, open, close, high, low, volume。"""
        bar: KlineBar = {
            "code": code,
            "date": str(k[0]),
            "open": to_float(k[1]),
            "close": to_float(k[2]),
            "high": to_float(k[3]),
            "low": to_float(k[4]),
            "volume": to_int(k[5]),
        }
        return bar

    @staticmethod
    def _to_symbol(code: str) -> str:
        """6 位代码 → 腾讯符号（sh/sz/bj 前缀）。"""
        if code.startswith("92"):
            return "bj" + code  # 北交所
        if code.startswith("6"):
            return "sh" + code  # 沪主板/科创板
        if code.startswith(("0", "3")):
            return "sz" + code  # 深主板/创业板
        return "bj" + code  # 兜底（北交所老代码）
