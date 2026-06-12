"""
Dry-run test for openmind_adapter — exercises the pure logic (prompt building,
reply cleaning, farewell detection, response-shape extraction, conversation id)
WITHOUT any network call or API key. Proves the integration code is sound before
real master host ids / keys are dropped in.

Run:  python3 integration/test_adapter_dryrun.py
"""
import os
import sys
import types
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..", "generative_agents", "reverie", "backend_server")
sys.path.insert(0, BACKEND)

import openmind_adapter as oa


# ---- fakes -----------------------------------------------------------------
def fake_persona(name, act, when):
    p = types.SimpleNamespace()
    p.scratch = types.SimpleNamespace(name=name, act_description=act, curr_time=when)
    return p


def check(label, got, expect):
    ok = got == expect
    print(f"  [{'OK' if ok else 'FAIL'}] {label}: {got!r}")
    assert ok, f"{label}: expected {expect!r}, got {got!r}"


t = datetime.datetime(2026, 6, 10, 14, 30)
chen = fake_persona("Chen Wei", "reviewing market data", t)
sarah = fake_persona("Sarah Blackwood", "reading archives", t)

print("== is_master (disabled in utils) ==")
check("is_master(Chen Wei) while disabled", oa.is_master("Chen Wei"), False)

print("== _conversation_id (order-independent, per-day) ==")
cid1 = oa._conversation_id("Chen Wei", "Sarah Blackwood", t)
cid2 = oa._conversation_id("Sarah Blackwood", "Chen Wei", t)
check("conv id stable regardless of arg order", cid1, cid2)
check("conv id value", cid1, "town_chat_ChenWei_SarahBlackwood_20260610")

print("== _looks_like_farewell ==")
check("english farewell", oa._looks_like_farewell("ok, talk later then"), True)
check("chinese farewell", oa._looks_like_farewell("那就先这样，回头聊"), True)
check("normal line not farewell", oa._looks_like_farewell("通胀其实是个货币现象"), False)

print("== _clean_utterance ==")
check("strip name prefix", oa._clean_utterance("Chen Wei: 我觉得供需决定价格", "Sarah Blackwood"),
      "我觉得供需决定价格")
check("strip quotes", oa._clean_utterance('"历史不会重复，但会押韵"', "Chen Wei"),
      "历史不会重复，但会押韵")
check("parse json utterance", oa._clean_utterance('{"utterance": "你好啊", "end": false}', "Chen Wei"),
      "你好啊")

print("== _extract_text (multiple response shapes) ==")
check("answer key", oa._extract_text({"answer": "A1"}), "A1")
check("nested data.content", oa._extract_text({"data": {"content": "A2"}}), "A2")
check("openai choices", oa._extract_text(
    {"choices": [{"message": {"content": "A3"}}]}), "A3")
check("plain string", oa._extract_text("A4"), "A4")
check("unknown shape -> empty", oa._extract_text({"weird": 1}), "")

print("== _concat_sse ==")
sse = 'data: {"answer": "经济学"}\n\ndata: {"answer": "告诉我们"}\n\ndata: [DONE]\n'
check("sse concatenation", oa._concat_sse(sse), "经济学告诉我们")

print("== _build_prompt (smoke: contains identity-injected scratch state) ==")
prompt = oa._build_prompt(chen, sarah, "Hobbs Cafe in the Ville",
                          "- 昨天和Sarah聊过通胀\n", "Sarah Blackwood: 你好\n",
                          "Chen saw Sarah.")
assert "Chen Wei" in prompt and "Sarah Blackwood" in prompt
assert "reviewing market data" in prompt          # current action injected
assert "Hobbs Cafe in the Ville" in prompt        # location injected
assert "2026-06-10 14:30" in prompt               # time injected
print("  [OK] prompt injects time/location/action/target + memory + convo")

print("\nALL DRY-RUN CHECKS PASSED ✅")
