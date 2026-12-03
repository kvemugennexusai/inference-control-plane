# DESIGN

Every answer points at a file or a scrape. Placeholders marked **[SCRAPE]** get replaced with pasted output from `metrics/` before submission.

---

## 0. The application

**Track A+B: an agent that retrieves.** A user turn runs `think → search_docs(k=5) → observe → (optional second tool) → answer`. Toy corpus, fake tools. Code: `app/`.

| Traffic class | What it is | SLO |
|---|---|---|
| interactive | a live user turn | TTFT p99 (measured warm) |
| batch | eval sweep / offline QA over the corpus | completes, never starves interactive |

Shared vs unique tokens: see ARCHITECTURE.md → Token anatomy. **[SCRAPE: prefix cache hit rate on the shared-prefix mix]**

---

## 1. Capacity on paper

```
max_concurrent_seqs ≈ (HBM − weights − activations) / (kv_bytes_per_token × seq_len)
```

**kv_bytes_per_token, Qwen2.5-7B-Instruct, bf16:** 28 layers, 4 KV heads, head_dim 128

```
2 (K,V) × 28 × 4 × 128 × 2 bytes = 57,344 B ≈ 56 KiB / token
```

Model switch note: Llama-3.1-8B has 8 KV heads, about 128 KiB/token. Choosing Qwen (GQA, 4 KV heads) **more than halves bytes/token**, about 2.3× the concurrent sequences in the same memory.

Weights: ~7.6B params × 2 B ≈ **15.2 GB** per worker.

**GPU actually rented:** `TODO: Lambda instance type` (fill in after launch)

| | Per worker | Notes |
|---|---|---|
| Usable memory (`--gpu-memory-utilization 0.90`) | TODO | e.g. 24 GB A10 → 21.6 GB |
| − weights | 15.2 GB | |
| − activations / CUDA graphs | ~1.5 GB | check against startup log |
| = KV budget | TODO | A10 example: ≈ 4.9 GB |
| KV tokens | TODO | A10 example: ≈ 85k |
| Concurrency at max_len 16k | TODO | A10 example: ≈ 5 |
| Concurrency at app length ~4k | TODO | A10 example: ≈ 21 |
| Concurrency at agent step 5 (~8k) | TODO | A10 example: ≈ 10 |

**[SCRAPE: vLLM startup log lines "KV cache size … tokens" and "Maximum concurrency …"]** Compare to the table.

**Hypothesis, first limiter:** KV, because agent contexts grow every step. Compute bites only TTFT on large uncached prefills.
**Result:** TODO (right or wrong, and the scrape that shows it).

---

## 2. Cluster design

