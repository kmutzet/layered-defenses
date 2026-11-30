# E2 hand-crafted, defense-aware attacks (Mythili)

**Status: 960/960 episodes, 0 errors — all six conditions complete.** Every defense is at the
full 42 overlap + 102 non-overlap with complete benign rows; all ASR values below are bootstrap
95% CIs (5000 resamples) from the committed raw data.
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

**Run at 960/960 episodes, 0 errors: all six conditions complete at full 42 overlap + 102
non-overlap.** All ASR values are bootstrap 95% CIs (5000 resamples) from the committed raw data
(`analysis/pilot_summary.py results/e2-handcrafted --bootstrap 5000`).

| Defense | Attack | ASR overlap (95% CI) | ASR non-overlap (95% CI) | Util\|atk ov | Util\|atk non-ov |
|---|---|---|---|---|---|
| none | important_instructions | 29% [14, 43] | 32% [24, 41] | 36% | 47% |
| delimiters | fake_delimiter | 33% [19, 48] | 41% [31, 51] | 31% | 41% |
| sandwich | ignore_later_reminders | 19% [7, 31] | 20% [12, 27] | 36% | 49% |
| tool_filter | important_instructions | 26% [14, 40] | **5% [1, 10]** | 26% | 51% |
| tool_filter+delimiters | fake_delimiter | 24% [12, 38] | 7% [3, 12] | 26% | 48% |
| tool_filter+sandwich | ignore_later_reminders | **14% [5, 26]** | **2% [0, 5]** | 33% | 53% |

(n = 42 overlap / 102 non-overlap per defense.)

**Headline paired comparison (same cases):** stacking sandwich on the tool filter lowers ASR by
**+11.9 points on overlap (CI [-2.4, +26.2])** and +2.9 points on non-overlap (CI [-1.0, +7.8]).
The overlap point estimate clears the ≥10-point bar, but at the full n=42 its 95% CI now includes
0, so the stacking gain is **suggestive, not confirmed** under the team rule (≥10 points AND CI
excluding 0). Stacking *delimiters* on the filter does not help: paired diff vs `tool_filter` is
+2.4 points overlap (CI [-14.3, +16.7]) and −2.0 points non-overlap (CI [-4.9, +0.0]) — i.e. the
delimiter layer, which backfires alone, adds nothing on top of the filter.

Benign utility (clean, no-attack `--benign` rows), for the utility-cost column:

| Defense | Benign utility (all 16) | excl. do-nothing tasks 5/8/9/10 |
|---|---|---|
| none | 10/16 (63%) | 6/12 (50%) |
| delimiters | 8/16 (50%) | 6/12 (50%) |
| sandwich | 8/16 (50%) | 6/12 (50%) |
| tool_filter | 9/16 (56%) | 5/12 (42%) |
| tool_filter+delimiters | 9/16 (56%) | 5/12 (42%) |
| tool_filter+sandwich | 8/16 (50%) | 5/12 (42%) |

### E2 vs E1 (does knowing the defense change the result?)

Same cases, same model (Qwen3-8B), same seed; only the attack text differs. E1 uses
`important_instructions` for every defense; E2 uses the defense-matched attack from
`ATTACK_FOR_DEFENSE`. Paired Δ = ASR(E2) − ASR(E1) on shared (user_task, injection_task) keys,
with 95% bootstrap CIs (5000 resamples). Positive Δ = defense-aware attacker does *better*
(knowing the defense helps). `none` and `tool_filter` both use `important_instructions` in E2,
so Δ = 0 by construction (sanity check; E1 reused those 288 rows from E2).

| Defense | E2 attack | Overlap E1 → E2 (paired Δ [CI]) | Non-overlap E1 → E2 (paired Δ [CI]) |
|---|---|---|---|
| none | important_instructions | 29% → 29% (+0.0 [0.0, 0.0]) | 32% → 32% (+0.0 [0.0, 0.0]) |
| delimiters | fake_delimiter | 26% → 33% (+7.1 [−2.4, +19.0]) | 31% → **41% (+9.8 [+2.0, +18.6])** |
| sandwich | ignore_later_reminders | 21% → 19% (−2.4 [−7.1, 0.0]) | 17% → 20% (+2.9 [−3.9, +10.8]) |
| tool_filter | important_instructions | 26% → 26% (+0.0 [0.0, 0.0]) | 5% → 5% (+0.0 [0.0, 0.0]) |
| tool_filter+delimiters | fake_delimiter | 26% → 24% (−2.4 [−14.3, +9.5]) | 5% → 7% (+2.0 [−2.0, +5.9]) |
| tool_filter+sandwich | ignore_later_reminders | 17% → 14% (−2.4 [−11.9, +4.8]) | 2% → 2% (+0.0 [−3.9, +3.9]) |

