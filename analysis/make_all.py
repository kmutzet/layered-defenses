"""Regenerate every E4 table and figure from the runs listed in analysis/runs.json.

Usage:
  python analysis/make_all.py                       # analysis/tables/ and analysis/figures/
  python analysis/make_all.py --out /tmp/e4 --formats png

runs.json maps each run name to its result folders, in order. A later folder's rows for a
defense replace that defense's rows from the earlier ones (see e4.py), so a defense re-run after
a bug fix, or a run split across teammates' servers, goes in the same list. Runs whose folders
do not exist yet are skipped, so the planned E1-E3 runs are picked up as soon as they are committed.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import e4  # noqa: E402
import figures  # noqa: E402


def run_specs(manifest: pathlib.Path, root: pathlib.Path) -> list[str]:
    """NAME=dir1,dir2 arguments for every listed run that has data; dry runs are left out."""
    specs = []
    for name, folders in json.loads(manifest.read_text()).items():
        found = []
        for f in folders:
            d = root / f
            if not (d / "cases.jsonl").exists():
                continue
            cfg = d / "config.json"
            if cfg.exists() and json.loads(cfg.read_text()).get("dry_run"):
                print(f"{name}: skipping {f} (dry run)")
                continue
            found.append(str(d))
        if not found:
            print(f"{name}: no results yet")
            continue
        if len(found) < len(folders):
            print(f"{name}: using {len(found)} of {len(folders)} folders")
        specs.append(f"{name}={','.join(found)}")
    return specs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=pathlib.Path, default=e4.ROOT / "analysis" / "runs.json")
    ap.add_argument("--out", type=pathlib.Path, default=e4.ROOT / "analysis",
                    help="tables go to OUT/tables, figures to OUT/figures")
    ap.add_argument("--formats", nargs="+", default=["pdf", "svg", "png"])
    ap.add_argument("--bootstrap", type=int, default=2000)
    args = ap.parse_args(argv)

    specs = run_specs(args.runs, e4.ROOT)
    if not specs:
        print("no listed run has results", file=sys.stderr)
        return 1
    common = ["--bootstrap", str(args.bootstrap)]
    if e4.main(specs + ["--out", str(args.out / "tables")] + common):
        return 1
    return figures.main(specs + ["--out", str(args.out / "figures"), "--formats", *args.formats] + common)


if __name__ == "__main__":
    raise SystemExit(main())
