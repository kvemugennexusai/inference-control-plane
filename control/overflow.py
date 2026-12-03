"""Stay vs leave, after the local result.

  429 / 500 / slice_oom -> STAY. Quota, our bug, our config. Overflowing hides them.
  503 / 529             -> MAY LEAVE, interactive only. Genuine capacity.

Overflow target: hosted Qwen2.5-7B-Instruct (same model, so a mid-session spill
doesn't change the voice). Its limiters: provider rate limits, per-token cost,
no ownership of its KV, prefix cache or warmup. Lineage: featherrouter's
fallback escalation, with the rule that quota failures never escalate.
"""

from __future__ import annotations

from control.types import Request, TrafficClass

STAY = frozenset({"429", "500", "slice_oom"})
LEAVE = frozenset({"503", "529"})


def should_leave(code: int | str, req: Request) -> bool:
    key = str(code)
    if key in STAY:
        return False
    return key in LEAVE and req.traffic_class is TrafficClass.INTERACTIVE
