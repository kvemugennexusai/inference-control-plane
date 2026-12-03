"""Placement: which worker takes this request?

Never let one signal decide alone. Prefix-only routing sends every session to
the worker that holds the prefixes until it melts while fleet utilization looks
fine. `prefix_then_load` prefers affinity only while the preferred worker's
score is under a threshold, then falls back to power-of-two-choices on load.

Capacity is read as KV *tokens free* (Forgeway descriptor), not percent.
"""

from __future__ import annotations

from typing import Literal

from control.types import Request, Shed, Worker

Policy = Literal["least_loaded", "p2c", "prefix_only", "prefix_then_load"]

# Weights for the composite score. Prefill-shaped first turns lean on KV/waiting;
# agent steps N>1 lean on affinity (handled in pick, not in score).
W_QUEUE = 1.0
W_WAITING = 1.0
W_KV = 2.0
W_SLOTS = 1.0
AFFINITY_THRESHOLD = 2.5


def eligible(req: Request, workers: list[Worker]) -> list[Worker]:
    """Healthy, warm (or ramping), fits max_model_len, has KV room for projected tokens."""
    raise NotImplementedError  # M4


def score(w: Worker) -> float:
    """Lower is better. Queue depth is a scorer input on purpose."""
    kv_pressure = 1.0 - (w.kv_tokens_free / w.kv_capacity_tokens if w.kv_capacity_tokens else 0.0)
    raw = W_QUEUE * w.queue_depth + W_WAITING * w.waiting + W_KV * kv_pressure + W_SLOTS * w.slot_pressure
    return raw / max(w.weight, 0.05)  # a ramping worker looks proportionally busier


def pick(req: Request, workers: list[Worker], *, policy: Policy = "prefix_then_load") -> Worker | Shed:
    """Return a Worker, or Shed(503, 'no_eligible_worker') if none can fit the request."""
    raise NotImplementedError  # M4
