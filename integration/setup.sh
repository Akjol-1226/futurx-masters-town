#!/usr/bin/env bash
# ============================================================================
# setup.sh — reconstruct a runnable engine from scratch and wire in OpenMind.
# Idempotent: safe to re-run. Does NOT install Python deps (see RUNBOOK).
# ============================================================================
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ENGINE="$ROOT/generative_agents"
BACKEND="$ENGINE/reverie/backend_server"
STORAGE="$ENGINE/environment/frontend_server/storage"

# 1. clone engine if missing (vendored, .git removed) -----------------------
if [ ! -d "$ENGINE" ]; then
  echo "[setup] cloning generative_agents ..."
  git clone --depth 1 https://github.com/joonspk-research/generative_agents.git "$ENGINE"
  rm -rf "$ENGINE/.git"
else
  echo "[setup] engine already present"
fi

# 2. install adapter + economy module ---------------------------------------
cp "$ROOT/integration/openmind_adapter.py" "$BACKEND/openmind_adapter.py"
cp "$ROOT/integration/town_economy.py" "$BACKEND/town_economy.py"
cp "$ROOT/integration/town_collision.py" "$BACKEND/town_collision.py"
# gateway-patched gpt_structure (api_base + configurable models + chat-routed legacy)
cp "$ROOT/integration/gpt_structure.py" "$BACKEND/persona/prompt_template/gpt_structure.py"
# defensive spatial_memory (strips stray braces/quotes from LLM address parts)
cp "$ROOT/integration/spatial_memory.py" "$BACKEND/persona/memory_structures/spatial_memory.py"
echo "[setup] adapter + economy + collision + gpt_structure + spatial_memory installed"

# 3. utils.py loader (no secrets) + .env (real values, gitignored) ----------
cp "$ROOT/integration/utils.template.py" "$BACKEND/utils.py"   # loader, safe to overwrite
if [ ! -f "$BACKEND/.env" ]; then
  cp "$ROOT/integration/.env.example" "$BACKEND/.env"
  echo "[setup] .env created from example -> FILL IN $BACKEND/.env"
else
  echo "[setup] .env exists, left untouched"
fi

# 4. patch converse.py (idempotent) -----------------------------------------
python3 "$ROOT/integration/converse_patch.py"

# 5. install master personas (fork base sim, overlay our scratch.json) ------
PSRC="$ROOT/integration/personas/base_the_ville_masters"
BASE="$STORAGE/base_the_ville_isabella_maria_klaus"
FORK="$STORAGE/base_the_ville_masters"
if [ -d "$PSRC" ]; then
  if [ ! -d "$FORK" ]; then
    cp -R "$BASE" "$FORK"
    echo "[setup] forked base sim -> base_the_ville_masters"
  fi
  # overlay each authored scratch.json
  while IFS= read -r -d '' s; do
    rel="${s#"$PSRC"/}"
    dest="$FORK/$rel"
    mkdir -p "$(dirname "$dest")"
    cp "$s" "$dest"
    echo "[setup] overlaid $rel"
  done < <(find "$PSRC" -name 'scratch.json' -print0)
else
  echo "[setup] integration/personas/base_the_ville_masters not found — skip persona install"
fi

echo "[setup] done."
echo "         next: 1) fill $BACKEND/utils.py keys + host ids"
echo "               2) follow RUNBOOK.md to launch frontend + reverie"
