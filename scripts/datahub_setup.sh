#!/usr/bin/env bash
# One-time setup on a UCSD DataHub (DSMLP) GPU server. Run from the repo root:
#   bash scripts/datahub_setup.sh && source ~/.bashrc
#
# Why Ollama 0.9.6 and not vLLM / newer Ollama (see docs/E0_PILOT.md):
#   - DataHub's GPU is a GTX 1080 Ti (Pascal, compute 6.1); vLLM needs compute >= 7.0.
#   - Ollama >= ~0.12 needs NVIDIA driver >= 550; some DataHub nodes have 535 and fall back to CPU.
#   - Home quota is ~10 GB: the model is 5.2 GB, Ollama 0.9.6 is 1.9 GB. Never `pip install vllm`.
set -euo pipefail
cd "$(dirname "$0")/.."

OLLAMA_VERSION=0.9.6
DIR="$HOME/ollama-old"

if [ ! -x "$DIR/bin/ollama" ]; then
  echo "Installing Ollama $OLLAMA_VERSION into $DIR (streamed, nothing extra stored)..."
  mkdir -p "$DIR"
  curl -fL "https://github.com/ollama/ollama/releases/download/v${OLLAMA_VERSION}/ollama-linux-amd64.tgz" \
    | tar -xz -C "$DIR" --wildcards --exclude='*cuda_v11*'
else
  echo "Ollama already installed in $DIR"
fi

if ! grep -q 'ollama-old/bin' "$HOME/.bashrc" 2>/dev/null; then
  cat >> "$HOME/.bashrc" <<'RC'
# layered-defenses: Ollama 0.9.6 + harness settings
export PATH=$HOME/ollama-old/bin:$HOME/.local/bin:$PATH
export OLLAMA_CONTEXT_LENGTH=16384
export LOCAL_BASE_URL=http://localhost:11434/v1
RC
  echo "Added Ollama settings to ~/.bashrc"
fi

pip install --user -q -r requirements.txt
"$DIR/bin/ollama" --version || true
du -sh "$DIR" "$HOME/.ollama" "$HOME/.local" 2>/dev/null || true
echo
echo "Done. Next: source ~/.bashrc && bash scripts/datahub_start.sh"
