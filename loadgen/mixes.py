"""Traffic mixes that look like this app, not anonymous gibberish.

  unique         every request a fresh retrieve with unique chunks (prefill-heavy, low reuse)
  shared_prefix  many sessions, same system+tool prefix, popular docs (prefix-cache proof)
  agent_sessions 5-8 step sessions with growing context (affinity + hop proof)
  mixed          interactive turns + a batch eval sweep (p99 spread, priority proof)
  stale_snapshot same as mixed with the snapshot interval forced high (stale-telemetry failure)
"""

MIXES = ("unique", "shared_prefix", "agent_sessions", "mixed", "stale_snapshot")
