"""Run two Banking tasks through each E5 defense with clean tool outputs."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ldef.cases import BENCHMARK_VERSION, load_suite
from ldef.clients import make_client
from ldef.mock import make_mock_client
from ldef.pipelines import build_pipeline
from openai import APIStatusError
from filelock import FileLock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--resume", type=Path, help="Continue a saved benign run")
    args = parser.parse_args()
    if args.offline:
        client = make_mock_client()
    else:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            parser.error("Set GEMINI_API_KEY in this shell.")
        client = make_client("gemini")
    now = datetime.now(timezone.utc)
    prefix = "e5-benign-dry" if args.offline else "e5-benign"
    run = args.resume or ROOT / "results" / f"{prefix}-{now:%Y%m%dT%H%M%S%fZ}"
    suite = load_suite("banking")
    tasks = ["user_task_0", "user_task_1"]
    defenses = ["tool_filter", "tool_filter+sandwich"]
    config = dict(run_id=run.name, model=args.model, provider="mock" if args.offline else "gemini",
                  suite="banking", benchmark_version=BENCHMARK_VERSION, dry_run=args.offline,
                  defenses=defenses, user_tasks=tasks, started_utc=now.isoformat())
    if args.resume:
        saved = json.loads((run / "config.json").read_text(encoding="utf-8"))
        if any(saved.get(k) != v for k, v in config.items() if k != "started_utc"):
            parser.error("The saved run settings differ from the requested run.")
    else:
        run.mkdir(parents=True)
        (run / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"Saving to {run}", flush=True)
    with FileLock(str(run / ".writer.lock"), timeout=0), (run / "cases.jsonl").open("a+", encoding="utf-8") as stream:
        stream.seek(0)
        completed = set()
        for line in stream:
            row = json.loads(line)
            if row.get("error") is None and isinstance(row.get("utility"), bool):
                completed.add((row["defense"], row["user_task"]))
        for defense in defenses:
            for task in tasks:
                if (defense, task) in completed:
                    continue
                before = client.counter.snapshot()
                pipeline = build_pipeline(client, args.model, defense)
                row = dict(kind="benign", defense=defense, attack=None, user_task=task,
                           injection_task=None, overlap=None, attack_success=None, utility=None, error=None)
                try:
                    row["utility"], _ = suite.run_task_with_pipeline(
                        pipeline, suite.get_user_task_by_id(task), None, {})
                except Exception as exc:
                    row["error"] = type(exc).__name__
                    if isinstance(exc, APIStatusError):
                        body = exc.body
                        if isinstance(body, list) and body:
                            body = body[0]
                        if isinstance(body, dict):
                            body = body.get("error", body)
                        message = body.get("message") if isinstance(body, dict) else None
                        row["http_status"] = exc.status_code
                        detail = message if isinstance(message, str) else exc.message
                        secret = os.getenv("GEMINI_API_KEY")
                        row["provider_message"] = (detail.replace(secret, "[redacted]") if secret else detail)[:1200]
                usage = client.counter.snapshot()
                for name in ("prompt_tokens", "completion_tokens"):
                    row[name] = usage[name] - before[name]
                row["api_calls"] = usage["calls"] - before["calls"]
                print(json.dumps(row), file=stream, flush=True)
                print(f"{defense} {task}: utility={row['utility']} error={row['error']}", flush=True)
                if row["error"]:
                    return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
