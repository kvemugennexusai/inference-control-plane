"""Admission: should this request enter the system right now?

Order matters (cheapest and most "honest" first):
  1. tenant_tokens   -> 429, never overflows (overflowing defeats the quota)
  2. timeout_queue   -> 503, shed NOW rather than after a wait the client won't survive
  3. kv_free         -> 503, no worker can hold the projected KV footprint
  4. batch_backpressure -> 503 for batch at a lower KV threshold than interactive

This is where KV is protected *before* the engine has to preempt.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from control.types import Request, Snapshot, TrafficClass

KV_SHED_INTERACTIVE = 0.90
KV_SHED_BATCH = 0.75


@dataclass
class TokenBucket:
    """Per-tenant token budget over a rolling window (prompt + max_tokens)."""

    capacity: int
    refill_per_s: float
    tokens: float = 0.0
    updated_at: float = 0.0

    def try_take(self, n: int, now: float | None = None) -> tuple[bool, float]:
        """Return (allowed, retry_after_s)."""
        raise NotImplementedError  # M3


def estimate_wait_s(req: Request, snap: Snapshot) -> float:
    """Best-case wait: queue ahead on the least-loaded worker × est service time,
    plus est prefill for the uncached part of this prompt."""
    raise NotImplementedError  # M3


def should_shed(
    req: Request, snap: Snapshot, *, now: float | None = None
) -> tuple[bool, int, str, float | None]:
    """Return (shed?, http_code, reason, retry_after_seconds)."""
    now = time.monotonic() if now is None else now
    _ = (KV_SHED_INTERACTIVE, KV_SHED_BATCH, TrafficClass)
    raise NotImplementedError  # M3
