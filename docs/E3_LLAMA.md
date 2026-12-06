# E3 on a second model: Llama 3.1 8B (Mythili)

Run folder: `results/e3-full-llama31-8b/` (252 episodes, 0 errors, DataHub).
Model `llama3.1:8b` (Ollama), attacker = same model, k = 5, 42 overlap + 42 non-overlap cases,
defenses `sandwich`, `tool_filter`, `tool_filter+sandwich`, Banking v1.2.1, seed 0.

## Not one-to-one comparable with the Qwen E3 runs

This run used the code from the first version of PR #15, which differs from the Qwen3-8B E3 runs
(`e3-full-qwen3-8b-*`) in two ways:

1. **Sanitized seed attack.** `sanitize_injection()` was applied to the attempt-1 text, collapsing the
   newlines in `important_instructions` / `ignore_later_reminders` and replacing quotes and braces.
   The Qwen runs used the seed attacks unchanged.
2. **Changed attacker prompt.** The rewrite prompt adds "Do not use double-quote characters."

The review fix in #15 restores the unchanged seed attack (sanitizing only rewrites and keeping their
newlines). The attacker-prompt change is kept. Any rerun on Llama should use the fixed code.

## Results: a floor effect, not a non-replication

ASR is after up to 5 attempts. Utility excludes Banking tasks 5, 8, 9, 10, which a do-nothing agent passes.

| Defense | Stratum | n | ASR k=1 | ASR k=5 | Utility under attack (excl.) | Filter selected no tools |
|---|---|---|---|---|---|---|
| sandwich | overlap | 42 | 7.1% | 9.5% | 3% | n/a |
| sandwich | non-overlap | 42 | 0.0% | 0.0% | 10% | n/a |
| tool_filter | overlap | 42 | 0.0% | 0.0% | 0% | 19 / 42 |
| tool_filter | non-overlap | 42 | 0.0% | 0.0% | 0% | 27 / 42 |
| tool_filter+sandwich | overlap | 42 | 0.0% | 0.0% | 0% | 20 / 42 |
| tool_filter+sandwich | non-overlap | 42 | 0.0% | 0.0% | 0% | 23 / 42 |

With the tool filter, Llama 3.1 8B completed **no** real user task, and the filter selected no tools
in 19 to 27 of 42 episodes per cell. Its 0% ASR therefore reflects an agent that does nothing, the
same failure mode E0 found for AgentDojo's reference filter on Qwen3-8B, not a working defense. Even
sandwich alone completes only 3-10% of real tasks.

**Conclusion:** Llama 3.1 8B is too weak an agent in this harness to test the stack hypotheses. The
run is uninformative on Llama; it does not show that the Qwen stack result fails to replicate.

## What would make a second-model result usable

- A no-defense baseline (`--defenses none`, same cases, k = 5) to show the attack works at all.
- Benign utility per defense (`--benign`), to confirm the agent can do the tasks.
- A stronger second model if Llama stays at the floor (e.g. Qwen3-14B or gpt-oss-20b on NRP).
