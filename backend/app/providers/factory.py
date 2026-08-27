"""数据源工厂：按配置返回 Provider 单例（AC-5：切换即配置）。

业务层只依赖 core/contracts.provider.DataProvider，
具体实现在此处统一装配。
"""

from __future__ import annotations

from functools import lru_cache

from app.config import get_settings
from app.core.contracts.provider import DataProvider
from app.providers.akshare_provider import AKShareProvider
from app.providers.ashare_provider import AshareProvider
from app.providers.tencent_provider import TencentProvider


@lru_cache
def get_provider() -> DataProvider:
    """根据 config.data_provider 返回对应 Provider。"""
    name = get_settings().data_provider.strip().lower()
    if name == "akshare":
        return AKShareProvider()
    if name == "ashare":
        return AshareProvider()
    if name == "tencent":
        return TencentProvider()
    raise ValueError(f"未知数据源: {name}（支持: akshare, ashare, tencent）")
