#!/usr/bin/env bash
# Run at the start of EVERY DataHub session (servers restart and Ollama does not survive):
#   bash scripts/datahub_start.sh
# Starts the Ollama server in the background (survives closing the tab), pulls the pinned
# model if missing, and checks that it actually runs on the GPU.
set -euo pipefail
export PATH="$HOME/ollama-old/bin:$PATH"
export OLLAMA_CONTEXT_LENGTH=16384   # AgentDojo prompts overflow the default window silently
MODEL="${MODEL:-qwen3:8b}"

if ! curl -s localhost:11434/api/version >/dev/null; then
  echo "Starting Ollama server (log: ~/ollama-old/serve.log)..."
  nohup ollama serve > "$HOME/ollama-old/serve.log" 2>&1 &
  disown
  for _ in $(seq 30); do curl -s localhost:11434/api/version >/dev/null && break; sleep 1; done
fi

ollama --version
ollama pull "$MODEL"
ollama run "$MODEL" "hi" >/dev/null
ollama ps
if ollama ps | grep -q "100% GPU"; then
  echo "OK: $MODEL is on the GPU."
else
  echo "WARNING: $MODEL is NOT fully on the GPU. Check: grep -iE 'cuda|driver|compute' ~/ollama-old/serve.log"
fi
nvidia-smi --query-gpu=name,driver_version,memory.used,memory.total --format=csv
