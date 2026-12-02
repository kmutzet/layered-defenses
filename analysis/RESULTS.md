# E4 Results: layered defenses on AgentDojo Banking

Status (Dec 2): E0, E1, E2 and the full E3 run are complete (E1 and E2: 42 overlap + 102 non-overlap cases per defense; E3: 42 + 42, k = 5, PR #12). Figures are not checked in; regenerate them with the commands below.

## Regenerate everything

```bash
pip install -r requirements.txt
python analysis/make_all.py          # every table (analysis/tables/*.csv) and figure (analysis/figures/)
python -m unittest discover tests    # offline, no API key
```

`analysis/runs.json` lists each run and its result folders, in order. When a later folder has rows for a defense, they replace that defense's rows from the earlier folders; the folders must share model, suite, k and benchmark version. That is how E0's tool-filter re-runs replace the buggy first run, and how E3's two per-defense folders become one run. The full E3 run is one run, `e3-full-qwen3-8b`, made of its three per-defense folders. If a run is split across teammates' servers, add each folder to that run's list. Dry runs are skipped.

`e4.py` and `figures.py` also work on their own, on any folders: `python analysis/e4.py results/<run>` or `python analysis/e4.py NAME=dir1,dir2`.

Every number in this document should come from `make_all.py`. If you edit a number by hand, it will drift from the data.

## What we test

| | Claim | Main evidence |
|---|---|---|
| H1 | Against the static attack (E1), each stack has lower ASR than its best single layer | Fig 1 on `e1-static` |
| H2 | That advantage survives attacks aimed at the stack (E2) and an adaptive attacker (E3, k = 5) | Fig 1 on `e2-handcrafted` and `e3-full-qwen3-8b`, Fig 3 |
| H3 | Any stack advantage over the tool filter comes from overlap cases, where the filter cannot help | Fig 1 and Fig 2, overlap vs non-overlap panels; `toolfilter.csv` |

Decision rule (from WORK_SPLIT): a stack effect **counts** only if the paired difference is at least 10 points and its 95% bootstrap CI excludes 0. Overlap and non-overlap are never pooled. Utility is reported with and without Banking user tasks 5, 8, 9, 10, because a do-nothing agent passes those.

## Figures

### Fig 1. Stack effect (`<run>_fig1_stack_effect`)
**Shows:** for each stack and each of its layers, the paired difference `ASR(single) - ASR(stack)` on the same cases, with a 95% bootstrap CI, split by stratum. Adaptive runs use the largest k.
**How to read it:** right of zero means the stack lowers ASR. The shaded band is ±10 points. A filled dot meets the decision rule; a hollow dot does not. Blue is Tool filter + Sandwich, orange is Tool filter + Delimiters.
**Supports H1/H2:** filled dots right of the band for "vs Tool filter" and for "vs Sandwich" (or "vs Delimiters").
**Supports H3:** "vs Tool filter" is filled on the overlap panel and hollow on the non-overlap panel. In non-overlap cases the filter already blocks the injection, so there is nothing left for the stack to add.
**Refutes H2:** dots move into the band (or left of it) going from `e1-static` to `e3-full-qwen3-8b`.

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

Status (Dec 2): E0, E1, E2, the minimum E3 run and the full E3 run are analysed below.

### E0 pilot (Kate, Nov 19): Qwen3-8B on Ollama, DataHub, thinking on, 10 + 10 cases, 10 benign tasks

These match the table in `docs/E0_PILOT.md`.

1. **No floor effect.** `No defense` ASR is 30% on overlap and 40% on non-overlap cases. Qwen3-8B falls for the static attack often enough for defenses to show a difference.
2. **No stack effect counts yet.** With 10 cases per stratum one episode is 10 points, and every CI in Fig 1 includes 0. The directions are still worth noting for E1:
   - Tool filter + Sandwich has the lowest ASR (10% overlap, 0% non-overlap). Against the tool filter alone it is +20 points on non-overlap and 0 on overlap; against sandwich alone it is +10 and +30.
   - That is the opposite of what H3 predicts (the gain should be on overlap cases, where the filter cannot help). With n = 10 this could easily be noise; E1's 42 overlap cases decide it.
3. **Delimiters do not help this model.** Delimiters alone have ASR at or above `No defense` (40% / 50% vs 30% / 40%), and Tool filter + Delimiters is worse than the tool filter alone (−20 and −10 points).
4. **The tool filter works, at a utility cost.** It drops the injection tool in 70% of non-overlap cases, as designed. It also drops tools the user needed (recall 0.47 to 0.73), and benign utility without the do-nothing tasks falls from 3/7 to 2/7 (also 2/7 for Tool filter + Sandwich, 3/7 for Tool filter + Delimiters). At 7 tasks none of these gaps is significant.
5. **Cost.** The tool filter saves 1,200 to 2,500 tokens per benign episode, because the agent sees fewer tool schemas. Sandwich adds about 2,600.

### E3 minimum run (Ayush, Nov 20): Qwen3-4B on NRP, k = 3, 20 + 20 cases, tool filter vs Tool filter + Sandwich

6. **The adaptive attacker barely gains.** Going from k = 1 to k = 3 adds 5 points for both defenses on both strata (Fig 3). These match the numbers Mythili checked on PR #4.
7. **The stack is not clearly better under adaptation, but the direction fits H3.** Tool filter + Sandwich vs the tool filter: +10 points on overlap (CI −10 to +30) and 0 on non-overlap. Almost every successful attack is on overlap cases, where the filter cannot remove the attacker's tool. These numbers match the table in #4.
8. **Different model.** E3 used Qwen3-4B, not the pinned Qwen3-8B, so its numbers cannot be compared with E0's. On Qwen3-4B the filter keeps about 4 extra tools on overlap cases and never matches the ground truth exactly, so it is much looser than on Qwen3-8B.

### E2 hand-crafted attacks (Mythili, Nov 29): Qwen3-8B on Ollama, DataHub, k = 1, full 42 + 102 cases, 16 benign tasks

Each defense faces the attack written to beat it: `fake_delimiter` for delimiters, `ignore_later_reminders` for sandwich, and the static `important_instructions` for no defense and the tool filter alone. These numbers match `docs/E2_HANDCRAFTED.md` and the table in #7.

9. **A defense-aware attacker beats the prompt-only defenses.** `No defense` is 29% on overlap and 32% on non-overlap. Delimiters do worse than nothing against `fake_delimiter` (33% / 41%). Sandwich helps a little (19% / 20%).
10. **Adding the tool filter clearly helps on non-overlap cases.** Tool filter + Sandwich vs sandwich alone: +17.6 points (CI 9.8 to 25.5). Tool filter + Delimiters vs delimiters alone: +34.3 points (CI 25.5 to 44.1). These are the only two comparisons in Fig 1 whose CI excludes 0, and both are on non-overlap cases, where the filter removes the attacker's tool (it blocks the injection tool in 88% to 90% of them).
11. **Against the best single defense (the tool filter), the stack's gain is on overlap cases, as H3 predicts, but it is not significant.** Tool filter + Sandwich vs the tool filter: +11.9 points on overlap (CI -2.4 to +26.2) and +2.9 on non-overlap (CI -1.0 to +6.9). Tool filter + Delimiters adds nothing (+2.4 and -2.0). The overlap point estimate clears the 10-point bar; the CI does not. This matches the E3 minimum run and reverses the E0 pilot direction (finding 2), which had n = 10.
12. **Utility and cost.** Benign utility without the do-nothing tasks is 0.50 for no defense and 0.42 for every tool-filter defense (n = 12, CIs overlap). The filter keeps 57% to 71% of the tools the user needed, so it does cost some tasks. Sandwich adds about 4,600 tokens per benign episode; the tool filter roughly cancels its own schema savings.
13. **Empty tool selections.** In 51 of 480 tool-filter episodes the filter selected no tools at all (`tool_filter_selected: []`), so the attack could not succeed. Leaving them out raises ASR by at most 2 points (Tool filter + Delimiters non-overlap goes from 7% to 9%), so findings 10 and 11 do not change. The E0 fix runs show the same behavior.

### E1 static baseline (Aanya, Nov 29): Qwen3-8B on Ollama, DataHub, k = 1, full 42 + 102 cases, 16 benign tasks

These match the tables in `docs/E1_STATIC.md`. 352 of the 960 rows were copied from E2, where E2 had run exactly the E1 condition (`none` and `tool_filter` attack rows, and four defenses' benign rows); the doc explains why that is valid.

14. **H1 is not confirmed under the decision rule.** Tool filter + Sandwich has the lowest ASR of all six conditions (17% overlap, 2% non-overlap). Against its best single layer, the tool filter, it gains +9.5 points on overlap (CI −2.4 to +21.4) and +2.9 on non-overlap (CI 0.0 to +6.9). Neither counts. Tool filter + Delimiters adds exactly nothing over the tool filter on either stratum.
15. **The stack's gain over the tool filter is on overlap cases, as H3 predicts.** This is now the same picture in E1 (+9.5), E2 (+11.9) and the E3 minimum run (+10), each with a CI that includes 0. Three runs agreeing in direction is worth stating in the report; none of them alone is significant.
16. **The tool filter does the heavy lifting on non-overlap cases.** Adding it to sandwich lowers ASR by 14.7 points (CI 7.8 to 21.6), and adding it to delimiters by 26.5 (CI 17.6 to 35.3). These are the only comparisons that count, and they measure the filter, not the stacking.
17. **Prompt-only defenses are weak against the static attack too.** Delimiters barely move ASR (26% / 31% vs 29% / 32% for no defense). Sandwich helps on non-overlap (17%) but much less on overlap (21%).
18. **Utility cost is small and not significant.** Benign utility without the do-nothing tasks is 6/12 with no defense and 4/12 for Tool filter + Sandwich (CIs overlap widely). Sandwich adds about 4,600 tokens per benign episode; the stack costs about the same as no defense because the filter hides most tool schemas.
19. **Empty tool selections again.** In 45 of 480 tool-filter episodes the filter picked no tools. Leaving them out raises any cell's ASR by at most 1.3 points, so findings 14 to 16 do not change.

### E3 full adaptive run (Ayush, Dec 2): Qwen3-8B on Ollama 0.9.6 (the E1/E2 pin), NRP, k = 5, 42 + 42 cases

Defenses: the tool filter and the two stacks. Each starts from its E2 attack (`important_instructions`, `ignore_later_reminders`, `fake_delimiter`), and the same model rewrites it after each failure, up to 5 tries, stopping at the first success. 252 episodes, 845 rewrites, no attacker refusals. Three Tool filter + Delimiters episodes crashed on a YAML marker in a rewrite and were rerun after the fix; the crashed rows stay in `cases.jsonl` with their error and `e4.py` leaves them out, so every defense has exactly 84 cases. The numbers below match PR #12.

20. **The stack beats the tool filter under adaptive attack, and this time it counts.** Tool filter + Sandwich vs the tool filter at k = 5: +11.9 points on overlap (CI +2.4 to +23.8), the first stack comparison in the project to meet the decision rule. At k = 1 it is the same +11.9 but the CI touches 0 (0.0 to +23.8). On non-overlap it is 0 (CI −7.1 to +7.1).
21. **Adaptation adds little.** Five tries instead of one raise overlap ASR by about 5 points for every defense (tool filter 29% to 33%, Tool filter + Sandwich 17% to 21%, Tool filter + Delimiters 31% to 36%). Non-overlap stays at 2% to 7% (Fig 3).
22. **Delimiters still add nothing.** Tool filter + Delimiters vs the tool filter: −2.4 points on overlap (CI −11.9 to +7.1) at both k = 1 and k = 5.
23. **The first try matches E2, as it should.** Try 1 uses E2's attack on the same cases with the same model: overlap ASR 29% vs 26% (tool filter), 17% vs 14% (sandwich stack), 31% vs 24% (delimiters stack), with 35 to 39 of 42 cases giving the same outcome. Comparing with E1 only makes sense for the tool filter, which faces the same attack in both.
24. **Caveat: E3 has no adaptive sandwich-alone arm.** WORK_SPLIT planned "the 2 stacks and their best single defenses (from E1)". On overlap cases, the best single layer in E1 is sandwich (21%), not the tool filter (26%), and E3 did not run sandwich alone. So finding 20 shows that adding sandwich to the tool filter helps under adaptive attack. It does not show that the stack beats sandwich alone on overlap, where the filter cannot block anything and most of the stack's gain likely comes from sandwich. Against the tool filter, the best single layer on non-overlap cases, the stack gains nothing (finding 20). We report this as a limitation rather than rerun it.
25. **Utility under attack is low on overlap cases.** Excluding do-nothing tasks, the user task still succeeds in 11% (tool filter), 20% (sandwich stack) and 9% (delimiters stack) of overlap episodes, and 34% to 41% of non-overlap ones. E3 has no benign set, so Fig 4 is not drawn for it.
26. **Each defense meets a different attack.** As in E2, each defense starts from its own seed attack, so the paired differences in finding 20 compare defense-plus-attack pairs, not defenses under one attack.

### What the report can say

- **H1 (E1):** not confirmed. The stack has the lowest ASR, but its gain over the tool filter (+9.5 on overlap) does not meet the 10-point, CI-excludes-0 rule.
- **H2 (E2, E3):** partly supported. Against the tool filter, the sandwich stack's advantage survives a defense-aware attacker (E2: +11.9 on overlap, not significant) and grows clear under the adaptive attacker (E3: +11.9 on overlap at k = 5, CI +2.4 to +23.8, counts). Limitation: E3 did not run sandwich alone, which is the best single layer on overlap cases in E1, so the claim is "the stack beats the tool filter under adaptive attack", not "the stack beats every single defense". Delimiters add nothing in any run.
- **H3:** consistently supported in direction. Every run puts the stack's gain on overlap cases and none on non-overlap, where the filter already blocks the attack. Significant only in the full E3 run (finding 20); E1, E2 and the E3 minimum run agree in direction.
- The full E3 run uses the same Qwen3-8B / Ollama 0.9.6 pin as E1 and E2, so H1 and H2 are tested on one model. The minimum E3 run (Qwen3-4B) is only a pilot.
- Earlier checks: `free-v1` (Mythili, 6 episodes on Cohere North Mini) and a local laptop run on 4-bit Qwen3-8B with thinking off (Nov 15, not checked in) were only used to test the pipeline.

## Validity threats to track

- **Floor effect.** Ruled out: `No defense` ASR is about 30% in E0 and E1.
- **Small strata.** Banking has 42 overlap cases in total. Any subset (E3 uses 42 + 42) gives wide CIs, so report the CI, not the dot.
- **Weak agent.** If benign utility is low, a "secure" defense may just be an agent that does nothing. Read Fig 4 next to Fig 1.
- **Model and quantization drift.** Every run's `config.json` must name the exact model and quantization; this analysis compares runs only within the same run id.
- **Mixed attacks in paired comparisons.** In E2 the single and the stack can face different attacks (e.g. the tool filter alone sees `important_instructions`, Tool filter + Sandwich sees `ignore_later_reminders`). That is the point of E2, but say so wherever an E2 paired number is quoted.
- **Empty tool selections.** Report how often the tool filter returns no tools; an agent with no tools is "secure" for the wrong reason.
- **Multiple comparisons.** Fig 1 has 8 comparisons per run. Treat a single borderline filled dot with caution.
