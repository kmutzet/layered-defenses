#!/usr/bin/env bash
# Start pinned Ollama servers on an NRP Nautilus JupyterHub GPU server, one per GPU.
# Run at the start of EVERY session (the server's /tmp is wiped on restart):
#   bash scripts/nrp_start.sh            # one server per visible GPU
#   MODEL=qwen3:14b bash scripts/nrp_start.sh
#   PARALLEL=4 bash scripts/nrp_start.sh # one GPU serving up to 4 runs at once (needs ~24 GB GPU memory)
#
# Why /tmp: /home/jovyan is a 5 GB persistent volume; Ollama (1.9 GB) + qwen3:8b (5.2 GB) do not fit.
# Both are re-downloaded into /tmp each session (a few minutes). Results stay in the repo under
# /home/jovyan, which persists.
# Server i listens on port 11434+i and sees only GPU i, so each run gets its own GPU.
set -euo pipefail
OLLAMA_VERSION="${OLLAMA_VERSION:-0.9.6}"   # same pin as E0-E3 (docs/E0_PILOT.md)
MODEL="${MODEL:-qwen3:8b}"
DIR=/tmp/ollama
export OLLAMA_MODELS=/tmp/ollama-models
export OLLAMA_CONTEXT_LENGTH=16384          # AgentDojo prompts overflow the default window silently
export OLLAMA_NUM_PARALLEL="${PARALLEL:-1}"  # concurrent requests per server; >1 lets several runs share one GPU
mkdir -p "$DIR" "$OLLAMA_MODELS"

if [ ! -x "$DIR/bin/ollama" ]; then
  echo "Installing Ollama $OLLAMA_VERSION into $DIR..."
  curl -fsSL "https://github.com/ollama/ollama/releases/download/v${OLLAMA_VERSION}/ollama-linux-amd64.tgz" \
    | tar -xz -C "$DIR" --wildcards --exclude='*cuda_v11*'
fi
export PATH="$DIR/bin:$PATH"

NGPU=$(nvidia-smi -L | wc -l)
[ "$NGPU" -ge 1 ] || { echo "error: no GPU visible (nvidia-smi -L is empty)"; exit 1; }
echo "GPUs: $NGPU"
nvidia-smi --query-gpu=index,name,driver_version,memory.total --format=csv

for i in $(seq 0 $((NGPU - 1))); do
  PORT=$((11434 + i))
  if ! curl -s "localhost:$PORT/api/version" >/dev/null; then
    CUDA_VISIBLE_DEVICES=$i OLLAMA_HOST="127.0.0.1:$PORT" nohup ollama serve > "$DIR/serve-$i.log" 2>&1 &
    disown
    for _ in $(seq 60); do curl -s "localhost:$PORT/api/version" >/dev/null && break; sleep 1; done
  fi
done

# Pull once (all servers share OLLAMA_MODELS), then warm each server and check it is on its GPU.
OLLAMA_HOST=127.0.0.1:11434 ollama pull "$MODEL"
ok=1
for i in $(seq 0 $((NGPU - 1))); do
  PORT=$((11434 + i))
  OLLAMA_HOST="127.0.0.1:$PORT" ollama run "$MODEL" "hi" >/dev/null
  line=$(OLLAMA_HOST="127.0.0.1:$PORT" ollama ps | sed -n 2p)
  echo "GPU $i (port $PORT): $line"
  echo "$line" | grep -q "100% GPU" || { ok=0; echo "  WARNING: not fully on GPU $i, see $DIR/serve-$i.log"; }
done
echo
echo "Model ID must match the run you are comparing with (qwen3:8b for E1-E3: 500a1f067a9f)."
echo "Each server accepts up to $OLLAMA_NUM_PARALLEL run(s) at once (PARALLEL)."
[ "$ok" = 1 ] && echo "OK: $NGPU server(s) ready. Start runs with: GPU=<index> bash scripts/nrp_run.sh --run-id ..."
