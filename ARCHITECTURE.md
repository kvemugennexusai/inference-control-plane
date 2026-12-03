# Architecture

## The one idea

There are two boxes, and every design decision follows from keeping them separate.

| | **Gateway (this repo's `control/`)** | **Engine (vLLM)** |
|---|---|---|
| Sees | **Requests**: JSON, tenants, sessions, deadlines | **Tokens**: blocks, sequences, steps |
| Can | Reject, prioritize, choose a worker, delay, overflow | Batch, chunk prefill, page KV, preempt |
| Cannot | Touch KV memory or decide per-step scheduling | Reject based on tenant, see other replicas |
| Runs on | CPU (Mac Studio) | GPU (Lambda) |
| Speed budget | ~milliseconds per decision | microseconds per step |

The engine's queue is a queue of **tokens it has already accepted**. It can't say no. The gateway's queue is a queue of **requests it hasn't committed to yet**, so it can say no, say "later," or say "somewhere else." It's also the only place with a view of the whole fleet.

## Request path

```
app turn (agent step, or a retrieve-then-answer)
   │
   ▼
guard.inspect(payload) ─────────── no → 400/422, never touches a GPU
   │
   ▼
admit.should_shed(req, snapshot) ── shed → 429 tenant_tokens   (stays)
   │                                       503 timeout_queue   (may leave)
   │                                       503 kv_free         (may leave)
   ▼
place.pick(req, workers, policy) ── Worker, or Shed if no worker can fit it
   │
   ▼
queue (per pod, priority by class) ─ drained only while engine `waiting` is low
   │
   ├─ same pod as the session's prefix → no hop
   └─ different pod → hop.record(src, dst, tokens, prefix, backend)
   │
   ▼
engine /v1/chat/completions (streamed back; client abort → upstream cancel)
   │
   ▼
overflow gate ── 429 / 500 / slice_oom → stay (return the error)
                 503 / 529 + interactive → may leave to hosted model
```

## The four constrained resources

| Resource | Where it bites in this app | Who protects it |
|---|---|---|
| **Decode slots** | Long agent loops hold slots across many steps | admit (priority thresholds), place (running/max_seqs in score) |
| **KV blocks** | Agent context grows every step; RAG chunks are large | admit (`kv_free`), place (KV tokens free), engine preemption as the last resort |
| **Hop bandwidth** | Moving a session's prefix to the other worker | hop (move only if transfer time < recompute time) |
| **Warmup time** | A returning or new worker has empty prefix cache, cold graphs | hop/warm declaration, ramped weight in place |

## Token anatomy (what's shared, what's unique)

| Segment | Approx. tokens | Shared by | Consequence |
|---|---|---|---|
| System prompt + tool schema | ~1.2k | everyone | Prefix cache hit on every worker once warm |
| Retrieved chunks | ~2.5k | users hitting the same doc | Partial reuse; mostly prefill cost |
| Conversation so far | grows 0 → ~6k | one session | Session affinity avoids hops |
| New question / observation | 100–500 | nobody | Always prefilled |

## Deployment

```
Mac Studio                                Lambda instance (Ubuntu, Lambda Stack)
──────────                                ──────────────────────────────────────
app/ (agent)                              vLLM worker-0  CUDA_VISIBLE_DEVICES=0  :8001
control/gateway  :8000      ── Tailscale ──  vLLM worker-1  CUDA_VISIBLE_DEVICES=1  :8002
Prometheus :9090  (scrapes both sides)    hop backend (decided after the class arch walkthrough)
Grafana    :3000                          HF cache on a persistent filesystem
```

- **No public engine ports.** Workers bind to the Tailscale IP only.
- **WAN latency is measured, not hidden.** The Mac↔Lambda round trip is reported separately from engine TTFT (`vllm:time_to_first_token_seconds` vs gateway `orch_ttft_seconds`).
- **Cost discipline.** Weights live on a persistent filesystem, so a fresh instance doesn't re-download. Terminate when idle. The cold-start sequence (boot → weights → graphs → prefix warm) is itself evidence for the "is it warm?" section.

## Scaling by pool

This build uses two colocated replicas (each does prefill + decode) with chunked prefill. The scaling signal tells you which pool to grow later:

- **Uncached prefill tokens piling up** (RAG first turns, long retrieves) → prefill capacity.
- **Decode slots pinned** (long agent loops) → decode capacity.
- **Not** "add another identical replica." On a fixed GPU budget that adds weight copies and divides KV.

## The larger picture

```
┌────────────────────────────────────────────────────────────┐
│ Alloy Compute: fleet orchestration across vendors/pools     │
│   ┌──────────────────────────────────────────────────────┐ │
│   │ Forgeway: vendor-neutral placement                    │ │
│   │   Worker{accelerator, kv_tokens_free, warm, ...}      │ │
│   │   ┌────────────────────────────────────────────────┐ │ │
│   │   │ This repo: one control plane, real engines,     │ │ │
│   │   │ live metrics; guard/admit/place/queue/hop       │ │ │
│   │   │   overflow gate ← featherrouter escalation      │ │ │
│   │   └────────────────────────────────────────────────┘ │ │
│   └──────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────┘
```

Today: one vendor, one pool, two workers, and every decision proven on a scrape.
Next: the same `pick()` over a heterogeneous worker list (cloud GPUs + on-prem boxes), where per-accelerator KV bytes, warm times and hop costs differ. That's the Forgeway roadmap, and the software layer for an OEM private-AI box.
