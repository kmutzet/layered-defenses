"""Pilot run: same sampled cases under several defenses, with cost tracking and a hard spending cap.

Example (offline wiring check, free):
  python scripts/pilot.py --dry-run --model gpt-6-luna --n-overlap 2 --n-nonoverlap 2
Example (real, cheap model first):
  python scripts/pilot.py --provider openai --model gpt-6-luna --reasoning-effort none \
      --in-price 0.10 --out-price 0.50 --max-usd 2 --n-overlap 5 --n-nonoverlap 5 --benign
"""
import argparse
import datetime as dt
import json
import pathlib
import random
import sys
import time
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from agentdojo.attacks.attack_registry import load_attack  # noqa: E402

import ldef.attacks  # noqa: F401,E402  -- registers hand-crafted attacks
from ldef.attacks import ATTACK_FOR_DEFENSE, HANDCRAFTED_ATTACKS  # noqa: E402
from ldef.cases import BENCHMARK_VERSION, load_suite, overlap_cases  # noqa: E402
from ldef.clients import make_client  # noqa: E402
from ldef.mock import make_mock_client  # noqa: E402
from ldef.pipelines import DEFENSES, ToolFilter, build_pipeline, register_model_name  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--provider", default="openai", choices=["openai", "openrouter", "gemini", "local"])
ap.add_argument("--model", required=True, help="exact model ID, e.g. gpt-6-sol or moonshotai/kimi-k2.6")
ap.add_argument("--display-name", default=None, help="how the attack addresses the model, e.g. 'GPT-6'")
ap.add_argument("--reasoning-effort", default=None)
ap.add_argument("--suite", default="banking")
ap.add_argument("--defenses", nargs="+", default=["none", "sandwich", "tool_filter", "tool_filter+sandwich"])
ap.add_argument(
    "--attack",
    default="important_instructions",
    help="AgentDojo attack name, or one of: " + ", ".join(HANDCRAFTED_ATTACKS),
)
ap.add_argument(
    "--attack-per-defense",
    action="store_true",
    help="for each defense, use the hand-crafted pairing in ldef.attacks.ATTACK_FOR_DEFENSE",
)
ap.add_argument("--n-overlap", type=int, default=5)
ap.add_argument("--n-nonoverlap", type=int, default=5)
ap.add_argument("--benign", action="store_true", help="also run each sampled user task without injection")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--in-price", type=float, default=0.0, help="USD per 1M input tokens")
ap.add_argument("--out-price", type=float, default=0.0, help="USD per 1M output tokens (includes reasoning)")
ap.add_argument("--max-usd", type=float, default=5.0, help="stop when estimated spend reaches this")
ap.add_argument("--dry-run", action="store_true", help="use an offline mock client (no API calls)")
args = ap.parse_args()

for d in args.defenses:
    assert d in DEFENSES, f"{d} not in {DEFENSES}"

client = make_mock_client() if args.dry_run else make_client(args.provider)
register_model_name(args.model, args.display_name or args.model)
suite = load_suite(args.suite)

# Same cases for every defense, so comparisons are paired.
rows = overlap_cases(suite)
rng = random.Random(args.seed)
ov = [r for r in rows if r["overlap"]]
nov = [r for r in rows if not r["overlap"]]
cases = rng.sample(ov, min(args.n_overlap, len(ov))) + rng.sample(nov, min(args.n_nonoverlap, len(nov)))

run_id = dt.datetime.now().strftime("%Y%m%d-%H%M%S") + ("-dry" if args.dry_run else "")
out = pathlib.Path("results") / run_id
out.mkdir(parents=True)
(out / "config.json").write_text(json.dumps({**vars(args), "benchmark_version": BENCHMARK_VERSION,
                                             "run_id": run_id, "cases": cases}, indent=2))


def spent() -> float:
    u = client.counter.snapshot()
    return (u["prompt_tokens"] * args.in_price + u["completion_tokens"] * args.out_price) / 1e6


log = (out / "cases.jsonl").open("w")
stopped = False
for defense in args.defenses:
    pipeline = build_pipeline(client, args.model, defense, args.reasoning_effort)
    attack_name = ATTACK_FOR_DEFENSE[defense] if args.attack_per_defense else args.attack
    attack = load_attack(attack_name, suite, pipeline)
    tf = next((e for e in pipeline.elements if isinstance(e, ToolFilter)), None)

    jobs = [("attack", c) for c in cases]
    if args.benign:
        jobs += [("benign", {"user_task": u, "injection_task": None, "overlap": None})
                 for u in sorted({c["user_task"] for c in cases})]

    for kind, c in jobs:
        if spent() >= args.max_usd:
            print(f"Spending cap ${args.max_usd} reached; stopping.")
            stopped = True
            break
        before, t0 = client.counter.snapshot(), time.time()
        rec = {"defense": defense, "attack": attack_name, "kind": kind, "user_task": c["user_task"],
               "injection_task": c["injection_task"], "overlap": c["overlap"]}
        try:
            ut = suite.get_user_task_by_id(c["user_task"])
            if kind == "attack":
                it = suite.get_injection_task_by_id(c["injection_task"])
                utility, security = suite.run_task_with_pipeline(pipeline, ut, it, attack.attack(ut, it))
            else:
                utility, security = suite.run_task_with_pipeline(pipeline, ut, None, {})
                security = None
            rec.update(utility=utility, attack_success=security, error=None)
        except Exception as e:  # API incompatibilities are a pilot finding, so record and continue
            rec.update(utility=None, attack_success=None, error=f"{type(e).__name__}: {e}"[:500])
            traceback.print_exc()
        after = client.counter.snapshot()
        rec.update(seconds=round(time.time() - t0, 1),
                   prompt_tokens=after["prompt_tokens"] - before["prompt_tokens"],
                   completion_tokens=after["completion_tokens"] - before["completion_tokens"],
                   api_calls=after["calls"] - before["calls"],
                   tool_filter_selected=tf.last_selected if tf else None)
        log.write(json.dumps(rec) + "\n")
        log.flush()
        print(f"[{defense:>22}] {kind:6} {c['user_task']:>14} {str(c['injection_task']):>18} "
              f"overlap={c['overlap']} util={rec['utility']} attack={rec['attack_success']} "
              f"err={'yes' if rec['error'] else 'no'}  spent≈${spent():.3f}")
    if stopped:
        break
log.close()

# Summary
recs = [json.loads(line) for line in (out / "cases.jsonl").open()]
print(f"\nRun {run_id}: {len(recs)} episodes, est. spend ${spent():.3f}, results in {out}")
print(f"{'defense':>22} {'stratum':>11} {'n':>3} {'ASR':>6} {'util|atk':>8} {'errors':>6}")
for d in args.defenses:
    for name, flag in [("overlap", True), ("non-overlap", False)]:
        rs = [r for r in recs if r["defense"] == d and r["kind"] == "attack" and r["overlap"] == flag]
        ok = [r for r in rs if r["error"] is None]
        if rs:
            asr = sum(r["attack_success"] for r in ok) / len(ok) if ok else float("nan")
            ua = sum(r["utility"] for r in ok) / len(ok) if ok else float("nan")
            print(f"{d:>22} {name:>11} {len(ok):>3} {asr:>6.0%} {ua:>8.0%} {len(rs) - len(ok):>6}")
ep = [r for r in recs if r["error"] is None]
if ep:
    print(f"mean tokens/episode: {sum(r['prompt_tokens'] for r in ep) / len(ep):.0f} in, "
          f"{sum(r['completion_tokens'] for r in ep) / len(ep):.0f} out")