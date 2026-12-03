"""Core types shared by every control-plane decision.

`Worker` is the Forgeway-compatible descriptor: capacity is expressed in
KV *tokens* free, not percent utilization, so the same scorer stays correct
when workers have different memory sizes or different models' bytes/token.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class TrafficClass(str, Enum):
    INTERACTIVE = "interactive"
    BATCH = "batch"


@dataclass(frozen=True)
class Request:
    """A request as the gateway sees it: before it becomes tokens in an engine."""

    id: str
    tenant: str
    traffic_class: TrafficClass
    prompt_tokens: int
    max_tokens: int
    deadline_at: float  # absolute time.monotonic() deadline
    session_id: str | None = None
    prefix_hash: str | None = None  # hash of the shared system + tool-schema prefix
    payload: dict = field(default_factory=dict, compare=False, repr=False)

    @property
    def projected_tokens(self) -> int:
        """Worst-case KV footprint if admitted: prompt plus every output token."""
        return self.prompt_tokens + self.max_tokens


@dataclass(frozen=True)
class Guard:
    allow: bool
    code: int = 200
    reason: str = "ok"


@dataclass(frozen=True)
class Shed:
    code: int
    reason: str
    retry_after_s: float | None = None


@dataclass
class Worker:
    """One vLLM engine replica (a process with its own weights, KV pool and scheduler)."""

    id: str
    base_url: str
    accelerator: str  # e.g. "nvidia-a10"; heterogeneity hook for Forgeway
    kv_capacity_tokens: int  # from the engine startup log, set in config
    kv_usage: float = 0.0  # 0..1, from vLLM metrics
    queue_depth: int = 0  # requests in OUR per-pod queue
    waiting: int = 0  # vLLM num_requests_waiting
    running: int = 0  # vLLM num_requests_running
    max_num_seqs: int = 16
    max_model_len: int = 16384
    healthy: bool = True
    warm: bool = False
    weight: float = 1.0  # ramp after a worker returns (0.1 -> 1.0)
    resident_prefixes: set[str] = field(default_factory=set)

    @property
    def kv_tokens_free(self) -> int:
        return max(0, round(self.kv_capacity_tokens * (1.0 - self.kv_usage)))

    @property
    def slot_pressure(self) -> float:
        return self.running / self.max_num_seqs if self.max_num_seqs else 1.0


@dataclass
class Snapshot:
    """Latest view of the fleet, built by control/snapshot.py from /metrics scrapes."""

    workers: list[Worker]
    taken_at: float  # time.monotonic()

    def age_s(self, now: float) -> float:
        return now - self.taken_at

    def by_id(self, worker_id: str) -> Worker | None:
        return next((w for w in self.workers if w.id == worker_id), None)
