"""通用 SQLAlchemy 异步仓储基类（⑤ 持久化抽象层实现）。

ORM 模型即实体；注入 AsyncSession，提交由仓储内部完成（MVP 简洁优先）。
"""

from __future__ import annotations

from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base

ModelT = TypeVar("ModelT", bound=Base)


class SQLAlchemyRepository(Generic[ModelT]):
    """单表 CRUD 基类。"""

    model: type[ModelT]

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, id: int) -> ModelT | None:
        return await self._session.get(self.model, id)

    async def list_all(self) -> list[ModelT]:
        result = await self._session.execute(select(self.model))
        return list(result.scalars().all())

    async def save(self, entity: ModelT) -> ModelT:
        self._session.add(entity)
        await self._session.commit()
        await self._session.refresh(entity)
        return entity

    async def delete(self, id: int) -> None:
        entity = await self._session.get(self.model, id)
        if entity is not None:
            await self._session.delete(entity)
            await self._session.commit()
