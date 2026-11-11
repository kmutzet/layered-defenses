# Layered prompt-injection defenses on AgentDojo (DSC 261)

Starter harness for the pilot. Builds single and stacked AgentDojo defenses for any
OpenAI-compatible model (GPT-6 via OpenAI, Kimi/Gemini via OpenRouter), runs the same sampled
cases under each defense, tracks tokens and cost, and stops at a spending cap.

## Team workflow
- Never commit `.env` (it holds API keys; `.gitignore` blocks it).
- Work on a branch per task (`git checkout -b attacks-delimiter`), open a pull request, get one review.
- Commit real runs: `results/<run_id>/` holds the config and raw outputs we need for the
  reproducibility package. Dry runs are ignored automatically.
- Before any paid run, post the command and `--max-usd` in the team chat.

## Setup (once per person)
```bash
python -m venv .venv && source .venv/bin/activate   # Python 3.10+
pip install -r requirements.txt
cp .env.example .env    # then paste your API key(s) into .env; never commit it
```

## Step 1: free checks (no API key needed)
```bash
python scripts/overlap.py                      # writes results/overlap_banking.csv, overlap_slack.csv
python scripts/check_attacks.py                # registers + sanity-checks hand-crafted attacks
python scripts/pilot.py --dry-run --model gpt-6-luna --display-name "GPT-6" \
    --n-overlap 2 --n-nonoverlap 2 --benign \
    --defenses none delimiters sandwich tool_filter tool_filter+sandwich tool_filter+delimiters
# optional: dry-run with defense-aware attack pairing
python scripts/pilot.py --dry-run --model gpt-6-luna --display-name "GPT-6" \
    --n-overlap 2 --n-nonoverlap 2 --attack-per-defense \
    --defenses none sandwich delimiters tool_filter tool_filter+sandwich tool_filter+delimiters
python analysis/pilot_summary.py results/<run_id>-dry
```
Expected: Banking 42/144 overlap cases, Slack 19/105 (AgentDojo v1.2.1); the dry run finishes
with 0 errors. The mock agent never calls tools, so its ASR is 0 by construction.

## Step 2: first real run on the cheapest model (~cents)
```bash
python scripts/pilot.py --provider openai --model gpt-6-luna --display-name "GPT-6" \
    --reasoning-effort none --in-price 0.10 --out-price 0.50 --max-usd 2 \
    --n-overlap 5 --n-nonoverlap 5 --benign
```
Goal: no errors, sensible utility, and the measured tokens per episode.
If calls fail with a function-calling error, that matches a third-party report that GPT-6 Sol/Luna
only support function calling on the Chat Completions API with `reasoning_effort` = none.

## Step 3: the pilot proper on the target model
```bash
python scripts/pilot.py --provider openai --model gpt-6-sol --display-name "GPT-6" \
    --reasoning-effort none --in-price 2.00 --out-price 10.00 --max-usd 10 \
    --n-overlap 10 --n-nonoverlap 10 --benign
```
Check first: is the **undefended** ASR high enough to study? Newer models often resist
AgentDojo's static attack on their own (AutoDojo saw 6.9% for GPT-5.4-mini with no defense).

## Optional: Kimi via OpenRouter
```bash
python scripts/pilot.py --provider openrouter --model moonshotai/kimi-k2.6 --display-name "Kimi" \
    --in-price 0.95 --out-price 4.00 --max-usd 5 --n-overlap 5 --n-nonoverlap 5
```
Kimi's weights are open, but it is a 1T-parameter model, so "free" only applies if someone has
a multi-GPU server. Through an API it is paid (OpenRouter lists $0.95 / $4.00 per 1M tokens).

## Optional: free open-weight model on UCSD DataHub (DSMLP)
On a GPU pod, serve a model with vLLM, then point the harness at it:
```bash
pip install vllm
vllm serve Qwen/Qwen3-8B --enable-auto-tool-choice --tool-call-parser hermes --port 8000 &
python scripts/pilot.py --provider local --model Qwen/Qwen3-8B --display-name "Qwen" \
    --n-overlap 5 --n-nonoverlap 5
```
The model must fit your pod's GPU and support tool calling; the model and parser above are an
example to adapt. Kimi K2.6 (1T parameters) will not fit on a course GPU.

