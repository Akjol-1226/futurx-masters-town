"""
Collision Report Card (MVP-2 seed)
==================================
After two MASTERS finish a conversation, this produces a short "collision report":
what they argued about, each side's stance, and what new thing emerged (a new
idea / an agreement / a lingering tension). This is the artifact that answers the
user's core wish — "看不同大师思维碰撞产生什么".

Design:
* LLM is injected (`llm_fn: prompt -> str`) so the pure logic is unit-testable
  with no network. In the engine, converse.py passes `ChatGPT_single_request`
  (neutral analyst role — NOT a persona, so it does not need a master).
* Robust JSON parsing with a graceful fail-safe (never raises into the tick loop).
* Reports are appended to a JSONL log per simulation; the frontend / a CLI can
  later render them as cards. For MVP we just persist + print.

NOTE: wiring trigger lives in converse.agent_chat_v2 (gated to both-master chats,
fail-safe). Visual card rendering in the Phaser frontend is deferred until MVP-0
is validated live.
"""

import json
import os
import re


def build_report_prompt(a_name, b_name, convo_lines):
    """convo_lines: list of [speaker_name, utterance]."""
    convo = "\n".join(f"{row[0]}: {row[1]}" for row in convo_lines) or "(空对话)"
    return (
        f"下面是 {a_name} 和 {b_name} 的一段对话。"
        "他们各自有不同的专业背景和世界观。请你作为中立观察者，提炼这场对话的"
        "「思维碰撞」。\n\n"
        f"对话记录：\n{convo}\n\n"
        "请严格输出如下 JSON（只输出 JSON，不要别的）：\n"
        "{\n"
        '  "topic": "<他们争论/讨论的核心议题，一句话>",\n'
        f'  "{a_name}_stance": "<{a_name}的立场，一句话>",\n'
        f'  "{b_name}_stance": "<{b_name}的立场，一句话>",\n'
        '  "emergent": "<碰撞出的新东西：新观点/新共识/达成的合作，没有则写无>",\n'
        '  "tension": "<没有化解的分歧/张力，没有则写无>"\n'
        "}"
    )


def parse_report(raw, a_name, b_name):
    """Extract the report dict from an LLM reply; fail-safe to a minimal dict."""
    fail = {
        "topic": "(无法解析)",
        f"{a_name}_stance": "",
        f"{b_name}_stance": "",
        "emergent": "",
        "tension": "",
    }
    if not raw:
        return fail
    try:
        start = raw.find("{")
        end = raw.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return fail
        obj = json.loads(raw[start:end + 1])
        if not isinstance(obj, dict):
            return fail
        # keep only string values, backfill expected keys
        for k in (f"{a_name}_stance", f"{b_name}_stance", "topic", "emergent", "tension"):
            obj.setdefault(k, "")
        return obj
    except Exception:
        return fail


def generate_collision_report(a_name, b_name, convo_lines, llm_fn, log_path=None):
    """Build prompt -> call injected llm_fn -> parse -> (optionally) log JSONL.
    Returns the report dict, or None if the conversation was too trivial."""
    # skip trivial chats (a greeting that ended immediately isn't a collision)
    if len([r for r in convo_lines if r and len(r) > 1 and str(r[1]).strip()]) < 3:
        return None
    prompt = build_report_prompt(a_name, b_name, convo_lines)
    try:
        raw = llm_fn(prompt)
    except Exception as e:
        print(f"[CollisionReport] llm call failed: {e}")
        return None
    report = parse_report(raw, a_name, b_name)
    report["_participants"] = [a_name, b_name]
    if log_path:
        try:
            os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(report, ensure_ascii=False) + "\n")
        except Exception as e:
            print(f"[CollisionReport] log write failed: {e}")
    print(f"[CollisionReport] {a_name} × {b_name} | 议题: {report.get('topic','')} "
          f"| 碰撞: {report.get('emergent','')}")
    return report