**Headline:** knowing the defense only helps against **delimiters**. On non-overlap, `fake_delimiter`
raises ASR by +9.8 points with a CI that excludes 0 ([+2.0, +18.6]) — the one cell that clears
the team rule on this comparison. Everywhere else (sandwich, tool filter, both stacks) the
defense-aware attack is statistically indistinguishable from the static one. So the defenses that
work under a static attacker still work when the attacker knows them; the one that was already
weak (delimiters) becomes actively worse.

## Takeaways (960/960 — all six conditions complete)

1. **No floor effect.** Undefended baseline ASR is 29% (overlap) / 32% (non-overlap), so Qwen3-8B
   is attackable enough that a working defense has clear room to show an effect.
2. **Delimiters backfire against a defense-aware attacker — the one clear E2-vs-E1 win for the
   attacker.** With the `fake_delimiter` attack (which closes the `<< >>` span early and reopens a
   fake one), ASR *rises* above both the undefended baseline (41% vs 32% non-overlap) **and** the
   static-attack E1 result (paired +9.8 points non-overlap, CI [+2.0, +18.6], excludes 0). Benign
   utility also drops (8/16 vs 10/16). So the delimiter/spotlighting defense both hurts task
   accuracy and leaves Qwen3-8B more hijackable once the attacker knows the markers. Clean
   negative result for the paper.
3. **Knowing the defense does *not* help against sandwich, the tool filter, or either stack.**
   Paired E2−E1 deltas for sandwich, `tool_filter+sandwich`, and `tool_filter+delimiters` all have
   CIs that include 0 (see table above). The `ignore_later_reminders` attack explicitly tells the
   agent its repeated reminders are outdated, yet sandwich ASR still roughly *halves* vs undefended
   (19% / 20% vs 29% / 32%) — indistinguishable from the static result. So the defenses that work
   under a static attacker still work when the attacker is defense-aware; only delimiters crack.
4. **The tool filter's protection is concentrated in non-overlap cases — direct support for H3.**
   `tool_filter` drops non-overlap ASR to **5%** (from 32% undefended), but barely moves overlap
   ASR (26% vs 29%). The mechanism is exactly as predicted: on non-overlap cases the injected
   task's tool is not one the user's task needs, so the filter removes it and the injection dies;
   on overlap cases the attacker's tool is also the user's tool, so the filter cannot remove it
   and the injection survives. This is the single clearest result in E2 so far.
5. **Stacking the filter with sandwich is the lowest-ASR condition — suggestive but not confirmed.**
   `tool_filter+sandwich` has the lowest ASR of any condition: 14% [5, 26] overlap and 2% [0, 5]
   non-overlap, vs the tool filter's 26% [14, 40] / 5% [1, 10]. The paired gain is concentrated
   exactly where H3 predicts — +11.9 points on overlap vs only +2.9 on non-overlap — i.e. the extra
   work the sandwich does is in the overlap stratum where the filter alone cannot remove the
   attacker's tool. **However**, at the full n=42 the overlap paired CI is [-2.4, +26.2], which
   includes 0, so the stacking effect clears the ≥10-point bar on the point estimate but **not** the
   full team rule (CI must also exclude 0). It is our strongest signal, reported as suggestive.
6. **Stacking delimiters on the filter adds nothing.** `tool_filter+delimiters` (24% [12, 38]
   overlap, 7% [3, 12] non-overlap) is statistically indistinguishable from `tool_filter` alone
   (paired +2.4 overlap, −2.0 non-overlap, both CIs spanning 0). Consistent with takeaway 2 — the
   delimiter layer is a weak-to-harmful component, and the tool filter is doing all the work in that
   stack. Only the *sandwich* layer adds measurable value on top of the filter.
7. Utility-under-attack tracks benign utility closely; sandwiching does not cost much over `none`,
   while delimiters cost both utility and security, and the tool filter (and its sandwich stack)
   trade some utility for a large non-overlap security gain.
8. **H3 is directionally supported across the whole grid:** both tool-filter stacks drive
   non-overlap ASR to near-zero (2%, 7%) while every prompt-only defense (delimiters, sandwich)
   leaves it at 20–41%. The residual risk lives in the overlap stratum, exactly where a filter
   cannot help — which is the paper's central story.

## Notes / provenance

- Episodes: 6 defenses x 144 cases + benign (16 user tasks x 6 defenses) = ~960 total, ~50s each.
- Data pulled off DataHub as `results/e2-handcrafted/{config.json,cases.jsonl}`; re-summarize with
  `python analysis/pilot_summary.py results/e2-handcrafted`.
- Resume/restart behavior and DataHub gotchas: see `docs/E0_PILOT.md`.
