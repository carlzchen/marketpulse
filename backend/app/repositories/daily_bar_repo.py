"""日线数据仓储实现（时序，复合主键 code+time）。"""

from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DailyBar
from app.repositories.base import SQLAlchemyRepository


class DailyBarRepository(SQLAlchemyRepository[DailyBar]):
    """stock_daily 表仓储（实现 DailyBarRepository 契约）。

    复合主键 (code, time)，不走基类按 id 查询。
    save_many 采用"整代码替换"语义：先删后插，保证重跑幂等
    （兼容 SQLite 与 PostgreSQL，AD §5.3）。
    """

    model = DailyBar

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def get_latest_bars(self, code: str, days: int) -> list[DailyBar]:
        result = await self._session.execute(
            select(DailyBar).where(DailyBar.code == code).order_by(DailyBar.time.desc()).limit(days)
        )
        return list(result.scalars().all())

    async def get_latest_seeds(self) -> list[DailyBar]:
        """每只股票最近一条（含 RSI 种子）：单查询，供批量盘中 RSI。"""
        max_time = (
            select(DailyBar.code, func.max(DailyBar.time).label("max_time"))
            .group_by(DailyBar.code)
            .subquery()
        )
        result = await self._session.execute(
            select(DailyBar).join(
                max_time,
                (DailyBar.code == max_time.c.code) & (DailyBar.time == max_time.c.max_time),
            )
        )
        return list(result.scalars().all())

    async def save_many(self, entities: list[DailyBar]) -> None:
        if not entities:
            return
        codes = {entity.code for entity in entities}
        await self._session.execute(delete(DailyBar).where(DailyBar.code.in_(codes)))
        self._session.add_all(entities)
        await self._session.commit()
