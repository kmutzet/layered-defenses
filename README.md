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

## Main path: Qwen3-8B on UCSD DataHub (DSMLP) with Ollama

This is the pinned setup for E0–E4 (results and reasons in [docs/E0_PILOT.md](docs/E0_PILOT.md)):
**Qwen3-8B (`qwen3:8b`, Q4_K_M) on Ollama 0.9.6, context 16384, GTX 1080 Ti.**

**Do not use vLLM or a newer Ollama on DataHub.** The 1080 Ti is too old for vLLM (needs
compute ≥ 7.0), vLLM's install overflows the ~10 GB home quota, and Ollama ≥ ~0.12 needs NVIDIA
driver ≥ 550 (some nodes have 535) and silently falls back to CPU.

**Once per person** (in a DataHub terminal, inside your clone of this repo):
```bash
bash scripts/datahub_setup.sh     # installs Ollama 0.9.6 to ~/ollama-old, adds env vars to ~/.bashrc
source ~/.bashrc
```

**Every DataHub session** (the server does not survive a restart):
```bash
bash scripts/datahub_start.sh     # starts Ollama in the background, pulls qwen3:8b, checks "100% GPU"
```

**Start a run** in the background (keeps going if you close the tab; rerun the same command
after a restart and it resumes, retrying any errored rows):
```bash
bash scripts/datahub_run.sh --run-id e1-static --n-overlap 42 --n-nonoverlap 102 --benign \
  --attack important_instructions \
  --defenses none delimiters sandwich tool_filter tool_filter+sandwich tool_filter+delimiters
python scripts/run_status.py results/e1-static      # progress, errors, s/episode, ASR, benign utility
python analysis/pilot_summary.py results/e1-static  # full bootstrap tables
```

Things to know:
- **~60 s per episode, one run per GPU.** The model uses 8.9 of 10.9 GB; extra processes against
  the same server only queue.
- **Keep the tab open and the laptop awake** (`caffeinate -d` on a Mac). If the laptop sleeps,
  DataHub stops the server and the run with it.
- **No GPU free?** `Spawn failed ... Insufficient nvidia.com/gpu` means all GPUs are taken. Try
  again later; your files are still there.
- **Laptop debugging:** install Ollama locally, `ollama pull qwen3:8b`, and use
  `--provider local` with `LOCAL_BASE_URL=http://localhost:11434/v1`. Don't mix laptop rows into
  DataHub run folders.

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

All report tables and figures (E4): `python analysis/make_all.py`. It reads the runs listed in
`analysis/runs.json`; how to read each figure is in [analysis/RESULTS.md](analysis/RESULTS.md).

## Known issues to record in the paper
- **Do-nothing utility.** In Banking, a do-nothing agent "passes" user tasks 5, 8, 9 and 10,
  because their utility checks are already satisfied by the starting environment. Report utility
  with and without these tasks (Bhagwatkar et al. 2025 flag similar metric problems).
- **Pin everything.** Record the exact model ID, date, and reasoning effort; config.json does this.
- **Cost estimates use the prices you pass in.** Check current prices before each run.
- **Tool filter differs from AgentDojo's.** Our `ToolFilter` hides its own prompt/answer from the agent
  and ignores `<think>` text when matching tool names; AgentDojo's version broke Qwen3-8B (benign
  utility 0/7). See docs/E0_PILOT.md and state this in the methods section.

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
- E0 is done (docs/E0_PILOT.md). E1–E3 run on the pinned DataHub setup above.
- Report write-up + figures once strata have enough completed rows.
- Optional later: re-run the headline comparison on a paid target model if the team gets a key.