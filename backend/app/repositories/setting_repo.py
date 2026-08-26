"""用户设置仓储实现。"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Setting
from app.repositories.base import SQLAlchemyRepository


class SettingRepository(SQLAlchemyRepository[Setting]):
    """settings 表仓储（实现 SettingRepository 契约）。"""

    model = Setting

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def get_by_user(self, user_id: int) -> Setting | None:
        return await self._session.get(Setting, user_id)
