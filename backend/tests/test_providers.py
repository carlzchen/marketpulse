"""阶段2 验证：缓存/退避/字段映射/工厂（默认不依赖真实网络）。

真实网络冒烟测试通过 RUN_LIVE_TESTS=1 启用。
"""

from __future__ import annotations

import os
import time
from typing import Any

import pandas as pd  # type: ignore[import-untyped]
import pytest

from app.core.contracts.provider import KlineBar, Quote
from app.providers.akshare_provider import AKShareProvider
from app.providers.ashare_provider import AshareProvider
from app.providers.cache import BACKOFF_DELAYS, ProviderCache
from app.providers.errors import ProviderError
from app.providers.factory import get_provider
from app.providers.tencent_provider import TencentProvider
from app.providers.utils import normalize_a_share_symbol, to_float


def make_quote(**overrides: Any) -> Quote:
    base: dict[str, Any] = {
        "code": "600519",
        "name": "贵州茅台",
        "price": 1420.0,
        "change_pct": 2.15,
        "change_amt": 30.0,
        "turnover": 3.5,
        "vol_ratio": 4.0,
        "volume": 10000,
        "amount": 1.4e9,
        "amplitude": 3.0,
        "open": 1400.0,
        "high": 1430.0,
        "low": 1390.0,
        "prev_close": 1389.5,
        "updated_at": "2026-08-27T09:35:00+08:00",
    }
    base.update(overrides)
    return Quote(**base)  # type: ignore[typeddict-item]


def make_bar(**overrides: Any) -> KlineBar:
    base: dict[str, Any] = {
        "code": "600519",
        "date": "2026-08-26",
        "open": 1400.0,
        "high": 1430.0,
        "low": 1390.0,
        "close": 1420.0,
        "volume": 100000,
    }
    base.update(overrides)
    return KlineBar(**base)  # type: ignore[typeddict-item]


# ── 工具函数 ──────────────────────────────────────────────


def test_to_float_handles_dirty_values() -> None:
    assert to_float("-") == 0.0
    assert to_float(None) == 0.0
    assert to_float("3.50") == 3.5
    assert to_float(float("nan")) == 0.0


def test_normalize_symbol() -> None:
    assert normalize_a_share_symbol("600519") == "sh600519"
    assert normalize_a_share_symbol("000001") == "sz000001"
    assert normalize_a_share_symbol("300750") == "sz300750"
    assert normalize_a_share_symbol("830799") == "bj830799"


# ── 缓存与退避 ────────────────────────────────────────────


def test_cache_quotes_ttl_and_stale() -> None:
    cache = ProviderCache(quotes_ttl=0.05, kline_ttl=3600)
    assert cache.fresh_quotes() is None
    cache.set_quotes([make_quote()])
    assert cache.fresh_quotes() is not None
    time.sleep(0.06)
    assert cache.fresh_quotes() is None  # 已过期
    assert cache.stale_quotes() is not None  # 仍可取最后一次数据


def test_cache_backoff_progression() -> None:
    cache = ProviderCache(quotes_ttl=3600, kline_ttl=3600)
    assert cache.should_fetch() is True
    cache.record_failure()
    assert cache.should_fetch() is False
    assert cache.backoff_remaining() <= BACKOFF_DELAYS[0] + 0.01
    cache.record_success()
    assert cache.should_fetch() is True
    assert cache.backoff_remaining() == 0.0


def test_cache_kline_ttl() -> None:
    cache = ProviderCache(quotes_ttl=3600, kline_ttl=0.05)
    assert cache.fresh_kline("600519") is None
    cache.set_kline("600519", [make_bar()])
    assert cache.fresh_kline("600519") is not None
    time.sleep(0.06)
    assert cache.fresh_kline("600519") is None


# ── 字段映射（不联网）──────────────────────────────────────


def test_akshare_spot_mapping() -> None:
    df = pd.DataFrame(
        [
            {
                "代码": "600519",
                "名称": "贵州茅台",
                "最新价": 1420.0,
                "涨跌幅": 2.15,
                "涨跌额": 30.0,
                "换手率": 3.5,
                "量比": 4.0,
                "成交量": 123456,
                "成交额": 1.4e9,
                "振幅": 3.0,
                "今开": 1400.0,
                "最高": 1430.0,
                "最低": 1390.0,
                "昨收": 1389.5,
            },
            {
                "代码": "000001",
                "名称": "停牌股",
                "最新价": "-",
                "涨跌幅": "-",
                "涨跌额": "-",
                "换手率": "-",
                "量比": "-",
                "成交量": "-",
                "成交额": "-",
                "振幅": "-",
                "今开": "-",
                "最高": "-",
                "最低": "-",
                "昨收": "-",
            },
        ]
    )
    provider = AKShareProvider(quotes_ttl=0.05)
    quotes = provider._map_spot(df)  # noqa: SLF001  单元测试直接测私有映射
    assert len(quotes) == 2
    first = quotes[0]
    assert first["code"] == "600519"
    assert first["name"] == "贵州茅台"
    assert first["turnover"] == 3.5
    assert first["vol_ratio"] == 4.0
    assert first["volume"] == 123456
    assert first["updated_at"].startswith("2026-08-27")
    assert quotes[1]["price"] == 0.0  # 停牌股 '-' → 0


