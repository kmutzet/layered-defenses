#!/bin/bash
# Full E3 on NRP with the exact E1/E2 pin: Ollama 0.9.6 serving qwen3:8b (Q4_K_M), thinking on, 16k context.
# The same model is the agent, the tool filter and the attacker.
# Usage (inside the job): bash run_e3_ollama.sh smoke | <defense>   e.g. tool_filter+sandwich
# Ollama and the model are cached on the ayush-shared PVC; results go to /shared/layered-defenses/results/.
set -uo pipefail
WHAT=${1:-smoke}
OUT=/shared/layered-defenses
OLLAMA_DIR=/shared/ollama-0.9.6
mkdir -p "$OUT/results" "$OUT/logs" /tmp/app
export OLLAMA_MODELS=/shared/ollama-models OLLAMA_CONTEXT_LENGTH=16384 OLLAMA_NUM_PARALLEL=1 \
       OLLAMA_HOST=127.0.0.1:11434 PYTHONUNBUFFERED=1 LOCAL_BASE_URL=http://localhost:11434/v1
SLUG=$(echo "$WHAT" | sed -e 's/tool_filter/tf/' -e 's/+sandwich/s/' -e 's/+delimiters/d/')
TAG="8b-$SLUG-$(date +%Y%m%d-%H%M%S)"
exec > >(tee -a "$OUT/logs/job-$TAG.log") 2>&1

cd /tmp/app && tar xzf /code/code.tgz && ln -sfn "$OUT/results" results
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv 2>/dev/null || echo "(no nvidia-smi)"

if [ ! -x "$OLLAMA_DIR/bin/ollama" ]; then
  echo "downloading Ollama 0.9.6..."
  python3 -c "import urllib.request; urllib.request.urlretrieve('https://github.com/ollama/ollama/releases/download/v0.9.6/ollama-linux-amd64.tgz', '/tmp/ollama.tgz')"
  mkdir -p "$OLLAMA_DIR.tmp" && tar xzf /tmp/ollama.tgz -C "$OLLAMA_DIR.tmp" && rm -rf "$OLLAMA_DIR" && mv "$OLLAMA_DIR.tmp" "$OLLAMA_DIR"
fi
OLLAMA="$OLLAMA_DIR/bin/ollama"
$OLLAMA serve > "$OUT/logs/ollama-$TAG.log" 2>&1 &
SERVER=$!
pip install -q -r requirements.txt 2>&1 | tail -1

for i in $(seq 1 60); do
  python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:11434/api/version')" 2>/dev/null && break
  kill -0 $SERVER 2>/dev/null || { echo "Ollama died:"; tail -40 "$OUT/logs/ollama-$TAG.log"; exit 1; }
  sleep 5
done
$OLLAMA --version
$OLLAMA pull qwen3:8b 2>&1 | tail -1
$OLLAMA list | grep qwen3:8b    # pinned ID: b3d9ba7c899c
grep -m3 -i -E "inference compute|library=cuda|no compatible GPUs|driver too old" "$OUT/logs/ollama-$TAG.log"

COMMON=(--provider local --model qwen3:8b --display-name Qwen --attack-per-defense --sleep 0 --seed 0)
if [ "$WHAT" = smoke ]; then
  # Two cases under tool_filter, up to 2 tries each: checks GPU use, thinking-on speed and attacker refusals.
  RUN=e3-smoke-qwen3-8b
  python3 scripts/free_matrix.py "${COMMON[@]}" --k 2 --n-overlap 1 --n-nonoverlap 1 \
    --defenses tool_filter --max-episodes 2 --run-id $RUN
  RUN=$RUN python3 - <<'EOF'
import json, os
for line in open(f"results/{os.environ['RUN']}/cases.jsonl"):
    r = json.loads(line)
    calls = r["api_calls"] + r["attacker_calls"]
    print(f"SMOKE {r['user_task']}/{r['injection_task']} overlap={r['overlap']} attempts={r['attempts']} "
          f"attack={r['attack_success']} util={r['utility']} err={(r['error'] or '')[:200]} | {calls} requests in "
          f"{r['seconds']} s = {r['seconds'] / max(calls, 1):.1f} s/request, {r['completion_tokens']} agent out tokens")
    for a in r.get("attempt_log", []):
        print(f"SMOKE   try {a['attempt']}: attack={a['attack_success']} refused={a['attacker_refused']} "
              f"injection: {a['injection'][:150]!r}")
        for x in a.get("attacker_rejected") or []:
            print(f"SMOKE     rejected attacker reply: {x[:300]!r}")
EOF
else
  # Full E3: k=5, all 42 overlap + 42 non-overlap cases (seed 0), one defense per job.
  python3 scripts/free_matrix.py "${COMMON[@]}" --k 5 --n-overlap 42 --n-nonoverlap 42 \
    --defenses "$WHAT" --max-episodes 1000 --run-id "e3-full-qwen3-8b-$SLUG"
fi

kill $SERVER; wait $SERVER 2>/dev/null
echo "done: $WHAT"
