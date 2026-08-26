"""① 数据源抽象层：统一行情/K线数据结构与数据源接口。

所有数据源实现（AKShare/Ashare/Wind/TickDB）必须满足本契约，
业务层只依赖本模块，切换数据源仅需修改配置（AC-5）。
"""

from __future__ import annotations

from typing import Protocol, TypedDict, runtime_checkable


class Quote(TypedDict):
    """统一行情 DTO（各数据源适配后输出此结构）。"""

    code: str  # 6 位股票代码
    name: str  # 股票简称
    price: float  # 最新价
    change_pct: float  # 涨跌幅 %
    change_amt: float  # 涨跌额
    turnover: float  # 换手率 %
    vol_ratio: float  # 量比
    volume: int  # 成交量（手）
    amount: float  # 成交额（元）
    amplitude: float  # 振幅 %
    open: float  # 今开
    high: float  # 最高
    low: float  # 最低
    prev_close: float  # 昨收
    updated_at: str  # 数据时间（ISO 格式）


class KlineBar(TypedDict):
    """统一 K 线 DTO。"""

    code: str  # 6 位股票代码
    date: str  # 'YYYY-MM-DD'
    open: float
    high: float
    low: float
    close: float
    volume: int


@runtime_checkable
class DataProvider(Protocol):
    """数据源契约：所有 Provider 必须实现以下方法。"""

    name: str  # 数据源标识，用于日志/监控，如 "akshare"

    def fetch_realtime_quotes(self) -> list[Quote]:
        """拉取全市场实时快照（5000+ 只）。"""

    def fetch_history_kline(
        self, code: str, period: str = "daily", days: int = 15
    ) -> list[KlineBar]:
        """拉取单只股票的历史 K 线。"""

    def health_check(self) -> bool:
        """数据源连通性检查。"""
