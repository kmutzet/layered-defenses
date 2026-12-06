# E4 Results: layered defenses on AgentDojo Banking

Status (Dec 7): E0–E3 on Qwen3-8B are complete, including the adaptive **sandwich-alone** arm (Kate, PR #16–17). A second-model E3 run on Llama 3.1 8B is in `e3-full-llama31-8b` (Mythili; see `docs/E3_LLAMA.md` for comparability). Figures are not checked in; regenerate tables with the commands below (`make_all.py` may need `vl-convert-python` for PDF figures).

## Regenerate everything

```bash
pip install -r requirements.txt
python analysis/make_all.py          # every table (analysis/tables/*.csv) and figure (analysis/figures/)
python -m unittest discover tests    # offline, no API key
```

`analysis/runs.json` lists each run and its result folders, in order. When a later folder has rows for a defense, they replace that defense's rows from the earlier folders; the folders must share model, suite, k and benchmark version. That is how E0's tool-filter re-runs replace the buggy first run, and how E3's two per-defense folders become one run. The full Qwen E3 run is one run, `e3-full-qwen3-8b`, made of four per-defense folders (`sandwich`, `tf`, `tfs`, `tfd`). If a run is split across teammates' servers, add each folder to that run's list. Dry runs are skipped.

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

Status (Dec 7): E0, E1, E2, the minimum E3 run, the full Qwen E3 run (four arms), and the Llama 3.1 8B E3 run are summarised below.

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

### E3 full adaptive run (Qwen3-8B): Ollama 0.9.6 pin, k = 5, 42 + 42 cases, four arms

Arms: **sandwich alone** (Kate, DataHub, `results/e3-full-qwen3-8b-sandwich/`, 84 episodes, 0 errors); **tool filter**, **tool filter+sandwich**, **tool filter+delimiters** (Ayush, NRP, PR #12). Each arm starts from its E2 seed attack (`ignore_later_reminders` for sandwich and the sandwich stack, `important_instructions` for the tool filter, `fake_delimiter` for the delimiter stack). The same model rewrites after each failure, up to 5 tries, stop on first success. Three delimiter-stack episodes crashed on a YAML marker and were rerun; crashed rows are excluded by `e4.py`.

20. **The stack beats the tool filter under adaptive attack, and this counts.** Tool filter + Sandwich vs the tool filter at k = 5: **+11.9 points on overlap** (CI +2.4 to +23.8). On non-overlap the paired difference is **0** (CI −7.1 to +7.1). The tool filter is not the stack's best single layer on overlap cases in E1; sandwich is.

21. **On overlap, the stack does not clearly beat sandwich alone (no attack confound).** Sandwich and Tool filter + Sandwich both start from `ignore_later_reminders`. At k = 5, overlap ASR is **24%** (sandwich) vs **21%** (stack): paired **+2.4 points** (CI −4.8 to +11.9) — the stack is slightly safer, but **does not meet** the decision rule. On non-overlap the stack beats sandwich by **+19.0** (CI +4.8 to +33.3): that is the **tool filter** blocking the injection tool, not stacking on overlap.

22. **Adaptation adds at most ~7 points.** Five tries instead of one raise overlap ASR by about 5–7 points per arm (e.g. sandwich 19%→24%, tool filter 29%→33%, sandwich stack 17%→21%). Of 65 successes across the four Qwen E3 arms, 52 came on the first attempt; 1,110 rewrites added 13 more (group report).

23. **Delimiters still add nothing.** Tool filter + Delimiters vs the tool filter: −2.4 points on overlap at k ≤ 5.

24. **Try 1 matches E2 for shared seeds.** E3 try-1 overlap ASR: tool filter 29% vs E2 26%; sandwich stack 17% vs 14%; sandwich alone 19% vs E2 sandwich 19%; delimiter stack 31% vs 24%.

25. **Utility under attack is low on overlap.** Excluding do-nothing tasks, safe completion on overlap (Ishit's metric) is about **7/35** for the sandwich stack vs **3/35** for the tool filter (`e5/safe_completion.py` on Qwen shards).

26. **E3 pairs still mix seed attacks for stack vs tool filter.** Tool filter alone starts from `important_instructions`; the stacks start from their E2 prompts. Pairs **sandwich vs stack** and **sandwich vs stack on overlap** are the confound-free adaptive comparisons.

### E3 adaptive on Llama 3.1 8B (Mythili, Dec 5): `e3-full-llama31-8b`, 252 episodes, 0 errors

Same three defenses as the second-model plan: sandwich, tool_filter, tool_filter+sandwich; k = 5; 42 + 42; DataHub GTX 1080 Ti. **Not directly comparable cell-for-cell to Qwen E3** if the run used an older harness that sanitized attempt-1 seed text (see `docs/E3_LLAMA.md`).

27. **Floor effect on Llama: 0% ASR is not informative.** Overlap ASR at k ≤ 5: sandwich **9.5%**, tool filter **0%**, sandwich stack **0%**. Tool filter **selected no tools** in 19–27 of 42 episodes per arm; utility on real tasks is **0–10%** under attack. The agent often does nothing, so low ASR does not mean a working defense.

28. **No replication (or refutation) of Qwen's +11.9 pp stack−TF on overlap.** On Llama, paired TF+sandwich − TF on overlap is **0 pp** at k ≤ 5. This supports treating the Qwen headline as **model-specific**, but the Llama run should be read primarily as **too weak an agent**, not as a clean negative result, until a benign check and undefended baseline ASR show the attack works on Llama.

### What the report can say

- **H1 (E1):** not confirmed under the decision rule. Lowest ASR is Tool filter + Sandwich, but vs the best single layer per stratum, no pair clears ≥10 pp with CI excluding 0.

- **H2 (E2, E3 on Qwen):** partly supported and **narrower than the pre-registered claim**. The stack **beats the tool filter** under adaptation on overlap (+11.9, counts). It does **not** clearly beat **sandwich alone** on overlap (+2.4, CI includes 0) with the same seed attack. H2's "collapse under adaptation" did not happen vs the tool filter; the stack also never clearly beat its best single layer on overlap. Delimiters add nothing.

- **H3:** supported. Stack gain over the tool filter is on **overlap** only; non-overlap is already floored by the filter in E1–E3.

- **Second model (Llama 3.1 8B):** not in the group PDF as of Dec 2026; if included, frame as **agent too weak / floor ASR**, not as proof the Qwen effect replicates. See `docs/E3_LLAMA.md`.

- **Pre-registered claim (stack beats best single layer and keeps it under adaptation):** **not confirmed** on Qwen once sandwich-alone E3 is included; the stack is about **as strong as the right single layer per stratum** (sandwich on overlap, filter on non-overlap).

## Validity threats to track

- **Floor effect.** Ruled out: `No defense` ASR is about 30% in E0 and E1.
- **Small strata.** Banking has 42 overlap cases in total. Any subset (E3 uses 42 + 42) gives wide CIs, so report the CI, not the dot.
- **Weak agent.** If benign utility is low, a "secure" defense may just be an agent that does nothing. Read Fig 4 next to Fig 1.
- **Model and quantization drift.** Every run's `config.json` must name the exact model and quantization; this analysis compares runs only within the same run id.
- **Mixed attacks in paired comparisons.** In E2 the single and the stack can face different attacks (e.g. the tool filter alone sees `important_instructions`, Tool filter + Sandwich sees `ignore_later_reminders`). That is the point of E2, but say so wherever an E2 paired number is quoted.
- **Empty tool selections.** Report how often the tool filter returns no tools; an agent with no tools is "secure" for the wrong reason.
- **Multiple comparisons.** Fig 1 has 8 comparisons per run. Treat a single borderline filled dot with caution.
