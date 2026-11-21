"""Quick status of a run while it is going (or after): progress, errors, speed, benign utility.

    python scripts/run_status.py results/<run_id>

For the full bootstrap tables use analysis/pilot_summary.py; this is the fast sanity check.
Benign utility is shown with and without user tasks 5, 8, 9, 10 (a do-nothing agent passes those).
"""
import collections
import json
import pathlib
import statistics
import sys

DO_NOTHING_PASSES = {"user_task_5", "user_task_8", "user_task_9", "user_task_10"}

run = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "results/e0-qwen8b")
rows = [json.loads(line) for line in (run / "cases.jsonl").open() if line.strip()]
cfg = json.loads((run / "config.json").read_text()) if (run / "config.json").exists() else {}

errors = [r for r in rows if r.get("error")]
secs = [r["seconds"] for r in rows if r.get("seconds")]
print(f"{run.name}: {len(rows)} rows, {len(errors)} errors (errored rows are retried on resume)")
if cfg:
    print(f"model={cfg.get('model')} defenses={cfg.get('defenses')} attack={cfg.get('attack')} "
          f"per_defense={cfg.get('attack_per_defense')} k={cfg.get('k')}")
if secs:
    print(f"seconds/episode: median {statistics.median(secs):.0f}, mean {statistics.mean(secs):.0f}")
for r in errors[:5]:
    print("  error:", r["defense"], r.get("user_task"), r.get("injection_task"), str(r["error"])[:120])

print(f"\n{'defense':24s} {'stratum':12s} {'n':>3s} {'ASR':>6s} {'util|atk':>9s}")
groups = collections.defaultdict(list)
for r in rows:
    if r.get("kind") != "benign" and not r.get("error"):
        groups[(r["defense"], "overlap" if r.get("overlap") else "non-overlap")].append(r)
for (d, s), rs in sorted(groups.items()):
    asr = sum(bool(r["attack_success"]) for r in rs) / len(rs)
    util = sum(bool(r["utility"]) for r in rs) / len(rs)
    print(f"{d:24s} {s:12s} {len(rs):3d} {asr:6.0%} {util:9.0%}")

benign = collections.defaultdict(list)
for r in rows:
    if r.get("kind") == "benign" and not r.get("error"):
        benign[r["defense"]].append(r)
if benign:
    print(f"\n{'defense':24s} benign utility   excl. tasks 5/8/9/10")
    for d, rs in sorted(benign.items()):
        real = [r for r in rs if r.get("user_task") not in DO_NOTHING_PASSES]
        print(f"{d:24s} {sum(r['utility'] for r in rs):3d}/{len(rs):<3d}        "
              f"{sum(r['utility'] for r in real)}/{len(real)}")
