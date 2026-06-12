"""
OpenMind Adapter
================
Routes the *high-value cognitive* calls of the Stanford generative-agents engine
to the OpenMind AI-master chat API, so each persona speaks from its own real
knowledge graph instead of a single GPT role-playing both sides of a chat.

Mechanical calls (pathfinding, action grounding, emoji/event-triple, embeddings,
hourly scheduling) stay on OpenAI via gpt_structure.py. See the routing table in
docs/plans/2026-06-10-aitown-05-mvp0-engine-spec.md.

MVP-0 scope: only conversation utterances are routed here. The turn-by-turn
loop already exists in converse.agent_chat_v2 — we just make each utterance come
from the *speaking* persona's master.

Design notes
------------
* Non-streaming: the engine tick is a synchronous blocking loop, so we use a
  plain blocking HTTP call (no SSE / asyncio) for MVP-0.
* Graceful degradation: any failure (no config, network error, bad response)
  returns None so the caller falls back to the original GPT path. The town keeps
  running even with zero masters configured.
* Dual-cognition gap: the master has no idea what it has been doing in town, so
  we inject Scratch state (time / location / current action / who it sees) into
  every prompt.
"""

import json
import re

try:
    import requests
except Exception:  # pragma: no cover - requests is in requirements.txt
    requests = None

# Config comes from utils.py (created from integration/utils.template.py).
# Everything is optional; missing config simply disables master routing.
try:
    from utils import (
        openmind_base_url,
        openmind_api_key,
        persona_host_map,
        openmind_enabled,
    )
except Exception:
    openmind_base_url = ""
    openmind_api_key = ""
    persona_host_map = {}
    openmind_enabled = False

try:
    from utils import openmind_timeout
except Exception:
    openmind_timeout = 30

try:
    from utils import openmind_chat_path
except Exception:
    # {host} is replaced with the persona's host id. Confirm against your
    # deployment: external API (8081) typically exposes /stream; the admin
    # /complete route returns a single JSON. We consume either.
    openmind_chat_path = "/v1/chat/{host}/complete"

# Maximum characters of master reply we keep as a single utterance.
_MAX_UTT_CHARS = 600
# Words that strongly suggest the speaker is wrapping up the conversation.
_FAREWELL = ["bye", "goodbye", "see you", "talk later", "take care",
             "再见", "回头聊", "下次聊", "先走了", "失陪", "保重", "拜拜"]


def _host_for(persona_name):
    return persona_host_map.get(persona_name)


def is_master(persona_name):
    """True if this persona is backed by a configured OpenMind master."""
    return bool(openmind_enabled and _host_for(persona_name))


def _looks_like_farewell(text):
    low = text.lower()
    return any(w in low for w in _FAREWELL)


def _build_prompt(speaker, target, location, retrieved_str, convo_str, curr_context):
    """The master already knows WHO it is; we only supply the situation + the
    conversation so far, and ask for its next line. Scratch state is injected to
    fix the dual-cognition gap."""
    mem = retrieved_str.strip() or "（暂无特别相关的记忆）"
    convo = convo_str.strip() or "（对话还没开始，由你开口）"
    return (
        "[你正身处一个虚拟小镇，作为你自己与他人即时对话。"
        "请完全以你本人的身份、专业知识和说话风格回应，不要扮演对方。]\n\n"
        f"当前时间：{speaker.scratch.curr_time}\n"
        f"你所在位置：{location}\n"
        f"你正在做：{speaker.scratch.act_description}\n"
        f"此刻的情况：{curr_context}\n\n"
        f"你脑海中相关的记忆：\n{mem}\n\n"
        f"你（{speaker.scratch.name}）正在和 {target.scratch.name} 对话。"
        f"目前的对话记录：\n{convo}\n\n"
        f"请只说出你接下来要对 {target.scratch.name} 说的**一句话**："
        "自然口语，不要旁白、不要加引号、不要写自己名字做前缀。"
    )


def _conversation_id(a_name, b_name, curr_time):
    try:
        day = curr_time.strftime("%Y%m%d")
    except Exception:
        day = "noday"
    pair = "_".join(sorted([a_name.replace(" ", ""), b_name.replace(" ", "")]))
    return f"town_chat_{pair}_{day}"


