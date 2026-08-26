"""定时提醒任务仓储实现。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Alert
from app.repositories.base import SQLAlchemyRepository


class AlertRepository(SQLAlchemyRepository[Alert]):
    """alerts 表仓储（实现 AlertRepository 契约）。"""

    model = Alert

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def list_by_user(self, user_id: int) -> list[Alert]:
        result = await self._session.execute(select(Alert).where(Alert.user_id == user_id))
        return list(result.scalars().all())
