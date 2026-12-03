"""Per-pod queue: admitted requests that have NOT been sent to the engine yet.

Two queues exist on purpose:
  * this queue holds *requests*: the gateway can still prioritize, expire or evict them
  * vLLM's waiting queue holds *tokens* it already accepted; it can't say no

We drain into the engine only while its `waiting` count is low, so priority
decisions stay with us and per-step scheduling stays with the engine.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from control.types import Request

DRAIN_WHEN_ENGINE_WAITING_BELOW = 2


@dataclass(order=True)
class QueueItem:
    priority: int  # 0 = interactive, 1 = batch
    enqueued_at: float
    request: Request = field(compare=False)
    cancelled: asyncio.Event = field(default_factory=asyncio.Event, compare=False)


class PodQueue:
    """Priority queue for one worker. Expired or cancelled items are evicted, not sent."""

    def __init__(self, worker_id: str) -> None:
        self.worker_id = worker_id

    def put(self, item: QueueItem) -> None:
        raise NotImplementedError  # M4

    async def next_ready(self, engine_waiting: int) -> QueueItem | None:
        """Pop the highest-priority live item when the engine has room; evict ghosts on the way."""
        raise NotImplementedError  # M4

    def depth(self) -> int:
        raise NotImplementedError  # M4
