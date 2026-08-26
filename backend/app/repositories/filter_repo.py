"""筛选方案仓储实现。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Filter
from app.repositories.base import SQLAlchemyRepository


class FilterRepository(SQLAlchemyRepository[Filter]):
    """filters 表仓储（实现 FilterRepository 契约）。"""

    model = Filter

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def list_by_user(self, user_id: int) -> list[Filter]:
        result = await self._session.execute(select(Filter).where(Filter.user_id == user_id))
        return list(result.scalars().all())
