"""筛选业务服务：预设与自定义方案走同一引擎（AC-7）。"""

from __future__ import annotations

from typing import Any

from app.cache import MarketCache
from app.core.contracts.filter import FilterEngine, RuleGroup
from app.core.contracts.provider import Quote
from app.core.contracts.repository import FilterRepository
from app.db.models import Filter
from app.filters.presets import find_preset, get_presets


class FilterService:
    """筛选服务（构造注入引擎/仓储/缓存，便于测试）。"""

    def __init__(
        self,
        engine: FilterEngine,
        repo: FilterRepository[Filter],
        market: MarketCache,
    ) -> None:
        self._engine = engine
        self._repo = repo
        self._market = market

    def get_presets(self) -> list[dict[str, Any]]:
        """内置预设方案。"""
        return get_presets()

    def run_filter(
        self,
        groups: list[RuleGroup] | None = None,
        preset_id: str | None = None,
        quotes: list[Quote] | None = None,
    ) -> list[Quote]:
        """执行筛选：可传预设 id 或自定义条件组；默认基于最新快照。"""
        if preset_id is not None:
            preset = find_preset(preset_id)
            if preset is None:
                raise ValueError(f"未知预设方案: {preset_id}")
            groups = preset["groups"]
        source = quotes if quotes is not None else self._market.snapshot()
        return self._engine.filter_batch(source, groups or [])

    async def save_custom_filter(self, user_id: int, name: str, groups: list[RuleGroup]) -> Filter:
        """保存自定义方案。"""
        return await self._repo.save(Filter(user_id=user_id, name=name, groups_json=groups))

    async def get_user_filters(self, user_id: int) -> list[Filter]:
        """某用户全部自定义方案。"""
        return await self._repo.list_by_user(user_id)

    async def delete_filter(self, filter_id: int) -> None:
        """删除自定义方案。"""
        await self._repo.delete(filter_id)
