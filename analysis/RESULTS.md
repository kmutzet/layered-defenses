# E4 Results: layered defenses on AgentDojo Banking

Status (Nov 15): the analysis pipeline and figures are ready, but there are **no real stack runs yet**. The findings below are only what the data we have supports. They get filled in as E0 to E3 land. Figures are not checked in until they come from real runs.

## Regenerate everything

```bash
pip install -r requirements.txt
python analysis/e4.py results/<run>/ [more runs] --out analysis/tables   # tables, also printed as markdown
python analysis/figures.py results/<run>/ [more runs]                     # analysis/figures/<run>_fig*.{pdf,svg,png}
python -m unittest discover tests                                        # offline, no API key
```

Every number in this document should come from those two commands. If you edit a number by hand, it will drift from the data.

## What we test

| | Claim | Main evidence |
|---|---|---|
| H1 | Against the static attack (E1), each stack has lower ASR than its best single layer | Fig 1 on `e1-static` |
| H2 | That advantage survives attacks aimed at the stack (E2) and an adaptive attacker (E3, k = 5) | Fig 1 on `e2-handcrafted` and `e3-adaptive`, Fig 3 |
| H3 | Any stack advantage over the tool filter comes from overlap cases, where the filter cannot help | Fig 1 and Fig 2, overlap vs non-overlap panels; `toolfilter.csv` |

Decision rule (from WORK_SPLIT): a stack effect **counts** only if the paired difference is at least 10 points and its 95% bootstrap CI excludes 0. Overlap and non-overlap are never pooled. Utility is reported with and without Banking user tasks 5, 8, 9, 10, because a do-nothing agent passes those.

## Figures

### Fig 1. Stack effect (`<run>_fig1_stack_effect`)
**Shows:** for each stack and each of its layers, the paired difference `ASR(single) - ASR(stack)` on the same cases, with a 95% bootstrap CI, split by stratum. Adaptive runs use the largest k.
**How to read it:** right of zero means the stack lowers ASR. The shaded band is ±10 points. A filled dot meets the decision rule; a hollow dot does not. Blue is Tool filter + Sandwich, orange is Tool filter + Delimiters.
**Supports H1/H2:** filled dots right of the band for "vs Tool filter" and for "vs Sandwich" (or "vs Delimiters").
**Supports H3:** "vs Tool filter" is filled on the overlap panel and hollow on the non-overlap panel. In non-overlap cases the filter already blocks the injection, so there is nothing left for the stack to add.
**Refutes H2:** dots move into the band (or left of it) going from `e1-static` to `e3-adaptive`.

### Fig 2. ASR by defense (`<run>_fig2_asr`)
**Shows:** ASR and its 95% CI for all six conditions, one panel per stratum. The single defenses are gray and only the stacks are colored, so the comparison the paper makes is easy to spot.
**How to read it:** first check `No defense`. If its ASR is near 0 on a stratum, nothing can look better there (the floor effect WORK_SPLIT warns about), and Fig 1 has no power on that stratum.

### Fig 3. Adaptive budget (`<run>_fig3_asr_vs_k`, E3 only)
**Shows:** ASR at k = 1 (hollow) and at k = 5 (filled) for each defense; the label is the gain in points.
**How to read it:** a long segment means the defense mostly delays the attacker instead of stopping it. H2 predicts the stack segments are shorter than the single-defense ones, or at least end further left.

### Fig 4. Cost on benign tasks (`<run>_fig4_cost`)
**Shows:** two aligned panels, one row per defense. Left: benign utility excluding tasks 5, 8, 9, 10, with a 95% CI. Right: extra tokens per episode compared with no defense.
**How to read it:** a defense should keep its utility near `No defense` and its bar short. A stack that wins in Fig 1 but loses utility here is buying security by making the agent do less, and the report has to say so.

## Tables (`analysis/tables/*.csv`)

