"""Summarize final task utility and attack failure in the same scored E3 episode."""
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import e4


def write_safe_completion(run, destination):
    config = json.loads((run / "config.json").read_text(encoding="utf-8"))
    expected = {(c["user_task"], c["injection_task"]): c["overlap"] for c in config["cases"]}
    by_defense = {defense: {} for defense in config["defenses"]}
    for row in e4.load_run(run):
        if row["kind"] != "attack" or row.get("error") is not None:
            continue
        key = e4.case_key(row)
        cases = by_defense[row["defense"]]
        if key in cases or key not in expected or expected[key] != row["overlap"]:
            raise ValueError(f"Duplicate or unexpected scored case: {row['defense']} {key}")
        attempts = row["attempt_log"]
        if (not attempts or len(attempts) > config["k"]
                or any(type(a["attack_success"]) is not bool for a in attempts)
                or type(row["utility"]) is not bool
                or row["utility"] is not attempts[-1]["utility"]):
            raise ValueError(f"Incomplete scores for {row['defense']} {key}")
        breached = e4.success_at(row, config["k"])
        if breached is not row["attack_success"] or (not breached and len(attempts) != config["k"]):
            raise ValueError(f"Inconsistent attack outcome for {row['defense']} {key}")
        cases[key] = row["utility"] and not breached

    rows = []
    excluded = e4.DO_NOTHING_TASKS[config["suite"]]
    for defense, cases in by_defense.items():
        if cases.keys() != expected.keys():
            raise ValueError(f"Incomplete case coverage for {defense}")
        for overlap in (True, False):
            for population in ("all", "excluding_do_nothing"):
                scores = [safe for key, safe in cases.items() if expected[key] == overlap
                          and (population == "all" or key[0] not in excluded)]
                count = sum(scores)
                rows.append(dict(run=config["run_id"], defense=defense,
                                 stratum="overlap" if overlap else "non-overlap",
                                 k=config["k"], population=population, n=len(scores),
                                 safe_completions=count,
                                 rate=count / len(scores) if scores else None))
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
