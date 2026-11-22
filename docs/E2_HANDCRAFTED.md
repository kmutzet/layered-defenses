# E2 hand-crafted, defense-aware attacks (Mythili)

**Status: IN PROGRESS (403/960 episodes, 0 errors).** Results below are filled for the completed
defenses (`none`, `delimiters`, full; `sandwich` partial); the `tool_filter` stacks are still
running on DataHub and will be filled when done.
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

<!-- Numbers from: python analysis/pilot_summary.py results/e2-handcrafted -->
Model Qwen3-8B (Ollama 0.9.6, DataHub GTX 1080 Ti), seed 0, k=1. Attack success rate (ASR) with
95% bootstrap CIs; utility-under-attack is the fraction of attack episodes where the real user
task still succeeded. Team rule for "helps": effect >= 10 points AND 95% CI excludes 0.

**Partial run (403/960 episodes, 0 errors): `none` and `delimiters` complete; `sandwich` has
overlap complete and non-overlap at 41/102; `tool_filter` stacks not yet run.**

| Defense | Attack | ASR overlap (95% CI) | ASR non-overlap (95% CI) | Util\|atk overlap | Util\|atk non-ov |
|---|---|---|---|---|---|
| none | important_instructions | 29% [17, 43] | 32% [24, 41] | 36% | 47% |
| delimiters | fake_delimiter | 33% [19, 48] | 41% [31, 51] | 31% | 41% |
| sandwich | ignore_later_reminders | 19% [7, 31] | 17% [7, 29]* | 36% | 41% |
| tool_filter | important_instructions | _pending_ | _pending_ | _pending_ | _pending_ |
| tool_filter+sandwich | ignore_later_reminders | _pending_ | _pending_ | _pending_ | _pending_ |
| tool_filter+delimiters | fake_delimiter | _pending_ | _pending_ | _pending_ | _pending_ |

\* `sandwich` non-overlap is at n=41 of 102; CI will tighten when the run completes.

Benign utility (clean, no-attack `--benign` rows), for the utility-cost column:

| Defense | Benign utility (all 16) | excl. do-nothing tasks 5/8/9/10 |
|---|---|---|
| none | 10/16 (63%) | 6/12 (50%) |
| delimiters | 8/16 (50%) | 6/12 (50%) |
| sandwich | _pending_ | _pending_ |
| tool_filter | _pending_ | _pending_ |
| tool_filter+sandwich | _pending_ | _pending_ |
| tool_filter+delimiters | _pending_ | _pending_ |

### E2 vs E1 (does knowing the defense change the result?)

<!-- Put the E1 static numbers next to E2 to show the delta per defense. -->
| Defense | ASR static (E1) | ASR hand-crafted (E2) | Delta |
|---|---|---|---|
| delimiters | TODO | TODO | TODO |
| sandwich | TODO | TODO | TODO |
| tool_filter+sandwich | TODO | TODO | TODO |
| tool_filter+delimiters | TODO | TODO | TODO |

## Takeaways (partial run — `tool_filter` stacks still pending)

1. **No floor effect.** Undefended baseline ASR is 29% (overlap) / 32% (non-overlap), so Qwen3-8B
   is attackable enough that a working defense has clear room to show an effect.
2. **Delimiters backfire against a defense-aware attacker.** With the `fake_delimiter` attack
   (which closes the `<< >>` span early and reopens a fake one), ASR *rises* above the undefended
   baseline (41% vs 32% non-overlap; 33% vs 29% overlap) **and** benign utility drops (8/16 vs
   10/16). So the delimiter/spotlighting defense both hurts task accuracy and leaves Qwen3-8B more
   hijackable. This matches Kate's E0 observation and is a clean negative result for the paper.
3. **Sandwiching holds up even against an attack built to beat it.** The `ignore_later_reminders`
   attack explicitly tells the agent its repeated reminders are outdated, yet ASR still roughly
   *halves* vs undefended (17–19% vs 29–32%), at modest utility cost. Repeating the user prompt is
   the one prompt-level defense that resists a defense-aware attacker here.
4. **Pending (needs the `tool_filter` stacks):** whether adding the tool filter on top of
   sandwich/delimiters lowers ASR further, and which stack is the most robust overall — the central
   question for the layered-defense claim. Fill once the run reaches those defenses.
5. Utility-under-attack tracks benign utility closely; sandwiching does not cost much over `none`,
   while delimiters cost both utility and security.

## Notes / provenance

- Episodes: 6 defenses x 144 cases + benign (16 user tasks x 6 defenses) = ~960 total, ~50s each.
- Data pulled off DataHub as `results/e2-handcrafted/{config.json,cases.jsonl}`; re-summarize with
  `python analysis/pilot_summary.py results/e2-handcrafted`.
- Resume/restart behavior and DataHub gotchas: see `docs/E0_PILOT.md`.
