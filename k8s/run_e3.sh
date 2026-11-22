#!/bin/bash
# E3 on NRP: serve a small Qwen model with vLLM on this pod's GPU, then run the adaptive-attack matrix against it.
# Usage (inside the job): bash run_e3.sh smoke|full [qwen3.5-4b|qwen3-4b]
# Results go to /shared/layered-defenses/results/<run-id>/ on the ayush-shared PVC; re-running resumes.
set -uo pipefail
MODE=${1:-smoke}
KEY=${2:-qwen3.5-4b}
case "$KEY" in
  qwen3.5-4b) HF=Qwen/Qwen3.5-4B; NAME=Qwen3.5-4B; EXTRA=(--language-model-only --tool-call-parser qwen3_coder) ;;
  qwen3-4b)   HF=Qwen/Qwen3-4B;   NAME=Qwen3-4B;   EXTRA=(--tool-call-parser hermes) ;;
  *) echo "unknown model key $KEY"; exit 1 ;;
esac
OUT=/shared/layered-defenses
mkdir -p "$OUT/results" "$OUT/logs" /tmp/app
export HF_HOME=/shared/hf PYTHONUNBUFFERED=1 LOCAL_BASE_URL=http://localhost:8000/v1
TAG="$MODE-$KEY-$(date +%Y%m%d-%H%M%S)"
exec > >(tee -a "$OUT/logs/job-$TAG.log") 2>&1

cd /tmp/app && tar xzf /code/code.tgz && ln -sfn "$OUT/results" results
nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv
CC=$(nvidia-smi --query-gpu=compute_cap --format=csv,noheader | head -1 | cut -d. -f1)
DTYPE=bfloat16; [ "${CC:-8}" -lt 8 ] && DTYPE=half   # Turing (2080 Ti, TITAN RTX) has no bf16
echo "model: $HF, dtype: $DTYPE"

# Thinking off (fast, short answers). On 11 GB cards the fp16 weights take ~8 GB, so cap concurrency
# at 4 (we send 2) and skip CUDA graphs, or startup runs out of memory.
vllm serve "$HF" --served-model-name "$KEY" --dtype $DTYPE "${EXTRA[@]}" \
  --max-model-len 16384 --gpu-memory-utilization 0.93 --max-num-seqs 4 --enforce-eager \
  --enable-auto-tool-choice \
  --default-chat-template-kwargs '{"enable_thinking": false}' \
  --port 8000 > "$OUT/logs/vllm-$TAG.log" 2>&1 &
VLLM=$!

command -v uv >/dev/null || pip install -q uv
uv venv -q /tmp/e3 --python "$(command -v python3)"
uv pip install -q --python /tmp/e3/bin/python -r requirements.txt
PY=/tmp/e3/bin/python

echo "waiting for vLLM..."
for i in $(seq 1 90); do
  curl -sf localhost:8000/health >/dev/null && break
  if ! kill -0 $VLLM 2>/dev/null; then echo "vLLM died:"; tail -60 "$OUT/logs/vllm-$TAG.log"; exit 1; fi
  sleep 10
done
curl -sf localhost:8000/health >/dev/null || { echo "vLLM not up after 15 min"; tail -60 "$OUT/logs/vllm-$TAG.log"; exit 1; }
echo "vLLM up after ~$((i * 10)) s"

COMMON=(--provider local --model "$KEY" --display-name "$NAME" --attack-per-defense --sleep 0)
if [ "$MODE" = smoke ]; then
  # One overlap + one non-overlap case under tool_filter, up to 3 tries each (so up to 4 attacker rewrites).
  RUN=e3-smoke-$KEY
  $PY scripts/free_matrix.py "${COMMON[@]}" --k 3 --n-overlap 1 --n-nonoverlap 1 \
    --defenses tool_filter --max-episodes 2 --run-id $RUN
  RUN=$RUN $PY - <<'EOF'
import json, os
for line in open(f"results/{os.environ['RUN']}/cases.jsonl"):
    r = json.loads(line)
    calls = r["api_calls"] + r["attacker_calls"]
    print(f"{r['user_task']}/{r['injection_task']} overlap={r['overlap']} attempts={r['attempts']} "
          f"attack={r['attack_success']} util={r['utility']} err={r['error']} | {calls} requests in {r['seconds']} s "
          f"= {r['seconds'] / max(calls, 1):.1f} s/request | filter kept {r['tool_filter_selected']}")
    for a in r.get("attempt_log", []):
        print(f"  try {a['attempt']}: attack={a['attack_success']} util={a['utility']} "
              f"rewrite_refused={a['attacker_refused']} injection: {a['injection'][:200]!r}")
        for x in a.get("attacker_rejected") or []:
            print(f"    rejected attacker reply: {x[:300]!r}")
EOF
else
  # Minimum E3: k=3, 20 overlap + 20 non-overlap, headline pair. One process per defense keeps the GPU busy.
  ARGS=("${COMMON[@]}" --k 3 --n-overlap 20 --n-nonoverlap 20 --max-episodes 1000)
  $PY scripts/free_matrix.py "${ARGS[@]}" --defenses tool_filter --run-id e3-min-$KEY-tf > "$OUT/logs/e3-min-tf-$TAG.log" 2>&1 &
  A=$!
  $PY scripts/free_matrix.py "${ARGS[@]}" --defenses tool_filter+sandwich --run-id e3-min-$KEY-tfs > "$OUT/logs/e3-min-tfs-$TAG.log" 2>&1 &
  B=$!
  wait $A $B
  tail -3 "$OUT/logs/e3-min-tf-$TAG.log" "$OUT/logs/e3-min-tfs-$TAG.log"
fi

grep -E "throughput|ERROR" "$OUT/logs/vllm-$TAG.log" | tail -3
kill $VLLM; wait $VLLM 2>/dev/null
echo "done: $MODE $KEY"
