"""⑤ 持久化抽象层：仓储契约（Repository Pattern）。

实现基于 SQLAlchemy 2.0 ORM（阶段5）；未来迁移 PostgreSQL 时
业务层零改动（AC-8）。实体类型以类型参数 T 泛型化，与 ORM 解耦。
"""

from __future__ import annotations

from typing import Protocol, TypeVar, runtime_checkable

T = TypeVar("T")


@runtime_checkable
class BaseRepository(Protocol[T]):
    """基础 CRUD 契约。"""

    def get(self, id: int) -> T | None:
        """按主键查询。"""

    def list_all(self) -> list[T]:
        """查询全部。"""

    def save(self, entity: T) -> T:
        """新增或更新（按主键 upsert）。"""

    def delete(self, id: int) -> None:
        """按主键删除。"""


class FilterRepository(BaseRepository[T], Protocol[T]):
    """筛选方案仓储。"""

    def list_by_user(self, user_id: int) -> list[T]:
        """查询某用户全部方案。"""


class AlertRepository(BaseRepository[T], Protocol[T]):
    """定时提醒任务仓储。"""

    def list_by_user(self, user_id: int) -> list[T]:
        """查询某用户全部提醒任务。"""


class AlertResultRepository(BaseRepository[T], Protocol[T]):
    """定时提醒执行结果仓储。"""

    def list_by_alert(self, alert_id: int, limit: int = 30) -> list[T]:
        """查询某任务最近执行记录。"""


class DailyBarRepository(BaseRepository[T], Protocol[T]):
    """日线数据仓储（时序，预留分区键 code+time）。"""

    def get_latest_bars(self, code: str, days: int) -> list[T]:
        """查询某股票最近 N 个交易日 K 线。"""

    def save_many(self, entities: list[T]) -> None:
        """批量写入（盘后日线更新场景）。"""
