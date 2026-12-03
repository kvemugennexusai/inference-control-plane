"""Gateway metrics. The `orch_` prefix is referenced by DESIGN.md and Grafana; keep names stable."""

from prometheus_client import Counter, Gauge, Histogram

ADMIT = Counter("orch_admit_total", "Admission decisions", ["decision", "reason", "traffic_class"])
QUEUE_DEPTH = Gauge("orch_replica_queue_depth", "Requests in the gateway queue per pod", ["pod"])
PLACED = Counter("orch_placed_total", "Requests placed per pod and policy", ["pod", "policy"])
HOPS = Counter("orch_hop_total", "Hop decisions", ["src", "dst", "backend", "type"])
HOP_TOKENS = Histogram("orch_hop_tokens", "Tokens covered by a hop", buckets=(256, 1024, 4096, 8192, 16384))
TTFT = Histogram(
    "orch_ttft_seconds", "Gateway-measured TTFT (includes WAN)", ["traffic_class", "pod"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 4, 8, 16),
)
OVERFLOW = Counter("orch_overflow_total", "Requests sent to overflow, by triggering code", ["code"])
GHOSTS = Counter("orch_ghost_evictions_total", "Aborted/expired work cleaned up", ["where"])
SNAPSHOT_AGE = Gauge("orch_snapshot_age_seconds", "Age of the fleet snapshot used for decisions")
WORKER_WARM = Gauge("orch_worker_warm", "1 if the worker is declared warm", ["pod"])
WORKER_WEIGHT = Gauge("orch_worker_weight", "Ramp weight per worker", ["pod"])
