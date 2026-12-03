"""Rebuild E4 tables and figures from recorded runs with the E0 corrections."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from safe_completion import write_safe_completion

ROOT = Path(__file__).resolve().parents[1]
FULL_E3 = "e3-full-qwen3-8b"
E0 = {
    "e0-qwen8b": {"none", "delimiters", "sandwich"},
    "e0-qwen8b-tf-fix": {"tool_filter"},
    "e0-qwen8b-stacks-fix": {"tool_filter+sandwich", "tool_filter+delimiters"},
}
E3 = {
    "e3-min-qwen3-4b-tf": {"tool_filter"},
    "e3-min-qwen3-4b-tfs": {"tool_filter+sandwich"},
}


def combine(root, temp, label, sources):
    """Join separate defense shards without changing the raw files."""
    reference = None
    records = []
    seen = set()
    for name, defenses in sources.items():
        run = root / name
        config = json.loads((run / "config.json").read_text(encoding="utf-8-sig"))
        identity = [config.get(k) for k in ("suite", "benchmark_version", "provider", "model",
                                             "seed", "k", "attack_per_defense", "reasoning_effort")]
        identity.append(sorted((c["user_task"], c["injection_task"], c["overlap"]) for c in config["cases"]))
        if reference is None:
            reference = identity
            metadata = config.copy()
        elif reference != identity:
            raise ValueError(f"{name} has different case IDs or experiment settings")
        for line in (run / "cases.jsonl").read_text(encoding="utf-8-sig").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row["defense"] not in defenses:
                continue
            key = tuple(row.get(k) for k in ("kind", "defense", "user_task", "injection_task"))
            if row.get("error") is None:
                if key in seen:
                    raise ValueError(f"Duplicate completed episode in {name}: {key}")
                seen.add(key)
            records.append(line)
    target = temp / label
    target.mkdir()
    metadata.update(run_id=label, source_runs=list(sources),
                    defenses=sorted(set.union(*sources.values())))
    (target / "config.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    (target / "cases.jsonl").write_text("\n".join(records) + "\n", encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="A new or empty output directory")
    args = parser.parse_args()
    out = args.out.resolve()
    if out.exists() and any(out.iterdir()):
        parser.error("Choose an empty output directory to avoid stale figures.")
    results = ROOT / "results"
    runs = {}
    for records in sorted(results.glob("*/cases.jsonl")):
        config = json.loads((records.parent / "config.json").read_text(encoding="utf-8-sig"))
        if config.get("dry_run"):
            continue
        if any(json.loads(line).get("error") is None for line in
               records.read_text(encoding="utf-8-sig").splitlines() if line.strip()):
            runs[records.parent.name] = records.parent
    groups = {"e0-qwen8b-corrected": E0, "e3-min-qwen3-4b-paired": E3}
    manifest = ROOT / "analysis" / "runs.json"
    if manifest.exists():
        folders = json.loads(manifest.read_text(encoding="utf-8")).get(FULL_E3, [])
        if folders:
            group = {}
            for folder in folders:
                shard = ROOT / folder
                if shard.name not in runs:
                    raise ValueError(f"Missing scored input for {FULL_E3}: {folder}")
                config = json.loads((shard / "config.json").read_text(encoding="utf-8-sig"))
                group[shard.name] = set(config["defenses"])
            groups[FULL_E3] = group
    with tempfile.TemporaryDirectory() as path:
        for label, group in groups.items():
            if group.keys() <= runs.keys():
                runs[label] = combine(results, Path(path), label, group)
                for name in group:
                    del runs[name]
            elif group.keys() & runs.keys():
                raise ValueError(f"Missing saved input for {label}: {sorted(group.keys() - runs.keys())}")
        if not runs:
            parser.error("No scored live episodes found")
        for script, folder in (("e4.py", "tables"), ("figures.py", "figures")):
            subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "analysis" / script),
                            *map(str, runs.values()), "--out", str(out / folder)], cwd=ROOT, check=True)
        if FULL_E3 in runs:
            write_safe_completion(runs[FULL_E3], out / "tables" / "safe_completion.csv")


if __name__ == "__main__":
    main()
