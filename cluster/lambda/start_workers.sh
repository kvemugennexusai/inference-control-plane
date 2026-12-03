#!/usr/bin/env bash
# Start two vLLM workers. MODE=dual-gpu (one per GPU) or shared-gpu (both on GPU 0).
set -euo pipefail
# shellcheck disable=SC1091
source "$HOME/venv/bin/activate"

: "${MODE:=dual-gpu}"
: "${MODEL:=Qwen/Qwen2.5-7B-Instruct}"
: "${MAX_MODEL_LEN:=16384}"
: "${MAX_NUM_SEQS:=16}"
: "${MAX_BATCHED_TOKENS:=4096}"

HOST="$(tailscale ip -4)"
mkdir -p "$HOME/logs"

if [[ "$MODE" == "dual-gpu" ]]; then
  GPUS=(0 1); UTIL=0.90
else
  GPUS=(0 0); UTIL=0.45
fi

for i in 0 1; do
  PORT=$((8001 + i))
  echo "worker-$i -> GPU ${GPUS[$i]} on $HOST:$PORT (util $UTIL)"
  CUDA_VISIBLE_DEVICES="${GPUS[$i]}" nohup vllm serve "$MODEL" \
    --host "$HOST" --port "$PORT" \
    --max-model-len "$MAX_MODEL_LEN" \
    --max-num-seqs "$MAX_NUM_SEQS" \
    --max-num-batched-tokens "$MAX_BATCHED_TOKENS" \
    --gpu-memory-utilization "$UTIL" \
    --enable-prefix-caching \
    > "$HOME/logs/worker-$i.log" 2>&1 &
  [[ "$MODE" == "shared-gpu" && $i -eq 0 ]] && sleep 90   # let worker-0 claim memory first
done

echo "Logs: ~/logs/worker-*.log  (grep for 'KV cache' to fill DESIGN.md §1)"
