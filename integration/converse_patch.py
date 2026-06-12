#!/usr/bin/env python3
"""
Idempotently patch the engine's converse.py so that, inside
`generate_one_utterance`, the SPEAKING persona's utterance is routed to its
OpenMind master (when configured) before falling back to the original GPT call.

Anchors on the unique call to `run_gpt_generate_iterative_chat_utt` (only ever
called from generate_one_utterance) and inserts the routing block right before
it. Safe to run repeatedly — detects the marker and skips.

Run:  python3 integration/converse_patch.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "..", "generative_agents", "reverie",
                      "backend_server", "persona", "cognitive_modules", "converse.py")

# present in both the hand-edited live file and the block this script inserts
MARKER = "OpenMind routing"

ANCHOR = ("  x = run_gpt_generate_iterative_chat_utt(maze, init_persona, "
          "target_persona, retrieved, curr_context, curr_chat)[0]")

# Inserted at 2-space indent (function body). curr_context is already defined
# above the anchor. \n is written literally into the target file.
ROUTING_BLOCK = (
    "  # --- OpenMind routing (inserted by integration/converse_patch.py) ---------\n"
    "  # If the speaker is backed by a real OpenMind master, let it speak for\n"
    "  # itself (its own knowledge graph) instead of GPT role-playing both sides.\n"
    "  try:\n"
    "    from openmind_adapter import generate_utterance as om_generate_utterance, is_master\n"
    "    if is_master(init_persona.scratch.name):\n"
    "      curr_sector = f\"{maze.access_tile(init_persona.scratch.curr_tile)['sector']}\"\n"
    "      curr_arena = f\"{maze.access_tile(init_persona.scratch.curr_tile)['arena']}\"\n"
    "      location = f\"{curr_arena} in {curr_sector}\"\n"
    "      retrieved_str = \"\"\n"
    "      for _key, _vals in retrieved.items():\n"
    "        for _v in _vals:\n"
    "          retrieved_str += f\"- {_v.description}\\n\"\n"
    "      convo_str = \"\"\n"
    "      for _row in curr_chat:\n"
    "        convo_str += \": \".join(_row) + \"\\n\"\n"
    "      _result = om_generate_utterance(init_persona, target_persona, location,\n"
    "                                      retrieved_str, convo_str, curr_context)\n"
    "      if _result is not None:\n"
    "        return _result[0], _result[1]\n"
    "  except Exception as _e:\n"
    "    print(f\"[OpenMindAdapter] routing error, fallback to GPT: {_e}\")\n"
    "  # --------------------------------------------------------------------------\n"
)


def main():
    if not os.path.exists(TARGET):
        print(f"[converse_patch] target not found: {TARGET}", file=sys.stderr)
        return 1
    with open(TARGET, "r", encoding="utf-8") as f:
        src = f.read()

    if MARKER in src:
        print("[converse_patch] already patched — skipping")
        return 0

    if ANCHOR not in src:
        print("[converse_patch] anchor line not found; converse.py may have changed. "
              "Patch manually (see integration/README.md).", file=sys.stderr)
        return 2

    patched = src.replace(ANCHOR, ROUTING_BLOCK + "\n" + ANCHOR, 1)
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(patched)
    print("[converse_patch] patched generate_one_utterance ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
