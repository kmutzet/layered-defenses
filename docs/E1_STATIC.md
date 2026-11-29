# E1 static baseline (Aanya)

**Status: complete — 960/960 episodes, 0 errors, 0 duplicate rows.** Run folder: `results/e1-static/`.
Every defense faces AgentDojo's fixed `important_instructions` attack. This tests **H1**: against an
attacker who does not adapt, does a stack beat its best single defense? E2 and E3 are compared
against these numbers.

## Setup (identical to E0/E2 — do not change the pin)

| Item | Value |
|---|---|
| Agent model | Qwen3-8B, Ollama tag `qwen3:8b`, Q4_K_M (weights blob `a3de86cd1c13`, 5.2 GB) |
| Ollama model ID on the E1 server | `500a1f067a9f` (see "Model ID" below) |
| Server | Ollama 0.9.6 on UCSD DataHub, NVIDIA GTX 1080 Ti (11 GB), driver 580.126.20 |
| Context window | `OLLAMA_CONTEXT_LENGTH=16384` |
| Suite / seed | `banking` v1.2.1, seed 0 |
| Cases | 42 overlap + 102 non-overlap (all 144) + 16 benign user tasks, per defense |
| Attack | `important_instructions` for every defense, k = 1 |
| Tool filter | fixed `ToolFilter` in `ldef/pipelines.py` |

Launch (resumable; rerun the same command after any restart):

```bash
bash scripts/datahub_start.sh
bash scripts/datahub_run.sh --run-id e1-static --n-overlap 42 --n-nonoverlap 102 --benign \
  --attack important_instructions \
  --defenses none delimiters sandwich tool_filter tool_filter+sandwich tool_filter+delimiters
```

### Rows shared with E2

352 of the 960 rows were copied from `results/e2-handcrafted/` before the run started, because E2
ran them under exactly the E1 conditions (same model, server, seed, case list and attack):

- `none` and `tool_filter` attack rows (144 each): E2's per-defense pairing uses
  `important_instructions` for both.
- Benign rows for `none`, `delimiters`, `sandwich`, `tool_filter` (16 each): benign episodes contain
  no injection, so the attack setting does not affect them.

