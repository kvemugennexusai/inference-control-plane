# CLAUDE.md: instructions for building this repo

Read README.md, ARCHITECTURE.md and DESIGN.md first. This file is the build contract.

## What this project is

A control plane (gateway) for LLM inference. An application (an agent that retrieves) sends every request through the gateway, which decides **guard → admit → place → queue → hop → stay/leave** before forwarding to one of two vLLM workers on a Lambda GPU instance. It's a final project graded on **design trade-offs proven with live metrics**, and also a public Builder Series repo. Write code that reads well on GitHub.

## Hard rules (grading depends on these)

1. **Never reimplement vLLM's scheduler.** No per-token scheduling, block management, chunked prefill or preemption in the gateway. Configure the engine with flags only.
2. **The app talks only to the gateway** (`GATEWAY_URL`). No direct calls to workers or to the overflow provider from `app/`.
3. **A 429 never overflows.** Only 503/529 on interactive traffic may leave. 500 and `slice_oom` stay.
4. **No bounce.** Once `place.pick` returns a worker, the request isn't rerouted.
5. **Queue depth is a scorer input** in `place.py`, not only an admit input.
6. **Client abort must cancel upstream.** When the downstream client disconnects, close the httpx stream to vLLM and clear the queue entry and inflight counters. Count it in `orch_ghost_evictions_total` if cleanup was needed.
7. **The mock engine is for unit tests only** (`tests/mock_engine.py`). Every number in DESIGN.md, plots/ and metrics/ comes from real vLLM on a real GPU.
8. **Don't expose engine ports publicly.** Workers bind to the Tailscale IP.
9. **Never commit secrets.** API keys live in `.env` (gitignored). `.env.example` has names only.

## Architecture invariants

- `control/types.py` defines `Request`, `Worker`, `Guard`, `Shed`, `Snapshot`. `Worker` is the Forgeway-compatible descriptor. Capacity is **KV tokens free**, not percent.
- `control/snapshot.py` scrapes each worker's `/metrics` every ~500 ms and builds a `Snapshot`. Decisions use the latest snapshot and must handle stale data (record snapshot age as a metric).
- Gateway metrics use the `orch_` prefix (see `control/metrics.py`). Don't rename without updating DESIGN.md and the Grafana dashboards.
- vLLM metric names vary by version (e.g. `vllm:gpu_cache_usage_perc` was renamed `vllm:kv_cache_usage_perc` in newer versions). **Before writing parsing code, curl a live worker's `/metrics` and match the actual names.** Keep the mapping in one place (`control/snapshot.py`).

## Stack and conventions

- Python 3.11+, `uv` for env and deps, FastAPI + uvicorn, httpx (async, streaming), prometheus_client, pydantic.
- `ruff` for lint/format, `pytest` + `pytest-asyncio` for tests.
- Type hints everywhere. Small pure functions for decisions (`should_shed`, `pick`, `plan_hop`) so they can be unit-tested without a network.
- Config from `.env` via `control/config.py`. No hardcoded hosts.
- Docstrings explain **why** (which trade-off), since the presenter walks through this code.

## Build milestones (do them in order; each ends with a check)

**M1: Engine up.** On Lambda: `cluster/lambda/bootstrap.sh`, `start_workers.sh`, `smoke.sh`.
✔ Both workers answer a chat completion. ✔ The Mac can `curl http://<tailscale-ip>:8001/metrics`. ✔ KV-tokens line from the startup log saved to `metrics/startup_worker0.log`.

**M2: Pass-through gateway.** `control/gateway.py` proxies `/v1/chat/completions` (streaming) to one worker and exposes `/metrics` and `/healthz`. `control/snapshot.py` working.
✔ Prometheus on the Mac scrapes gateway + both workers. ✔ Grafana shows `vllm` running/waiting/KV usage.

**M3: Guard + admit.** `guard.py`, `admit.py` (token bucket per tenant, `timeout_queue`, `kv_free`, batch threshold).
✔ Unit tests for each shed reason. ✔ `orch_admit_total{reason}` visible under load.

**M4: Place + queue.** `place.py` policies, `queue.py` per-pod priority queue drained while engine `waiting` is low; abort propagation.
✔ Tests: affinity hit, spill when the preferred pod is overloaded, no bounce. ✔ `orch_replica_queue_depth{pod}` panel.

**M5: App.** `app/` agent loop with `search_docs` over `app/corpus/`, sessions carrying `session_id`, tenant and class headers.
✔ A 5-step agent session runs end to end through the gateway.

**M6: Load + soak.** `loadgen/` mixes: `unique`, `shared_prefix`, `agent_sessions`, `mixed` (interactive + batch), `stale_snapshot`.
✔ 30-minute soak, plots saved to `plots/`.

**M7: Hop + warm.** `hop.py` records hops and decides transfer vs recompute; warm declaration (probe with shared prefix before weight > 0); ramp after return.
✔ Cold vs warm TTFT table in DESIGN.md §6.

**M8: Overflow + evidence.** `overflow.py` to hosted Qwen2.5-7B-Instruct; `notebook/part5_queue.ipynb` from live scrapes; the 1 vs 2 vs 3 worker experiment; fill every [SCRAPE] in DESIGN.md.
✔ No 429 ever appears in `orch_overflow_total`.

## Request headers the app sends

```
X-Tenant: <tenant id>
X-Traffic-Class: interactive | batch
X-Session-Id: <agent session id>      # drives affinity
X-Deadline-Ms: <client deadline>      # drives timeout_queue
```

## Don't

- Don't add Kubernetes, KEDA or HAMi unless asked; the scaling story is argued, not built.
- Don't hide WAN latency: report gateway TTFT and engine TTFT separately.
- Don't quote TTFT from a cold worker as the SLO.
- Don't compare latency across models without token counts.
