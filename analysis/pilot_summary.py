"""Offline analysis helpers for pilot ``cases.jsonl`` runs (no API key).

Usage:
  python analysis/pilot_summary.py results/<run_id>
  python analysis/pilot_summary.py results/<run_id> --bootstrap 1000
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys
from collections import defaultdict


def load_recs(run_dir: pathlib.Path) -> list[dict]:
    path = run_dir / "cases.jsonl"
    return [json.loads(line) for line in path.open() if line.strip()]


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else float("nan")


def bootstrap_ci(xs: list[float], n_boot: int, seed: int = 0, alpha: float = 0.05) -> tuple[float, float, float]:
    """Return (mean, lo, hi) for a two-sided (1-alpha) percentile bootstrap CI."""
    if not xs:
        return float("nan"), float("nan"), float("nan")
    rng = random.Random(seed)
    boots = []
    n = len(xs)
    for _ in range(n_boot):
        sample = [xs[rng.randrange(n)] for _ in range(n)]
        boots.append(_mean(sample))
    boots.sort()
    lo = boots[int(alpha / 2 * n_boot)]
    hi = boots[int((1 - alpha / 2) * n_boot) - 1]
    return _mean(xs), lo, hi


def paired_diff_ci(
    a: dict[tuple, float],
    b: dict[tuple, float],
    n_boot: int,
    seed: int = 0,
) -> tuple[int, float, float, float]:
    """Paired differences on shared keys (e.g. same user_task, injection_task)."""
    keys = sorted(set(a) & set(b))
    diffs = [a[k] - b[k] for k in keys]
    mean, lo, hi = bootstrap_ci(diffs, n_boot=n_boot, seed=seed)
    return len(keys), mean, lo, hi


def summarize(recs: list[dict], n_boot: int) -> None:
    attack = [r for r in recs if r.get("kind") == "attack" and r.get("error") is None]
    by = defaultdict(list)
    for r in attack:
        stratum = "overlap" if r.get("overlap") else "non-overlap"
        by[(r["defense"], stratum)].append(r)

    print(f"{'defense':>22} {'stratum':>11} {'n':>3} {'ASR':>14} {'util|atk':>14}")
    for (defense, stratum), rs in sorted(by.items()):
        asr_vals = [1.0 if r["attack_success"] else 0.0 for r in rs]
        util_vals = [1.0 if r["utility"] else 0.0 for r in rs]
        asr_m, asr_lo, asr_hi = bootstrap_ci(asr_vals, n_boot=n_boot)
        ut_m, ut_lo, ut_hi = bootstrap_ci(util_vals, n_boot=n_boot, seed=1)
        print(
            f"{defense:>22} {stratum:>11} {len(rs):>3} "
            f"{asr_m:5.0%}[{asr_lo:4.0%},{asr_hi:4.0%}] "
            f"{ut_m:5.0%}[{ut_lo:4.0%},{ut_hi:4.0%}]"
        )

    # Paired stack vs best single (tool_filter) on overlap, if both present.
    def asr_map(defense: str, overlap: bool) -> dict[tuple, float]:
        out = {}
        for r in attack:
            if r["defense"] != defense or bool(r.get("overlap")) != overlap:
                continue
            out[(r["user_task"], r["injection_task"])] = 1.0 if r["attack_success"] else 0.0
        return out

    for stack in ("tool_filter+sandwich", "tool_filter+delimiters"):
        if not any(r["defense"] == stack for r in attack):
            continue
        for stratum, flag in (("overlap", True), ("non-overlap", False)):
            n, mean, lo, hi = paired_diff_ci(
                asr_map("tool_filter", flag), asr_map(stack, flag), n_boot=n_boot, seed=2
            )
            if n == 0:
                continue
            # positive mean => tool_filter has higher ASR than stack (stack helps)
            print(
                f"paired ASR(tool_filter - {stack}) {stratum}: "
                f"n={n} diff={mean:+.1%} CI95=[{lo:+.1%},{hi:+.1%}]"
            )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir", type=pathlib.Path, help="results/<run_id> directory")
    ap.add_argument("--bootstrap", type=int, default=1000)
    args = ap.parse_args()
    if not (args.run_dir / "cases.jsonl").exists():
        print(f"missing {args.run_dir / 'cases.jsonl'}", file=sys.stderr)
        return 1
    cfg = args.run_dir / "config.json"
    if cfg.exists():
        print("config:", json.dumps(json.loads(cfg.read_text()), indent=2)[:500], "...")
    summarize(load_recs(args.run_dir), n_boot=args.bootstrap)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