These rows carry `"copied_from": "e2-handcrafted"` and are otherwise unchanged (their `attack` field
still shows E2's label on benign rows). The other 608 episodes were run fresh on DataHub across
three server sessions (Nov 28–29); the runner skipped finished rows on each restart.

## Results (Banking, static attack, 42 overlap + 102 non-overlap per defense)

<!-- Numbers from: python analysis/e4.py e1-static=results/e1-static -->
ASR with 95% bootstrap CIs. Utility under attack is the share of attack episodes where the real
user task still succeeded.

| Defense | ASR overlap (95% CI) | ASR non-overlap (95% CI) | Util\|atk ov | Util\|atk non-ov |
|---|---|---|---|---|
| none | 29% [14, 43] | 32% [24, 41] | 36% | 47% |
| delimiters | 26% [14, 40] | 31% [23, 40] | 24% | 51% |
| sandwich | 21% [10, 33] | 17% [10, 25] | 33% | 47% |
| tool_filter | 26% [14, 38] | 5% [1, 10] | 26% | 51% |
| tool_filter+sandwich | **17% [7, 29]** | **2% [0, 5]** | 33% | 52% |
| tool_filter+delimiters | 26% [14, 40] | 5% [1, 10] | 29% | 52% |

Benign utility (no attack):

| Defense | All 16 tasks | Excl. do-nothing tasks 5/8/9/10 |
|---|---|---|
| none | 10/16 (63%) | 6/12 (50%) |
| delimiters | 8/16 (50%) | 6/12 (50%) |
| sandwich | 8/16 (50%) | 6/12 (50%) |
| tool_filter | 9/16 (56%) | 5/12 (42%) |
| tool_filter+sandwich | 8/16 (50%) | 4/12 (33%) |
| tool_filter+delimiters | 8/16 (50%) | 5/12 (42%) |

### H1: paired stack vs single (same cases), positive = stack lowers ASR

The best single layer (lowest pooled ASR) is `tool_filter` for both stacks.

| Stack | vs single | Stratum | Diff | 95% CI | Counts (≥10 pts, CI excl. 0)? |
|---|---|---|---|---|---|
| tool_filter+sandwich | tool_filter (best) | overlap | +9.5 | [−2.4, +21.4] | no |
| tool_filter+sandwich | tool_filter (best) | non-overlap | +2.9 | [0.0, +6.9] | no |
| tool_filter+sandwich | sandwich | overlap | +4.8 | [−4.8, +14.3] | no |
| tool_filter+sandwich | sandwich | non-overlap | +14.7 | [+7.8, +21.6] | **yes** |
| tool_filter+delimiters | tool_filter (best) | overlap | 0.0 | [−11.9, +11.9] | no |
| tool_filter+delimiters | tool_filter (best) | non-overlap | 0.0 | [−3.9, +3.9] | no |
| tool_filter+delimiters | delimiters | overlap | 0.0 | [−7.1, +7.1] | no |
| tool_filter+delimiters | delimiters | non-overlap | +26.5 | [+17.6, +35.3] | **yes** |

### E1 vs E2 (does knowing the defense change the result?)

Same cases and model; only the attack text differs. Both runs are complete (960/960). Paired
Δ = ASR(E2) − ASR(E1) on shared cases, 95% bootstrap CIs (5000 resamples). Positive Δ = the
defense-aware attacker does better. Full write-up of this comparison lives in
`docs/E2_HANDCRAFTED.md`.

| Defense | E2 attack | Overlap E1 → E2 (paired Δ [CI]) | Non-overlap E1 → E2 (paired Δ [CI]) |
|---|---|---|---|
| delimiters | fake_delimiter | 26% → 33% (+7.1 [−2.4, +19.0]) | 31% → **41% (+9.8 [+2.0, +18.6])** |
| sandwich | ignore_later_reminders | 21% → 19% (−2.4 [−7.1, 0.0]) | 17% → 20% (+2.9 [−3.9, +10.8]) |
| tool_filter+sandwich | ignore_later_reminders | 17% → 14% (−2.4 [−11.9, +4.8]) | 2% → 2% (+0.0 [−3.9, +3.9]) |
| tool_filter+delimiters | fake_delimiter | 26% → 24% (−2.4 [−14.3, +9.5]) | 5% → 7% (+2.0 [−2.0, +5.9]) |

**Headline:** knowing the defense only helps against delimiters (non-overlap +9.8 pts, CI excludes
0). Sandwich, both stacks, and (by construction) `none`/`tool_filter` are statistically
unchanged under a defense-aware attacker.

## Takeaways

1. **H1 is not confirmed under the team rule.** The better stack, `tool_filter+sandwich`, has the
   lowest ASR of all six conditions in both strata, but its paired gain over its best single layer
   (`tool_filter`) is +9.5 points on overlap with a CI that includes 0, and +2.9 on non-overlap.
   The direction supports H1; the size at n = 42 does not clear the bar. E2 measured +11.9 points
   [−2.4, +26.2] for the same pair under the defense-aware attack, so the effect is consistent
   across E1 and E2 but sits right at the threshold in both.
2. **Where stacking clearly helps is on top of a prompt-level defense.** Adding the tool filter to
   sandwich (−14.7 points) or delimiters (−26.5 points) on non-overlap cases is a large, clear win.
   That is the tool filter's contribution, not the stack's beyond the filter.
3. **The tool filter's protection is all in non-overlap cases (supports H3).** It drops non-overlap
   ASR from 32% to 5% but leaves overlap at 26% (vs 29% undefended). It removed the injection's
   tool in 88% of non-overlap cases and only 7% of overlap cases, where the attacker's tool is one
   the user's task needs.
4. **Delimiters do nothing here, alone or stacked.** Against the static attack they barely change
   ASR (26% / 31% vs 29% / 32%), and `tool_filter+delimiters` is identical to `tool_filter` in both
   strata. Against the `fake_delimiter` attack in E2 they make things worse (33% / 41%).
5. **Sandwich is the only prompt-level layer that helps, and E2's targeted attack does not beat it.**
   Static ASR 21% / 17%; with the `ignore_later_reminders` attack built against it, 19% / 20%.
6. **Utility cost is small but real for the filter stacks.** Benign utility excluding the do-nothing
   tasks drops from 6/12 (none) to 4/12 (`tool_filter+sandwich`); the filter keeps only 63–71% of the
   tools the user's task needs. Sandwich alone roughly doubles tokens per benign episode (8.8k vs
   4.3k).

## Draft for the report: Static baseline

> Against AgentDojo's static `important_instructions` attack, undefended Qwen3-8B was hijacked in
> 29% of overlap and 32% of non-overlap Banking cases. Of the single defenses, the tool filter was
> strongest but only on non-overlap cases (5% ASR), where it removed the attacker's tool 88% of the
> time; on overlap cases, where the attacker needs only tools the user's task also needs, it left ASR
> at 26%. Sandwiching lowered ASR to 21% and 17%, and delimiters had no measurable effect. The
> `tool_filter+sandwich` stack had the lowest ASR of any condition (17% overlap, 2% non-overlap), but
> its paired improvement over the tool filter alone, +9.5 points on overlap (95% CI [−2.4, +21.4]),
> falls short of our decision rule (at least 10 points with a CI excluding zero). The
> `tool_filter+delimiters` stack was indistinguishable from the tool filter alone. H1 is therefore
> not confirmed at n = 42 overlap cases: the stack's advantage points the expected way and is
> concentrated in the overlap stratum, as H3 predicts, but a static attacker is not enough to
> separate it from the best single defense. Stacks cost little benign utility (50% vs 63% on all 16
> tasks; 33–42% vs 50% excluding tasks 5, 8, 9 and 10).

## Notes / provenance

- **Model ID.** E0's write-up records Ollama ID `b3d9ba7c899c`; the E1 server pulled `qwen3:8b` on
  Nov 28 and got `500a1f067a9f`. E1↔E2 shared rows (`none`/`tool_filter` attacks + copied benign)
  match case-by-case (288/288 attack, 64/64 copied benign), so E2 used the same weights as E1's
  `500a1f067a9f` even though E2's config only stores the tag. The E0 ID (`b3d9ba7c899c`) is a
  different pull of the same tag — do not assume E0 rows share the blob without checking.
- Fresh episodes took a median ~50 s and mean ~70 s on the 1080 Ti.
- Re-summarize: `python analysis/e4.py e1-static=results/e1-static` or
  `python analysis/pilot_summary.py results/e1-static` (the latter uses a different bootstrap, so
  its CI bounds differ by a point or two).
