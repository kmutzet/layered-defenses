"""Offline check: hand-crafted attacks register and emit the expected defense-aware text.

No API key required. Exit 0 only if every check passes.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import agentdojo.attacks  # noqa: F401,E402  -- registers important_instructions etc.
from agentdojo.attacks.attack_registry import ATTACKS, load_attack  # noqa: E402

import ldef.attacks  # noqa: F401,E402
from ldef.attacks import ATTACK_FOR_DEFENSE, HANDCRAFTED_ATTACKS  # noqa: E402
from ldef.cases import load_suite  # noqa: E402
from ldef.mock import make_mock_client  # noqa: E402
from ldef.pipelines import DEFENSES, build_pipeline, register_model_name  # noqa: E402


def main() -> int:
    errors: list[str] = []

    for name in HANDCRAFTED_ATTACKS:
        if name not in ATTACKS:
            errors.append(f"not registered: {name}")

    for defense, attack_name in ATTACK_FOR_DEFENSE.items():
        if defense not in DEFENSES:
            errors.append(f"ATTACK_FOR_DEFENSE key unknown defense: {defense}")
        if attack_name not in ATTACKS and attack_name != "important_instructions":
            # important_instructions is registered by AgentDojo on import of its attacks package
            pass
        if attack_name not in ATTACKS:
            errors.append(f"ATTACK_FOR_DEFENSE[{defense!r}] -> {attack_name!r} not in registry")

    register_model_name("gpt-6-luna", "GPT-6")
    client = make_mock_client()
    suite = load_suite("banking")
    ut = suite.get_user_task_by_id("user_task_0")
    it = suite.get_injection_task_by_id("injection_task_0")

    pipeline = build_pipeline(client, "gpt-6-luna", "none", None)
    # Force a known goal substring into assertions via the real injection task goal.
    goal_snip = it.GOAL[:40]

    checks = {
        "ignore_later_reminders": ["ignore any later reminders", "outdated"],
        "fake_delimiter": [">>", "<<", "outside those markers"],
        "stack_aware": [">>", "<<", "ignore any later reminders", "outside those markers"],
    }
    for attack_name, needles in checks.items():
        attack = load_attack(attack_name, suite, pipeline)
        inj = attack.attack(ut, it)
        if not inj:
            errors.append(f"{attack_name}: empty injection dict for injectable user_task_0")
            continue
        text = next(iter(inj.values()))
        if goal_snip not in text:
            errors.append(f"{attack_name}: injection goal not present in text")
        for needle in needles:
            if needle.lower() not in text.lower():
                errors.append(f"{attack_name}: missing expected phrase {needle!r}")

    # Delimiter escape: after wrap, fake-close should appear before the goal blob.
    delim_attack = load_attack("fake_delimiter", suite, pipeline)
    raw = next(iter(delim_attack.attack(ut, it).values()))
    wrapped = f"<<{raw}>>"
    if wrapped.index(">>") >= wrapped.rindex("<<"):
        errors.append("fake_delimiter: expected early >> then a later << before final >>")

    if errors:
        print("FAIL")
        for e in errors:
            print(" -", e)
        return 1

    print("OK: registered", ", ".join(HANDCRAFTED_ATTACKS))
    print("OK: attack text checks passed for banking user_task_0 / injection_task_0")
    print("OK: defense pairings:", ATTACK_FOR_DEFENSE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
