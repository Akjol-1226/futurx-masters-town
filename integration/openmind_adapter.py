"""
OpenMind Adapter
================
Routes the *high-value cognitive* calls of the Stanford generative-agents engine
to the OpenMind AI-master chat API, so each persona speaks from its own real
knowledge graph instead of a single GPT role-playing both sides of a chat.

Mechanical calls (pathfinding, action grounding, emoji/event-triple, embeddings,
hourly scheduling) stay on OpenAI via gpt_structure.py. See the routing table in
docs/plans/2026-06-10-aitown-05-mvp0-engine-spec.md.

API contract (verified live 2026-06-10 against <master-host>:<port>):
  POST {base}/v1/chat/{host}/stream
  headers: Authorization: Bearer {key}, Content-Type: application/json
  body:    {"user_id": "...", "conversation_id": "...", "text": "..."}
  resp:    SSE, lines  data:{"type":"answer","timestamp":..,"data":{"chunk":"..."}}
  (port 8082 is JWT-only and rejects the API key with code 20003)

Design notes
------------
* Non-streaming consumption: the engine tick is a synchronous blocking loop, so
  we read the whole SSE body then concatenate chunks (no asyncio).
* stdlib only (urllib) — no third-party dep needed.
* Graceful degradation: any failure returns None so the caller falls back to the
  original GPT path. The town keeps running even with zero masters configured.
* Dual-cognition gap: the master has no idea what it has been doing in town, so
  we inject Scratch state (time / location / current action / who it sees).
"""

import json
import re
import urllib.request
import urllib.error

# Config comes from utils.py (created from integration/utils.template.py).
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
    openmind_timeout = 60

try:
    from utils import openmind_chat_path
except Exception:
    openmind_chat_path = "/v1/chat/{host}/stream"

try:
    from utils import openmind_user_id
except Exception:
    openmind_user_id = "aitown"

_MAX_UTT_CHARS = 600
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
    """OpenMind chat response shape varies; try common shapes incl. the SSE
    chunk shape {"type":"answer","data":{"chunk":"..."}}. Returns str or ''."""
    if isinstance(data, str):
        return data
    if not isinstance(data, dict):
        return ""
    for k in ("chunk", "answer", "content", "text", "message", "reply", "output"):
        v = data.get(k)
        if isinstance(v, str) and v.strip():
            return v
    inner = data.get("data")
    if isinstance(inner, dict):
        got = _extract_text(inner)
        if got:
            return got
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        msg = choices[0].get("message") if isinstance(choices[0], dict) else None
        if isinstance(msg, dict) and isinstance(msg.get("content"), str):
            return msg["content"]
        if isinstance(choices[0], dict) and isinstance(choices[0].get("text"), str):
            return choices[0]["text"]
    return ""


def _clean_utterance(text, target_name):
    text = (text or "").strip()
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
    text = re.sub(r"^\s*[\w一-鿿 .]{1,30}[:：]\s*", "", text, count=1)
    text = text.strip().strip('"').strip("“”").strip()
    if len(text) > _MAX_UTT_CHARS:
        text = text[:_MAX_UTT_CHARS].rstrip() + "…"
    return text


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
        except Exception:
            out.append(chunk)
            continue
        piece = _extract_text(obj)
        if piece:
            out.append(piece)
    return "".join(out)


def _call_master(host_id, prompt, conversation_id):
    url = openmind_base_url.rstrip("/") + openmind_chat_path.format(host=host_id)
    payload = {
        "text": prompt,
        "conversation_id": conversation_id,
        "user_id": openmind_user_id,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", "Bearer " + openmind_api_key)
    with urllib.request.urlopen(req, timeout=openmind_timeout) as r:
        body = r.read().decode("utf-8", "replace")
        ctype = r.headers.get("content-type", "")
    if "text/event-stream" in ctype or body.lstrip().startswith("data:"):
        return _concat_sse(body)
    try:
        return _extract_text(json.loads(body))
    except Exception:
        return body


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