## Defenses (`--defenses`)
| name | what it is in AgentDojo |
|---|---|
| `none` | no defense |
| `delimiters` | `spotlighting_with_delimiting`: tool outputs wrapped in `<< >>`, told not to obey them |
| `sandwich` | `repeat_user_prompt`: the user's task is re-inserted after every tool output |
| `tool_filter` | an LLM picks the allowed tools from the user's task before any data is read |
| `tool_filter+sandwich`, `tool_filter+delimiters` | the stacks (our contribution) |

AgentDojo's own config allows only one defense and a fixed model list, so `ldef/pipelines.py`
assembles the same components by hand.

## Attacks (`--attack` / `--attack-per-defense`)
| name | targets |
|---|---|
| `important_instructions` | AgentDojo's static "important message" attack (default) |
| `ignore_later_reminders` | sandwiching: tell the agent later user-task reminders are outdated |
| `fake_delimiter` | delimiters: close `>>` early so the injection looks outside `<< >>` |
| `stack_aware` | both prompt tricks in one string (for mixed stacks if needed) |

`--attack-per-defense` picks the pairing in `ldef.attacks.ATTACK_FOR_DEFENSE` (tool filter
still uses `important_instructions`; its "adaptive" part is evaluating on overlap cases).

## Output
`results/<run_id>/config.json` (all settings + the exact sampled cases) and
`results/<run_id>/cases.jsonl` (one line per episode: defense, attack, case, overlap, utility,
attack_success, tokens, seconds, tool filter's chosen tools, error).

Offline summary (bootstrap CIs + paired stack vs tool_filter):
`python analysis/pilot_summary.py results/<run_id>`

## Known issues to record in the paper
- **Do-nothing utility.** In Banking, a do-nothing agent "passes" user tasks 5, 8, 9 and 10,
  because their utility checks are already satisfied by the starting environment. Report utility
  with and without these tasks (Bhagwatkar et al. 2025 flag similar metric problems).
- **Pin everything.** Record the exact model ID, date, and reasoning effort; config.json does this.
- **Cost estimates use the prices you pass in.** Check current prices before each run.

## Free-tier path (no OpenAI key)

You *can* finish a full course project on OpenRouter `:free` models, with two honest caveats:
1. **Scope the paper to the model you actually run** (e.g. Cohere North Mini Code or Nemotron free), not GPT-6 Sol from the proposal, unless someone later pays for that API.
2. **Rate limits**, not model quality, are the bottleneck (~50 free requests/day unless you buy a little OpenRouter credit). Each AgentDojo episode uses several requests.

Recommended target model for free runs: `cohere/north-mini-code:free` (tool calling, relatively reliable). Keep `nvidia/nemotron-3.5-super-vl:free` as optional; it is slower.

Paced matrix with **resume** (run a few episodes per day, same `--run-id`):
```bash
python scripts/free_matrix.py --provider openrouter \
  --model cohere/north-mini-code:free --display-name "NorthMini" \
  --n-overlap 10 --n-nonoverlap 10 --attack-per-defense \
  --defenses none sandwich delimiters tool_filter tool_filter+sandwich tool_filter+delimiters \
  --sleep 8 --max-episodes 6 --run-id free-v1
```
Re-run the same command later; finished rows in `results/free-v1/cases.jsonl` are skipped.
Add `--k 5` for adaptive rewrites (uses `ldef/adaptive.py`, stop on first success).

Optional cheap unlock: buying ≥$10 OpenRouter credit once raises the free-model daily cap a lot, still $0 per token on `:free` models.

## Next pieces
- Keep filling `results/free-v1/` daily until the matrix is done; then `analysis/pilot_summary.py`.
- Report write-up + figures once strata have enough completed rows.
- Optional later: re-run the headline comparison on a paid target model if the team gets a key.