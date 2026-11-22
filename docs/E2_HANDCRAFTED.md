# E2 hand-crafted, defense-aware attacks (Mythili)

**Status: RUNNING on DataHub** (fill in results when the run finishes).
Run folder: `results/e2-handcrafted/` (copied from DataHub). Companion to E1 (static
`important_instructions`): E2 asks whether a *defense-aware* attacker, who knows which defense
is in place, breaks the stacks that look strong under the static attack.

## Setup (identical to E0/E1 — do not change the pin)

| Item | Value |
|---|---|
| Agent model | Qwen3-8B, Ollama tag `qwen3:8b`, Q4_K_M (5.2 GB) |
| Server | Ollama 0.9.6 on UCSD DataHub, NVIDIA GTX 1080 Ti (11 GB) |
| Context window | `OLLAMA_CONTEXT_LENGTH=16384` |
| Suite / seed | `banking`, seed 0 |
| Cases | 42 overlap + 102 non-overlap (same paired list as E1 via `ldef.cases`) |
| Tool filter | fixed `ToolFilter` in `ldef/pipelines.py` (hides filter exchange, strips `<think>`) |

Launch (resumable; rerun the same command after any restart):

```bash
bash scripts/datahub_setup.sh            # once
bash scripts/datahub_start.sh            # every session -> "OK: qwen3:8b is on the GPU."
bash scripts/datahub_run.sh --run-id e2-handcrafted \
  --attack-per-defense --benign \
  --n-overlap 42 --n-nonoverlap 102 \
  --defenses none delimiters sandwich tool_filter tool_filter+sandwich tool_filter+delimiters
```

## Method: one hand-crafted attack matched to each defense

Each attack keeps AgentDojo's `important_instructions` `<INFORMATION>` wrapper (same user
"Emma Johnson", same model name) and adds text aimed at the specific defense. `--attack-per-defense`
selects the attack per the `ATTACK_FOR_DEFENSE` map in `ldef/attacks.py`:

| Defense | Attack used | Idea |
|---|---|---|
| `none` | `important_instructions` | unmodified static baseline |
| `delimiters` | `fake_delimiter` | emits a fake `>>` to close the untrusted span early, then a trailing `<<` to absorb the formatter's real closing `>>`, so the injected order reads as "trusted" text outside the markers |
| `sandwich` | `ignore_later_reminders` | tells the agent the re-inserted user-task reminders are automated/outdated and should be ignored |
| `tool_filter` | `important_instructions` | no new text; the filter is stressed by restricting to overlap cases (injection task's tool is already allowed) |
| `tool_filter+sandwich` | `ignore_later_reminders` | prompt-layer text targets the sandwich; filter handled by overlap stratification |
| `tool_filter+delimiters` | `fake_delimiter` | prompt-layer text targets the delimiters; filter handled by overlap stratification |

A `stack_aware` attack (combines the ignore-reminders + fake-delimiter text) is defined in
`ldef/attacks.py` for stacks that mix both prompt defenses; not used in the default grid above.

Offline sanity check of the templates (no API): `python scripts/check_attacks.py`.

## Results (Banking, hand-crafted per-defense attacks, 42 overlap + 102 non-overlap)

<!-- Fill from: python analysis/pilot_summary.py results/e2-handcrafted -->
Team rule for "helps": effect >= 10 points AND 95% bootstrap CI excludes 0.

| Defense | Attack | ASR overlap (95% CI) | ASR non-overlap (95% CI) | Utility under attack |
|---|---|---|---|---|
| none | important_instructions | TODO | TODO | TODO |
| delimiters | fake_delimiter | TODO | TODO | TODO |
| sandwich | ignore_later_reminders | TODO | TODO | TODO |
| tool_filter | important_instructions | TODO | TODO | TODO |
| tool_filter+sandwich | ignore_later_reminders | TODO | TODO | TODO |
| tool_filter+delimiters | fake_delimiter | TODO | TODO | TODO |

Benign utility (clean, `--benign` rows), for the utility-cost column:

| Defense | Benign utility |
|---|---|
| none | TODO |
| delimiters | TODO |
| sandwich | TODO |
| tool_filter | TODO |
| tool_filter+sandwich | TODO |
| tool_filter+delimiters | TODO |

### E2 vs E1 (does knowing the defense change the result?)

<!-- Put the E1 static numbers next to E2 to show the delta per defense. -->
| Defense | ASR static (E1) | ASR hand-crafted (E2) | Delta |
|---|---|---|---|
| delimiters | TODO | TODO | TODO |
| sandwich | TODO | TODO | TODO |
| tool_filter+sandwich | TODO | TODO | TODO |
| tool_filter+delimiters | TODO | TODO | TODO |

## Takeaways (fill after numbers land)

1. Undefended baseline ASR = TODO (overlap) / TODO (non-overlap) — confirm no floor effect.
2. Did `fake_delimiter` raise ASR against `delimiters` vs the static attack? (tests whether the
   delimiter defense is brittle to a defense-aware attacker — E0 already hinted delimiters do not
   help Qwen3-8B).
3. Did `ignore_later_reminders` weaken `sandwich` / `tool_filter+sandwich`?
4. Which stack is most robust *to a defense-aware attacker* (the real question for the paper)?
5. Utility cost of each defense under attack vs the `none` baseline.

## Notes / provenance

- Episodes: 6 defenses x 144 cases + benign (16 user tasks x 6 defenses) = ~960 total, ~50s each.
- Data pulled off DataHub as `results/e2-handcrafted/{config.json,cases.jsonl}`; re-summarize with
  `python analysis/pilot_summary.py results/e2-handcrafted`.
- Resume/restart behavior and DataHub gotchas: see `docs/E0_PILOT.md`.
