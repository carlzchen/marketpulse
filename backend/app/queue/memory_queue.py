"""内存队列实现（MVP）：asyncio.Queue（AD §4.1）。"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from app.core.contracts.provider import Quote


class InMemoryPipeline:
    """进程内队列管道（实现 Pipeline 契约）。"""

    def __init__(self, maxsize: int = 10) -> None:
        self._queue: asyncio.Queue[list[Quote]] = asyncio.Queue(maxsize=maxsize)

    async def publish(self, items: list[Quote]) -> None:
        await self._queue.put(items)

    async def consume(self) -> AsyncIterator[list[Quote]]:
        while True:
            yield await self._queue.get()
