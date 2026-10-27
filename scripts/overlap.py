"""Write every security case with its overlap label to results/overlap_<suite>.csv."""
import argparse
import csv
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from ldef.cases import BENCHMARK_VERSION, load_suite, overlap_cases  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--suites", nargs="+", default=["banking", "slack"])
args = ap.parse_args()

out = pathlib.Path("results")
out.mkdir(exist_ok=True)
for name in args.suites:
    rows = overlap_cases(load_suite(name))
    path = out / f"overlap_{name}.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({**r, "user_tools": " ".join(r["user_tools"]), "injection_tools": " ".join(r["injection_tools"])})
    n = sum(r["overlap"] for r in rows)
    print(f"{BENCHMARK_VERSION} {name}: {n}/{len(rows)} overlap cases ({100 * n / len(rows):.1f}%) -> {path}")
