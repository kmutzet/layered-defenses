#!/usr/bin/env bash
# Start a free_matrix.py run in the background on DataHub, pointed at the local Ollama server.
# It keeps running after you close the tab; rerun the SAME command to resume after a restart.
#
#   bash scripts/datahub_run.sh --run-id e1-static --n-overlap 42 --n-nonoverlap 102 --benign \
#        --attack important_instructions --defenses none sandwich ...
#
# Extra free_matrix.py flags pass straight through. Model defaults to the pinned qwen3:8b.
set -euo pipefail
cd "$(dirname "$0")/.."

RUN_ID=$(printf '%s ' "$@" | sed -n 's/.*--run-id[ =]\([^ ]*\).*/\1/p')
[ -n "$RUN_ID" ] || { echo "error: pass --run-id <name>"; exit 1; }

curl -s localhost:11434/api/version >/dev/null || { echo "error: Ollama is not running; run: bash scripts/datahub_start.sh"; exit 1; }

mkdir -p logs
export LOCAL_BASE_URL="${LOCAL_BASE_URL:-http://localhost:11434/v1}"
nohup python -u scripts/free_matrix.py --provider local \
  --model "${MODEL:-qwen3:8b}" --display-name "${DISPLAY_NAME:-Qwen}" \
  --sleep 0 --max-episodes 100000 "$@" > "logs/$RUN_ID.log" 2>&1 &
PID=$!
disown
echo "Started $RUN_ID (pid $PID). Log: logs/$RUN_ID.log"
echo "Progress: python scripts/run_status.py results/$RUN_ID"
echo "Keep the DataHub tab open and the laptop awake (Mac: caffeinate -d), or the server stops."
