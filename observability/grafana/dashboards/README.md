# Dashboards (JSON exports go in this folder)

Panels the presentation walks through:

1. **Cluster**: workers up, warm, ramp weight (`orch_worker_warm`, `orch_worker_weight`)
2. **Success and failures**: 2xx / 4xx / 5xx rate
3. **Gateway + admission**: sheds by reason (`orch_admit_total{decision="shed"}` by `reason`)
4. **Router**: placements per pod by policy (`orch_placed_total`)
5. **Queue depth by pod**: `orch_replica_queue_depth`
6. **vLLM**: running / waiting / KV usage / preemptions / TTFT per pod
7. **Hop store**: `orch_hop_total` by type, `orch_hop_tokens`
8. **Overflow**: `orch_overflow_total` by code (429 must never appear)
