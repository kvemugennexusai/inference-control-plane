#!/usr/bin/env bash
# Smoke the engine BEFORE debugging the gateway.
set -euo pipefail
: "${MODEL:=Qwen/Qwen2.5-7B-Instruct}"
HOST="${ENGINE_HOST:-$(tailscale ip -4)}"

for PORT in 8001 8002; do
  echo "== worker on :$PORT"
  curl -sf "http://$HOST:$PORT/v1/models" | head -c 300; echo
  curl -sf "http://$HOST:$PORT/v1/chat/completions" -H 'Content-Type: application/json' \
    -d "{\"model\":\"$MODEL\",\"messages\":[{\"role\":\"user\",\"content\":\"Say ok.\"}],\"max_tokens\":5}" \
    | head -c 400; echo
  curl -sf "http://$HOST:$PORT/metrics" | grep -E '^vllm:(num_requests|kv_cache|gpu_cache)' | head -n 6
done
