"""队列抽象：采集与消费解耦（AD §4）。

MVP 用进程内 asyncio.Queue；未来替换 Redis Streams 时业务层不变。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol, runtime_checkable

from app.core.contracts.provider import Quote


@runtime_checkable
class Pipeline(Protocol):
    """行情管道契约。"""

    async def publish(self, items: list[Quote]) -> None:
        """发布一批行情。"""

    def consume(self) -> AsyncIterator[list[Quote]]:
        """持续消费行情批次（异步生成器）。"""