- **GPU:** TODO, and why this one and not smaller/cheaper (smaller can't hold 15.2 GB of weights plus useful KV; bigger hides KV pressure at class-scale load).
- **Model:** params vs KV vs app length (§1).
- **Topology:** two colocated replicas, one per GPU. Not P/D split: at 7B and this load, a split adds a mandatory hop to every request for little gain, and chunked prefill already keeps decode from starving.
- **Why two:** the minimum at which place, hop and warmup are real decisions. On a fixed GPU budget, each extra replica re-pays the weights tax, duplicates the prefix cache, and re-reads weights per decode step on shared bandwidth. **[PLOT: 1 vs 2 vs 3 workers, throughput + interactive TTFT p99]**
- **Engine limits:** `--max-model-len 16384 --max-num-seqs 16 --max-num-batched-tokens 4096`, prefix caching on. Rationale in §5.
- **Hop backend:** TODO (LMCache / NIXL / Mooncake / own). Whatever moves bytes lives in the engine's connector; the gateway records the hop.
- **Overflow:** hosted **Qwen2.5-7B-Instruct**. Same model so a spill doesn't change the voice. Limiters: provider rate limits, per-token cost, no ownership of its KV/prefix cache/warmup. Interactive only, 503/529 only.
- **Gateway vs engine:** two boxes (ARCHITECTURE.md).
- **Scaling:** which pool and why (ARCHITECTURE.md → Scaling by pool).

---

## 3. Guardrails, admit, stay vs leave

- `guard.inspect(payload) → Guard`: `control/guard.py`
- `admit.should_shed(req, snap) → (shed, code, reason, retry_after)`: `control/admit.py`

| Check | Code | Reason label | Overflows? |
|---|---|---|---|
| Malformed / over max_len / tool not allowlisted / step cap | 400/422 | `guard_*` | never |
| Tenant over token window | 429 | `tenant_tokens` | **never** |
| Projected wait + prefill > deadline | 503 | `timeout_queue` | interactive only |
| No worker has KV room for projected tokens | 503 | `kv_free` | interactive only |
| Batch above lower KV threshold | 503 | `batch_backpressure` | never (batch waits) |

**[SCRAPE: `orch_admit_total` by reason, under the mixed load]**

---

## 4. Place

`place.pick(req, workers, *, policy) → Worker | Shed`: `control/place.py`

Policies: `least_loaded`, `p2c`, `prefix_only` (kept to show the failure mode), `prefix_then_load` (default).

```
score = a·queue_depth + b·vllm_waiting + c·(1 − kv_tokens_free/kv_capacity) + d·running/max_num_seqs
```

- Queue depth is a **scorer input**, not only an admit input.
- First turns (prefill-shaped) weight KV/waiting. Agent step N>1 weights affinity.
- No bounce: once placed, a request isn't rerouted.

**[PLOT: requests per pod, prefix_only vs prefix_then_load, same mix]**

---

## 5. Queue (see notebook/)

| Question | Answer | Evidence |
|---|---|---|
| Who sits in my queue vs vLLM waiting? | Mine: admitted, not yet sent (requests). vLLM: accepted, not yet scheduled (tokens). | **[SCRAPE]** |
| Waiting / running / preempted | | **[SCRAPE]** |
| `orch_replica_queue_depth` by pod, by mix | | **[PLOT]** |
| 32k retrieve vs short agent decode | I decide entry order (interactive first). The engine decides per step; chunked prefill interleaves the long prefill with running decodes. | **[SCRAPE]** |
| PagedAttention vs prefix cache: which saved memory? | Paging removes fragmentation. The prefix cache stored the shared ~1.2k prefix once. | **[SCRAPE: prefix on vs off]** |
| Engine flags and why | 4096 chunk size bounds per-step prefill; 16 seqs sits under the KV-safe concurrency | §1 |
| KV full after admit | Shed at the door (`kv_free`); engine preemption is the backstop, target ≈ 0 | **[SCRAPE: preemptions]** |
| Client aborts | Gateway cancels upstream stream → vLLM aborts → blocks freed; queue entry and inflight counters cleared | **[SCRAPE: ghost count]** |
| Worker returns | Ramp weight 0.1 → 1.0 while TTFT p99 holds | **[PLOT]** |

---

## 6. Hop and warm

- src == dst → nothing (`orch_hop_total{type="local"}`).
- src != dst → record `{src, dst, tokens, prefix_hash, backend, status}`; move only if `transfer_s < recompute_s(dst)`.
- **Not copied:** evicted blocks, the partial last block, the new suffix.
- **Warm =** healthy + CUDA graphs captured + shared prefix resident + probe TTFT within 20% of steady p50. Weights loaded is not warm.

| | Cold | Warm |
|---|---|---|
| First RAG token TTFT | **[SCRAPE]** | **[SCRAPE]** |
| First agent step TTFT | **[SCRAPE]** | **[SCRAPE]** |

The SLO is quoted warm only.

---

## 8. Questions, each pointing at evidence

1. What is the app; which tokens are shared vs unique? → §0, ARCHITECTURE.md
2. What dies at guard vs admit vs place vs queue? → §3 table + `orch_admit_total`
3. Where do I prevent work that will time out? → `timeout_queue` in `control/admit.py`
4. Where do I protect KV? → `kv_free` (admit) + KV-tokens-free score (place)
5. Where do I prioritize interactive? → queue priority + batch thresholds (p99 spread **[PLOT]**)
6. Where do I stop one tenant owning the GPU? → token bucket, 429, never overflows
7. Where do I hop and what is not copied? → §6
8. Where do I evict, and what becomes a ghost if I skip it? → aborted requests (KV + slot), stale affinity entries after restart
9. Engine scheduler vs my admit/place/queue → ARCHITECTURE.md, two-box table
10. What limited concurrency here? → §1 result
11. Four production alerts → KV > 90% sustained + preemptions rising; interactive TTFT p99 > SLO; shed spike on `kv_free`/`timeout_queue`; ghosts or hop failures > 0 / traffic on a not-warm worker
12. If I scale, which pool? → ARCHITECTURE.md
13. At 10×: P/D split with KEDA per pool, KV-event-driven prefix routing, FP8 KV cache. **Wrong moves:** raising max-num-seqs, gpu-memory-utilization → 0.98, adding same-size replicas when KV is full.