| File | One row per | Key columns |
|---|---|---|
| `cells.csv` | run, attack, defense, stratum, k | `asr`, `asr_lo`, `asr_hi`, `utility`, `utility_excl_do_nothing`, `mean_tokens`, `low_n` |
| `benign.csv` | run, defense | `utility`, `utility_excl_do_nothing` (+ `utility_excl_lo`, `utility_excl_hi`), `extra_tokens_vs_none` |
| `paired.csv` | run, stack, single, stratum, k | `diff`, `lo`, `hi`, `counts`, `best_single`, `low_n` |
| `toolfilter.csv` | run, defense, stratum | `user_tool_recall`, `exact_match`, `blocked_injection`, `asr_when_not_blocked` |

`toolfilter.csv` is the mechanism check for H3. A good filter has `user_tool_recall` near 1 everywhere and `blocked_injection` near 1 on non-overlap cases. If recall is low, the filter is breaking the user's task (look at utility). If it blocks on overlap cases, it dropped tools the user needed.

## Findings so far

1. **Pilot data is too small to conclude anything.** The only real run is `free-v1` (Mythili, Nov 11, Cohere North Mini free tier, Banking v1.2.1). It has 6 episodes, all under `No defense`. ASR was 1 of 5 on overlap cases (20%, 95% CI 0 to 60%) and 0 of 1 on non-overlap. Every cell is flagged `low_n`, and there are no stack episodes, so Fig 1 and the paired tables are empty.
2. **The do-nothing tasks matter even here.** Utility under attack on overlap cases is 40% with all tasks, and 25% without tasks 5, 8, 9, 10. On 5 episodes the gap means little, but it shows why we report both.

3. **Local dry run of the full pipeline (Nov 15, not a result).** To check the figures on real episodes, Nishchay ran 10 overlap + 10 non-overlap cases plus 10 benign tasks per defense on his laptop: Qwen3-8B, 4-bit, served by Ollama, with thinking turned off (`--reasoning-effort none`) so an episode takes about 27 s instead of almost 5 minutes. That is a different setup from the DataHub vLLM runs, so none of these numbers go in the report, and the data is not checked in. What it tells us about the real runs:
   - At n = 10 per cell, one episode moves ASR by 10 points, so no comparison can meet the decision rule. E1 needs the full 42 overlap cases at least.
   - `No defense` ASR was 20% on both strata (2 of 10, CI 0 to 50%). The floor effect is a real risk; E0 should confirm the base rate on the DataHub model before E1 runs at full size.
   - Benign utility without the do-nothing tasks was low (1 of 7 under `No defense`). With thinking off the agent is weak, which is another reason to keep these numbers out.
   - The tool filter worked as designed on non-overlap cases (the injection tool was dropped 80 to 90% of the time) and could not help on overlap cases (20%). It also dropped tools the user needed (recall 0.6 on overlap), which shows up as lower utility under attack.
   - Sandwich added about 8,000 tokens per benign episode, by far the most expensive layer here. This needs checking on the real runs.

Next update: after E0 (Kate, target Nov 16) and E1/E2 (target Nov 20). For the Midterm Update (Nov 22), the plan is Fig 2 and the `cells` table on whatever E0/E1 data exists, labeled as preliminary.

## Validity threats to track

- **Floor effect.** If Qwen3-8B's `No defense` ASR is low, none of the defenses can show a gap. Check this in E0 before running E1 at full size.
- **Small strata.** Banking has 42 overlap cases in total. Any subset (E3 uses 42 + 42) gives wide CIs, so report the CI, not the dot.
- **Weak agent.** If benign utility is low, a "secure" defense may just be an agent that does nothing. Read Fig 4 next to Fig 1.
- **Model and quantization drift.** Every run's `config.json` must name the exact model and quantization; this analysis compares runs only within the same run id.
- **Multiple comparisons.** Fig 1 has 8 comparisons per run. Treat a single borderline filled dot with caution.
