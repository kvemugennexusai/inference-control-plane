#!/usr/bin/env bash
# Run ON the Lambda instance, once per fresh instance.
set -euo pipefail

: "${PERSIST:=$HOME/persist}"            # mount point of your Lambda persistent filesystem
: "${MODEL:=Qwen/Qwen2.5-7B-Instruct}"
: "${VLLM_VERSION:=}"                    # pin for reproducibility, e.g. 0.11.0
: "${TS_HOSTNAME:=icp-engine}"

export HF_HOME="$PERSIST/hf"
mkdir -p "$HF_HOME" "$HOME/logs"

# Private network to the Mac (no public engine ports)
if ! command -v tailscale >/dev/null; then
  curl -fsSL https://tailscale.com/install.sh | sh
fi
sudo tailscale up --ssh --hostname="$TS_HOSTNAME"

# Engine
python3 -m venv "$HOME/venv"
# shellcheck disable=SC1091
source "$HOME/venv/bin/activate"
pip install -U pip uv
if [[ -n "$VLLM_VERSION" ]]; then uv pip install "vllm==$VLLM_VERSION"; else uv pip install vllm; fi

# Weights (cached on the persistent filesystem)
huggingface-cli download "$MODEL"

nvidia-smi
echo "Tailscale IP: $(tailscale ip -4)"
echo "Add to ~/.bashrc: export HF_HOME=$HF_HOME"
