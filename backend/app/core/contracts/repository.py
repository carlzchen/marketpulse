"""⑤ 持久化抽象层：仓储契约（Repository Pattern）。

实现基于 SQLAlchemy 2.0 ORM（异步）；未来迁移 PostgreSQL 时
业务层零改动（AC-8）。实体类型以类型参数 T 泛型化，与 ORM 解耦。
"""

from __future__ import annotations

from typing import Protocol, TypeVar, runtime_checkable

T = TypeVar("T")


@runtime_checkable
class BaseRepository(Protocol[T]):
    """基础 CRUD 契约（异步）。"""

    async def get(self, id: int) -> T | None:
        """按主键查询。"""

    async def list_all(self) -> list[T]:
        """查询全部。"""

    async def save(self, entity: T) -> T:
        """新增或更新（按主键 upsert）。"""

    async def delete(self, id: int) -> None:
        """按主键删除。"""


class FilterRepository(BaseRepository[T], Protocol[T]):
    """筛选方案仓储。"""

    async def list_by_user(self, user_id: int) -> list[T]:
        """查询某用户全部方案。"""


class AlertRepository(BaseRepository[T], Protocol[T]):
    """定时提醒任务仓储。"""

    async def list_by_user(self, user_id: int) -> list[T]:
        """查询某用户全部提醒任务。"""


class AlertResultRepository(BaseRepository[T], Protocol[T]):
    """定时提醒执行结果仓储。"""

    async def list_by_alert(self, alert_id: int, limit: int = 30) -> list[T]:
        """查询某任务最近执行记录。"""


class DailyBarRepository(Protocol[T]):
    """日线数据仓储（时序，预留分区键 code+time，复合主键不走 BaseRepository）。"""

    async def get_latest_bars(self, code: str, days: int) -> list[T]:
        """查询某股票最近 N 个交易日 K 线（含 RSI 种子）。"""

    async def get_latest_seeds(self) -> list[T]:
        """查询所有股票最近一条（含 RSI 种子），用于批量盘中 RSI 计算。"""

    async def save_many(self, entities: list[T]) -> None:
        """批量写入（盘后日线更新场景）。"""


class SettingRepository(Protocol[T]):
    """用户设置仓储（主键为 user_id）。"""

    async def get_by_user(self, user_id: int) -> T | None:
        """按用户查询设置。"""

    async def save(self, entity: T) -> T:
        """新增或更新设置。"""
