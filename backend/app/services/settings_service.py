"""用户设置业务服务。"""

from __future__ import annotations

from app.core.contracts.repository import SettingRepository
from app.db.models import Setting


class SettingsService:
    """设置服务（构造注入仓储）。"""

    def __init__(self, repo: SettingRepository[Setting]) -> None:
        self._repo = repo

    async def get_settings(self, user_id: int) -> Setting:
        """查询设置；不存在则按默认值创建（惰性初始化）。"""
        setting = await self._repo.get_by_user(user_id)
        if setting is None:
            setting = await self._repo.save(Setting(user_id=user_id))
        return setting

    async def update_settings(self, user_id: int, **fields: object) -> Setting:
        """更新设置（仅应用已知字段）。"""
        setting = await self._repo.get_by_user(user_id)
        if setting is None:
            setting = Setting(user_id=user_id)
        for key, value in fields.items():
            if hasattr(setting, key):
                setattr(setting, key, value)
        return await self._repo.save(setting)