def test_akshare_hist_mapping() -> None:
    df = pd.DataFrame(
        [
            {
                "日期": "2026-08-25",
                "开盘": 1390.0,
                "最高": 1410.0,
                "最低": 1380.0,
                "收盘": 1399.0,
                "成交量": 90000,
            },
            {
                "日期": "2026-08-26",
                "开盘": 1400.0,
                "最高": 1430.0,
                "最低": 1390.0,
                "收盘": 1420.0,
                "成交量": 100000,
            },
        ]
    )
    provider = AKShareProvider()
    bars = provider._map_hist("600519", df, 15)  # noqa: SLF001
    assert len(bars) == 2
    assert bars[-1]["code"] == "600519"
    assert bars[-1]["date"] == "2026-08-26"
    assert bars[-1]["close"] == 1420.0


# ── 错误路径 ──────────────────────────────────────────────


def test_ashare_spot_raises_clear_error() -> None:
    provider = AshareProvider()
    with pytest.raises(ProviderError, match="不提供全市场实时快照"):
        provider.fetch_realtime_quotes()


def test_ashare_kline_raises_install_error() -> None:
    provider = AshareProvider()
    with pytest.raises(ProviderError, match="未安装"):
        provider.fetch_history_kline("600519")


# ── 工厂（AC-5 切换即配置）────────────────────────────────


def test_factory_returns_akshare_by_default() -> None:
    provider = get_provider()
    assert isinstance(provider, AKShareProvider)


def test_tencent_spot_mapping() -> None:
    """腾讯单行行情 → 统一 Quote（含换手率/量比，父亲核心字段）。"""
    line = (
        'v_sh600519="1~贵州茅台~600519~1292.30~1302.80~1304.00~24767~10210~14553'
        "~1292.30~70~1292.29~2~1292.27~1~1292.24~3~1292.01~2~1292.36~2~1292.37~8"
        "~1292.38~4~1292.50~16~1292.59~4~~20260827161455~-10.50~-0.81~1305.00~1288.00"
        "~1292.30/24767/3203715661~24767~320372~0.20~19.84~~1305.00~1288.00~1.30"
        '~16154.80~16154.80~6.43~1433.08~1172.52~0.83~44~1293.52~18.14~19.62";'
    )
    q = TencentProvider._parse_line(line, "2026-08-27T10:00:00+08:00")  # noqa: SLF001
    assert q is not None
    assert q["code"] == "600519"
    assert q["name"] == "贵州茅台"
    assert q["price"] == 1292.30
    assert q["change_pct"] == -0.81
    assert q["change_amt"] == -10.50
    assert q["turnover"] == 0.20  # 换手率
    assert q["vol_ratio"] == 0.83  # 量比
    assert q["volume"] == 24767
    assert q["amount"] == 3203715661.0  # 精确成交额（元）
    assert q["amplitude"] == 1.30
    assert q["open"] == 1304.00
    assert q["high"] == 1305.00
    assert q["low"] == 1288.00
    assert q["prev_close"] == 1302.80


def test_tencent_symbol_mapping() -> None:
    assert TencentProvider._to_symbol("600519") == "sh600519"  # noqa: SLF001
    assert TencentProvider._to_symbol("688981") == "sh688981"  # noqa: SLF001
    assert TencentProvider._to_symbol("000001") == "sz000001"  # noqa: SLF001
    assert TencentProvider._to_symbol("300750") == "sz300750"  # noqa: SLF001
    assert TencentProvider._to_symbol("920000") == "bj920000"  # noqa: SLF001


def test_tencent_bar_mapping() -> None:
    bar = TencentProvider._map_bar(
        "600519", ["2026-08-26", "1400", "1420", "1430", "1390", "100000"]
    )  # noqa: SLF001
    assert bar["date"] == "2026-08-26"
    assert bar["open"] == 1400.0
    assert bar["close"] == 1420.0
    assert bar["high"] == 1430.0
    assert bar["low"] == 1390.0
    assert bar["volume"] == 100000


def test_factory_returns_tencent_via_config(monkeypatch) -> None:
    """仅改配置 DATA_PROVIDER=tencent，工厂返回腾讯实现。"""
    get_provider.cache_clear()
    monkeypatch.setenv("DATA_PROVIDER", "tencent")
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        assert isinstance(get_provider(), TencentProvider)
    finally:
        get_settings.cache_clear()
        get_provider.cache_clear()


def test_factory_switches_via_config(monkeypatch) -> None:
    """仅改配置 DATA_PROVIDER=ashare，工厂返回不同实现（业务层零改动）。"""
    get_provider.cache_clear()
    monkeypatch.setenv("DATA_PROVIDER", "ashare")
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        provider = get_provider()
        assert isinstance(provider, AshareProvider)
    finally:
        get_settings.cache_clear()
        get_provider.cache_clear()


# ── 真实网络冒烟（默认跳过）────────────────────────────────


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_TESTS") != "1", reason="需要真实网络（RUN_LIVE_TESTS=1 启用）"
)
def test_live_akshare_spot() -> None:
    provider = AKShareProvider(quotes_ttl=0.01)
    quotes = provider.fetch_realtime_quotes()
    assert len(quotes) > 1000, f"预期全市场数千只，实际 {len(quotes)}"
    assert quotes[0]["code"] and quotes[0]["name"]


@pytest.mark.skipif(
    os.environ.get("RUN_LIVE_TESTS") != "1", reason="需要真实网络（RUN_LIVE_TESTS=1 启用）"
)
def test_live_akshare_hist() -> None:
    provider = AKShareProvider()
    bars = provider.fetch_history_kline("600519", days=15)
    assert len(bars) > 0
    assert bars[-1]["date"]
