"""定时提醒执行结果仓储实现。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AlertResult
from app.repositories.base import SQLAlchemyRepository


class AlertResultRepository(SQLAlchemyRepository[AlertResult]):
    """alert_results 表仓储（实现 AlertResultRepository 契约）。"""

    model = AlertResult

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def list_by_alert(self, alert_id: int, limit: int = 30) -> list[AlertResult]:
        result = await self._session.execute(
            select(AlertResult)
            .where(AlertResult.alert_id == alert_id)
            .order_by(AlertResult.executed_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
