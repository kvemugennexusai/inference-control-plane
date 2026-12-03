"""Scrape each worker's /metrics and build a Snapshot.

vLLM metric names change between versions. Curl a live worker first and keep
the mapping below in sync with what it actually exports.
"""

from __future__ import annotations

# Map our field -> candidate vLLM metric names (first one found wins).
VLLM_METRICS = {
    "running": ["vllm:num_requests_running"],
    "waiting": ["vllm:num_requests_waiting"],
    "kv_usage": ["vllm:kv_cache_usage_perc", "vllm:gpu_cache_usage_perc"],
    "preemptions": ["vllm:num_preemptions_total"],
}

SCRAPE_INTERVAL_S = 0.5


async def scrape_once() -> None:
    """Fetch /metrics from every configured worker, parse, update Worker objects."""
    raise NotImplementedError  # M2
