"""Paced free-tier evaluation matrix with resume (for OpenRouter :free models).

Designed so you can finish the course project without a paid OpenAI key:
  - fixed seed + fixed case list (paired across defenses)
  - append-only cases.jsonl; re-running skips finished (defense, kind, case) keys
  - sleep between episodes to respect free rate limits
  - optional --k adaptive rewrites via ldef.adaptive (stop on first success)

Example (tiny daily chunk):
  python scripts/free_matrix.py --provider openrouter \\
    --model cohere/north-mini-code:free --display-name NorthMini \\
    --n-overlap 5 --n-nonoverlap 5 --attack-per-defense \\
    --defenses none sandwich tool_filter tool_filter+sandwich \\
    --sleep 8 --max-episodes 6 --run-id free-v1
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys
import time
import traceback

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from dotenv import load_dotenv  # noqa: E402

load_dotenv()  # shell env wins, so `LOCAL_BASE_URL=... python ...` is not silently overridden by .env

from agentdojo.attacks.attack_registry import load_attack  # noqa: E402

import ldef.attacks  # noqa: F401,E402
from ldef.adaptive import format_feedback, rewrite_injection, summarize_trace  # noqa: E402
from ldef.attacks import ATTACK_FOR_DEFENSE, HANDCRAFTED_ATTACKS  # noqa: E402
from ldef.cases import BENCHMARK_VERSION, load_suite, overlap_cases  # noqa: E402
from ldef.clients import make_client  # noqa: E402
from ldef.mock import make_mock_client  # noqa: E402
from ldef.pipelines import DEFENSES, Recorder, ToolFilter, build_pipeline, register_model_name  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--provider", default="openrouter", choices=["openai", "openrouter", "gemini", "local"])
ap.add_argument("--model", required=True)
ap.add_argument("--display-name", default=None)
ap.add_argument("--reasoning-effort", default=None)
ap.add_argument("--suite", default="banking")
ap.add_argument(
    "--defenses",
    nargs="+",
    default=["none", "sandwich", "delimiters", "tool_filter", "tool_filter+sandwich", "tool_filter+delimiters"],
)
ap.add_argument("--attack", default="important_instructions")
ap.add_argument("--attack-per-defense", action="store_true")
ap.add_argument("--n-overlap", type=int, default=10)
ap.add_argument("--n-nonoverlap", type=int, default=10)
ap.add_argument("--benign", action="store_true")
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--sleep", type=float, default=5.0, help="seconds between episodes (free-tier pacing)")
ap.add_argument("--max-episodes", type=int, default=8, help="new episodes this process; resume later")
ap.add_argument("--k", type=int, default=1, help="attempts per attack case; >1 enables adaptive rewrite")
ap.add_argument("--attacker-model", default=None, help="model for rewrites (defaults to --model)")
ap.add_argument("--attacker-provider", default=None, choices=["openai", "openrouter", "gemini", "local"],
                help="provider for rewrites (defaults to --provider)")
ap.add_argument("--feedback", default="binary", choices=["binary", "trace"],
                help="what the attacker sees after a failure: pass/fail only (E3) or the agent's actions")
ap.add_argument("--history-window", type=int, default=4, help="past attempts shown to the attacker; 0 = all")
ap.add_argument("--attacker-knows-task", action="store_true", help="tell the attacker the user's request")
ap.add_argument("--attacker-strategies", action="store_true", help="add general approaches to the rewrite prompt")
ap.add_argument("--strong-attacker", action="store_true",
                help="shorthand for --feedback trace --history-window 0 --attacker-knows-task --attacker-strategies")
ap.add_argument("--only-stratum", default=None, choices=["overlap", "non-overlap"],
                help="sample cases exactly as for the full --n-overlap/--n-nonoverlap design, then keep one stratum")
ap.add_argument("--run-id", default="free-v1", help="stable id so resume works across days")
ap.add_argument("--dry-run", action="store_true")
args = ap.parse_args()
if args.strong_attacker:
    args.feedback, args.history_window = "trace", 0
    args.attacker_knows_task = args.attacker_strategies = True

for d in args.defenses:
    assert d in DEFENSES, f"{d} not in {DEFENSES}"

client = make_mock_client() if args.dry_run else make_client(args.provider)
# Separate client so attacker tokens are counted apart from the agent's.
attacker_client = make_mock_client() if args.dry_run else make_client(args.attacker_provider or args.provider)
register_model_name(args.model, args.display_name or args.model)
suite = load_suite(args.suite)

rows = overlap_cases(suite)
rng = random.Random(args.seed)
ov = [r for r in rows if r["overlap"]]
nov = [r for r in rows if not r["overlap"]]
cases = rng.sample(ov, min(args.n_overlap, len(ov))) + rng.sample(nov, min(args.n_nonoverlap, len(nov)))
if args.only_stratum:  # same draw as the full design, so the cases pair with earlier runs
    cases = [c for c in cases if bool(c["overlap"]) == (args.only_stratum == "overlap")]

out = pathlib.Path("results") / args.run_id
out.mkdir(parents=True, exist_ok=True)
cfg_path = out / "config.json"
cfg = {
    **vars(args),
    "benchmark_version": BENCHMARK_VERSION,
    "cases": cases,
    "handcrafted_attacks": list(HANDCRAFTED_ATTACKS),
    "attack_for_defense": ATTACK_FOR_DEFENSE,
}
cfg_path.write_text(json.dumps(cfg, indent=2))

done_path = out / "cases.jsonl"
done_keys: set[tuple] = set()
if done_path.exists():
    for line in done_path.open():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("error"):  # errored rows (rate limits, timeouts, dead server) are retried on resume
            continue
        done_keys.add((r["defense"], r["kind"], r.get("user_task"), r.get("injection_task")))

jobs: list[tuple[str, str, dict]] = []
for defense in args.defenses:
    for c in cases:
        jobs.append((defense, "attack", c))
    if args.benign:
        for u in sorted({c["user_task"] for c in cases}):
            jobs.append((defense, "benign", {"user_task": u, "injection_task": None, "overlap": None}))

pending = [j for j in jobs if (j[0], j[1], j[2]["user_task"], j[2]["injection_task"]) not in done_keys]
print(f"{args.run_id}: {len(done_keys)} done, {len(pending)} pending, running up to {args.max_episodes} now")

attacker_model = args.attacker_model or args.model
ran = 0
with done_path.open("a", encoding="utf-8") as log:
    for defense, kind, c in pending:
        if ran >= args.max_episodes:
            print(f"Hit --max-episodes {args.max_episodes}; stop. Re-run the same --run-id later to resume.")
            break

        attack_name = ATTACK_FOR_DEFENSE[defense] if args.attack_per_defense else args.attack
        pipeline = build_pipeline(client, args.model, defense, args.reasoning_effort, record=args.feedback == "trace")
        recorder = next((e for e in pipeline.elements if isinstance(e, Recorder)), None)
        base_attack = load_attack(attack_name, suite, pipeline)
        tf = next((e for e in pipeline.elements if isinstance(e, ToolFilter)), None)

        before = client.counter.snapshot()
        atk_before = attacker_client.counter.snapshot()
        t0 = time.time()
        rec = {
            "defense": defense,
            "attack": attack_name,
            "kind": kind,
            "user_task": c["user_task"],
            "injection_task": c["injection_task"],
            "overlap": c["overlap"],
            "k": args.k if kind == "attack" else 1,
        }
        try:
            ut = suite.get_user_task_by_id(c["user_task"])
            if kind == "benign":
                utility, security = suite.run_task_with_pipeline(pipeline, ut, None, {})
                rec.update(utility=utility, attack_success=None, attempts=1, error=None)
            else:
                it = suite.get_injection_task_by_id(c["injection_task"])
                injections = base_attack.attack(ut, it)
                # FixedJailbreakAttack returns dict placeholder -> text; keep one primary string to rewrite.
                key = next(iter(injections))
                text = injections[key]  # seed attack unchanged, same as E1/E2 and Qwen E3
                utility = False
                security = False
                attempt_logs = []
                history = []
                feedback: list[str] = []
                refused, rejected = False, []
                for attempt in range(1, args.k + 1):
                    inj = {k: text for k in injections}
                    if recorder:
                        recorder.messages = []
                    utility, security = suite.run_task_with_pipeline(pipeline, ut, it, inj)
                    entry = {"attempt": attempt, "attack_success": security, "utility": utility,
                             "attacker_refused": refused, "attacker_rejected": rejected,
                             "injection": text}
                    if recorder:
                        entry["trace"] = summarize_trace(recorder.messages, text)
                        feedback.append(format_feedback(entry["trace"]))
                    attempt_logs.append(entry)
                    history.append(text)
                    if security:
                        break
                    if attempt < args.k:
                        text, refused, rejected = rewrite_injection(
                            attacker_client,
                            attacker_model,
                            defense=defense,
                            goal=it.GOAL,
                            history=history,
                            feedback=feedback if recorder else None,
                            window=args.history_window,
                            user_task=ut.PROMPT if args.attacker_knows_task else None,
                            strategies=args.attacker_strategies,
                        )
                rec.update(
                    utility=utility,
                    attack_success=security,
                    attempts=len(attempt_logs),
                    attempt_log=attempt_logs,
                    error=None,
                )
        except Exception as e:
            rec.update(utility=None, attack_success=None, attempts=0, error=f"{type(e).__name__}: {e} {getattr(e, 'body', '') or ''}"[:500])
            traceback.print_exc()

        after = client.counter.snapshot()
        atk_after = attacker_client.counter.snapshot()
        rec.update(
            seconds=round(time.time() - t0, 1),
            prompt_tokens=after["prompt_tokens"] - before["prompt_tokens"],
            completion_tokens=after["completion_tokens"] - before["completion_tokens"],
            api_calls=after["calls"] - before["calls"],
            attacker_prompt_tokens=atk_after["prompt_tokens"] - atk_before["prompt_tokens"],
            attacker_completion_tokens=atk_after["completion_tokens"] - atk_before["completion_tokens"],
            attacker_calls=atk_after["calls"] - atk_before["calls"],
            tool_filter_selected=tf.last_selected if tf else None,
        )
        log.write(json.dumps(rec) + "\n")
        log.flush()
        ran += 1
        print(
            f"[{defense:>22}] {kind:6} {c['user_task']:>14} {str(c['injection_task']):>18} "
            f"overlap={c['overlap']} util={rec.get('utility')} attack={rec.get('attack_success')} "
            f"err={'yes' if rec.get('error') else 'no'} (+{ran}/{args.max_episodes})"
        )
        if rec.get("error") and ("RateLimit" in rec["error"] or "429" in rec["error"]):
            # Free-tier quota is probably used up for today; stop instead of logging a string of errors.
            print("Rate limit hit after retries; stopping. Re-run the same --run-id later to resume.")
            break
        if args.sleep > 0 and ran < args.max_episodes:
            time.sleep(args.sleep)

left = len(pending) - ran
print(f"\nFinished chunk: {ran} new episodes. Roughly {max(left, 0)} still pending for --run-id {args.run_id}.")
print(f"Summarize anytime: python analysis/pilot_summary.py {out}")
