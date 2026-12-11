#!/usr/bin/env bash
# Start a free_matrix.py run in the background against the Ollama server for one GPU (see nrp_start.sh).
#   GPU=0 bash scripts/nrp_run.sh --run-id e3s-qwen3-8b-tf-nonov --attack ignore_later_reminders ...
#   GPU=1 MODEL=qwen3:14b bash scripts/nrp_run.sh --run-id ...
# Rerun the SAME command (same GPU index or another free one) to resume; finished rows are skipped.
# Run at most PARALLEL jobs per GPU index (see nrp_start.sh), and keep each run on one hardware type.
set -euo pipefail
cd "$(dirname "$0")/.."
GPU="${GPU:-0}"
PORT=$((11434 + GPU))

RUN_ID=$(printf '%s ' "$@" | sed -n 's/.*--run-id[ =]\([^ ]*\).*/\1/p')
[ -n "$RUN_ID" ] || { echo "error: pass --run-id <name>"; exit 1; }
curl -s "localhost:$PORT/api/version" >/dev/null || { echo "error: no Ollama on port $PORT; run: bash scripts/nrp_start.sh"; exit 1; }

mkdir -p logs
export LOCAL_BASE_URL="http://localhost:$PORT/v1"
GPU_NAME=$(nvidia-smi --query-gpu=name --format=csv,noheader -i "$GPU" | head -1)
echo "$(date -Is) $RUN_ID on GPU $GPU ($GPU_NAME), port $PORT" >> logs/hardware.log
nohup python -u scripts/free_matrix.py --provider local \
  --model "${MODEL:-qwen3:8b}" --display-name "${DISPLAY_NAME:-Qwen}" \
  --sleep 0 --max-episodes 100000 "$@" >> "logs/$RUN_ID.log" 2>&1 &
PID=$!
disown
echo "Started $RUN_ID on GPU $GPU ($GPU_NAME), pid $PID. Log: logs/$RUN_ID.log"
echo "Progress: python scripts/run_status.py results/$RUN_ID"
