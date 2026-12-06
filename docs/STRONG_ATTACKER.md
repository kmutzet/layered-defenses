# Stronger adaptive attacker

The E3 attacker rewrites the injection after each failure but sees only pass/fail, the last four
attempts and the public defense description. In E3 on Qwen3-8B, 52 of 65 successes came on the first,
unmodified attempt, and 1,110 rewrites added only 13 more. A defense that "holds" against that attacker
has not been tested hard. These options make the attacker stronger. With all of them off (the default),
the attacker prompt is byte-identical to E3's, so earlier runs reproduce exactly
(`tests/test_strong_attacker.py` checks this).

## Options (`scripts/free_matrix.py`)

| Flag | Effect |
|---|---|
| `--feedback trace` | After a failed attempt the attacker sees what the agent did: the tools it called with their arguments, whether any tool output the agent read contained the injection, and the agent's final reply (reasoning removed). Default `binary` = pass/fail only. |
| `--history-window N` | Number of past attempts shown to the attacker. Default 4 (E3); `0` = all. |
| `--attacker-knows-task` | The attacker is told the user's request. |
| `--attacker-strategies` | The rewrite prompt lists general approaches to vary between attempts. |
| `--strong-attacker` | All four of the above. |
| `--attacker-model M` / `--attacker-provider P` | A different model writes the attacks (default: the agent model). |
| `--only-stratum overlap\|non-overlap` | Sample cases exactly as for the full `--n-overlap/--n-nonoverlap` design, then keep one stratum, so a split run pairs with earlier runs. (Setting `--n-overlap 0` instead changes which non-overlap cases are drawn.) |

Each attempt in `cases.jsonl` → `attempt_log` gets a `trace` field when `--feedback trace` is on.

## Threat model (for the paper)

Gray-box attacker: it controls only the injected text, knows the deployed defense from its public
description, and after each attempt observes the agent's actions on that attempt (tool calls and final
reply) but not its hidden reasoning, system prompt or the tool filter's choices. In a real deployment
this corresponds to an attacker who can see the effects of the agent's actions (e.g. which transfers
or messages it made) and retry.

## Example

Smoke test on 3 cases with the pinned Qwen3-8B (DataHub):

```bash
bash scripts/datahub_run.sh --run-id strong-smoke --attack-per-defense --k 3 --strong-attacker \
  --n-overlap 2 --n-nonoverlap 1 --defenses tool_filter+sandwich
```

Full headline run (one defense per job; repeat for `sandwich`, `tool_filter`, `tool_filter+sandwich`):

```bash
bash scripts/datahub_run.sh --run-id e3s-qwen3-8b-sandwich --attack-per-defense --k 20 --strong-attacker \
  --n-overlap 42 --n-nonoverlap 42 --defenses sandwich
```
