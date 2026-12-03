# Inference Control Plane

**Builder Series** · An agent that retrieves, served on GPUs I actually ran, behind a control plane that decides what work is allowed to touch them.

> The GPU is scarce. Running the model is the easy part. The hard part is deciding **what enters, where it goes, what waits, and what leaves**.

This repo is the "front of house" for an LLM engine. It sits between an application (a tool-using agent that retrieves documents) and a pool of vLLM workers, and it owns six decisions:

| Decision | Question it answers | Code |
|---|---|---|
| **Guard** | Is this request allowed at all? | `control/guard.py` |
| **Admit** | Do we have room, and is this tenant within its share? | `control/admit.py` |
| **Place** | Which worker should take it? | `control/place.py` |
| **Queue** | Who goes next, and who never goes? | `control/queue.py` |
| **Hop / warm** | Does KV move between workers? Is the target actually warm? | `control/hop.py` |
| **Stay vs leave** | When we're full, does this request overflow, or fail honestly? | `control/overflow.py` |

The engine (vLLM) owns everything inside the kitchen: the block table, continuous batching, chunked prefill, preemption. **This repo doesn't reimplement any of that.**

## Architecture

```mermaid
flowchart TB
  subgraph MAC["Mac Studio: control plane (CPU)"]
    APP["app/: agent that retrieves<br/>think → search_docs → observe → answer"]
    GW["control/: gateway<br/>guard → admit → place → queue → hop"]
    OBS["Prometheus + Grafana"]
  end

  subgraph LAMBDA["Lambda GPU instance: engine"]
    W0["vLLM worker-0 :8001<br/>GPU 0 · KV pool · scheduler"]
    W1["vLLM worker-1 :8002<br/>GPU 1 · KV pool · scheduler"]
    KV[("hop store<br/>KV transfer backend")]
  end

  OVF["Overflow: hosted Qwen2.5-7B-Instruct<br/>503 / 529 only · interactive only"]

  APP --> GW
  GW -- "Tailscale (private, no public ports)" --> W0
  GW -- "Tailscale (private, no public ports)" --> W1
  W0 <--> KV
  W1 <--> KV
  GW -. "capacity failure only" .-> OVF
  W0 -. "/metrics" .-> OBS
  W1 -. "/metrics" .-> OBS
  GW -. "/metrics" .-> OBS
```

Two boxes, on purpose: **the gateway is CPU bookkeeping, and the engine is GPU execution.** See [ARCHITECTURE.md](ARCHITECTURE.md).

## Stack

| Layer | Choice | Why (short) |
|---|---|---|
| Model | Qwen2.5-7B-Instruct (bf16) | GQA with 4 KV heads ≈ 56 KiB of KV per token, less than half of Llama-3.1-8B |
| Engine | vLLM, 2 workers (one per GPU) | Two is the minimum number at which placement, hop and warmup are real decisions |
| GPU | Lambda Cloud (see DESIGN.md §1) | Real NVIDIA hardware, sized on paper before renting |
| Control plane | Python · FastAPI · httpx · prometheus_client | Decisions in milliseconds, on CPU |
| Network | Tailscale | The engine is never on a public IP |
| Observability | Prometheus + Grafana | Every claim in DESIGN.md points at a scrape |
| Overflow | Hosted Qwen2.5-7B-Instruct | Same model, so a mid-session spill doesn't change the voice |

## Repo layout

```
app/            agent that retrieves; talks ONLY to the gateway
control/        guard / admit / place / queue / hop / overflow + gateway
cluster/        how the engine comes up on Lambda (bootstrap, workers, smoke)
observability/  Prometheus + Grafana for the Mac
loadgen/        traffic mixes that look like real agent steps and RAG turns
metrics/        scrapes, hop dict, evict counts, 429/503 tallies
plots/          soak, shared-prefix KV, queue depth by pod
notebook/       Part 5 queue analysis from live scrapes
tests/          unit tests (mock engine for tests only; proofs use real GPUs)
DESIGN.md       every design question, answered with a scrape
```

## Quickstart

```bash
# 1. Engine (on the Lambda instance)
bash cluster/lambda/bootstrap.sh
MODE=dual-gpu bash cluster/lambda/start_workers.sh
bash cluster/lambda/smoke.sh            # smoke the engine before debugging the gateway

# 2. Control plane (on the Mac)
cp .env.example .env                    # fill in the engine's Tailscale IP
uv sync
uv run uvicorn control.gateway:app --port 8000

# 3. Observability (on the Mac)
docker compose -f observability/docker-compose.yml up -d

# 4. Traffic
uv run python -m loadgen.run --mix mixed --minutes 10
```

## Where this fits

This project is one layer of a larger build:

```
featherrouter   →  tiered routing + fallback escalation   →  becomes the overflow gate here
Forgeway        →  vendor-neutral workload placement       →  control/place.py uses its Worker descriptor
Alloy Compute   →  orchestration across heterogeneous fleets  →  the destination: same control plane,
                                                                 many pools, many kinds of hardware
```

The design choice that connects them: **placement scores capacity in KV tokens free, not percent utilization.** "80% full" means different things on a 24 GB GPU and an 80 GB one. A token count doesn't. This repo runs on one kind of hardware, but its scorer is already correct for a mixed fleet.

## Status

- [ ] M1 Engine up on Lambda, smoke passes, `/metrics` scraped from the Mac
- [ ] M2 Gateway pass-through with metrics
- [ ] M3 Guard + admit (sheds by reason)
- [ ] M4 Place + queue + abort propagation
- [ ] M5 App on the serve path
- [ ] M6 Load mixes + soak
- [ ] M7 Hop + warm proof (cold vs warm TTFT)
- [ ] M8 Overflow + notebook + DESIGN.md with scrapes

## License

MIT
