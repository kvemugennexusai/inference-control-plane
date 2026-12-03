"""Hop: when a session's KV lives on worker A but the request runs on worker B.

The gateway never moves tensors. The engine's KV connector moves bytes; the
gateway DECIDES and RECORDS. A hop is only worth it if moving the prefix is
faster than recomputing it on the destination.

Not copied: evicted blocks, the partial last block, the new suffix.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

HopStatus = Literal["local", "requested", "complete", "failed", "recompute"]


@dataclass
class HopRecord:
    request_id: str
    src: str
    dst: str
    tokens: int
    prefix_hash: str | None
    backend: str
    status: HopStatus
    started_at: float
    finished_at: float | None = None


def plan_hop(
    *, tokens: int, kv_bytes_per_token: int, link_bytes_per_s: float, dst_prefill_tokens_per_s: float
) -> Literal["transfer", "recompute"]:
    """transfer if bytes/bandwidth < tokens/prefill_rate on dst, else recompute."""
    transfer_s = tokens * kv_bytes_per_token / link_bytes_per_s
    recompute_s = tokens / dst_prefill_tokens_per_s
    return "transfer" if transfer_s < recompute_s else "recompute"


class HopLedger:
    """In-memory hop dict, dumped to metrics/hops.jsonl for the evidence pack."""

    def record(self, rec: HopRecord) -> None:
        raise NotImplementedError  # M7