def _extract_text(data):
    """OpenMind chat response shape varies across deployments; try common shapes.
    Returns a string or ''."""
    if isinstance(data, str):
        return data
    if not isinstance(data, dict):
        return ""
    # direct keys
    for k in ("answer", "content", "text", "message", "reply", "output"):
        v = data.get(k)
        if isinstance(v, str) and v.strip():
            return v
    # nested data envelope
    inner = data.get("data")
    if isinstance(inner, dict):
        got = _extract_text(inner)
        if got:
            return got
    # OpenAI-style choices
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        msg = choices[0].get("message") if isinstance(choices[0], dict) else None
        if isinstance(msg, dict) and isinstance(msg.get("content"), str):
            return msg["content"]
        if isinstance(choices[0], dict) and isinstance(choices[0].get("text"), str):
            return choices[0]["text"]
    return ""


def _clean_utterance(text, target_name):
    text = text.strip()
    # masters sometimes return JSON {"utterance": "...", "end": ...}
    if text.startswith("{"):
        try:
            obj = json.loads(text[: text.rfind("}") + 1])
            if isinstance(obj, dict):
                for k in ("utterance", "answer", "content", "text"):
                    if isinstance(obj.get(k), str):
                        text = obj[k].strip()
                        break
        except Exception:
            pass
    # strip a leading "Name:" prefix and wrapping quotes
    text = re.sub(r"^\s*[\w一-鿿 .]{1,30}[:：]\s*", "", text, count=1)
    text = text.strip().strip('"').strip("“”").strip()
    if len(text) > _MAX_UTT_CHARS:
        text = text[:_MAX_UTT_CHARS].rstrip() + "…"
    return text


def _call_master(host_id, prompt, conversation_id):
    if requests is None:
        raise RuntimeError("requests not available")
    url = openmind_base_url.rstrip("/") + openmind_chat_path.format(host=host_id)
    headers = {
        "Authorization": f"Bearer {openmind_api_key}",
        "Content-Type": "application/json",
    }
    payload = {"text": prompt, "conversation_id": conversation_id, "stream": False}
    resp = requests.post(url, headers=headers, json=payload, timeout=openmind_timeout)
    resp.raise_for_status()
    # try JSON first; if the endpoint streams SSE, concatenate data: lines
    ctype = resp.headers.get("content-type", "")
    if "application/json" in ctype:
        return _extract_text(resp.json())
    if "text/event-stream" in ctype or resp.text.lstrip().startswith("data:"):
        return _concat_sse(resp.text)
    # last resort: try json, else raw text
    try:
        return _extract_text(resp.json())
    except Exception:
        return resp.text


def _concat_sse(raw):
    out = []
    for line in raw.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        chunk = line[len("data:"):].strip()
        if chunk in ("", "[DONE]"):
            continue
        try:
            obj = json.loads(chunk)
            piece = _extract_text(obj)
            if piece:
                out.append(piece)
                continue
        except Exception:
            pass
        out.append(chunk)
    return "".join(out)


def generate_utterance(speaker, target, location, retrieved_str, convo_str, curr_context):
    """Ask the speaker's master for its next line.

    Returns (utterance:str, end:bool), or None on any failure so the caller can
    fall back to the original GPT path.
    """
    host_id = _host_for(speaker.scratch.name)
    if not (openmind_enabled and host_id):
        return None
    prompt = _build_prompt(speaker, target, location, retrieved_str, convo_str, curr_context)
    conv_id = _conversation_id(speaker.scratch.name, target.scratch.name,
                               speaker.scratch.curr_time)
    try:
        raw = _call_master(host_id, prompt, conv_id)
    except Exception as e:
        print(f"[OpenMindAdapter] master call failed for {speaker.scratch.name}: {e} "
              f"-> fallback to GPT")
        return None
    utt = _clean_utterance(raw or "", target.scratch.name)
    if not utt:
        return None
    end = _looks_like_farewell(utt)
    print(f"[OpenMindAdapter] {speaker.scratch.name} (host={host_id}) -> {utt!r} end={end}")
    return utt, end
