"""
Dry-run test for town_collision — injects a fake LLM, no network.
Verifies prompt building, JSON parsing (clean / wrapped-in-prose / malformed),
trivial-chat skipping, and JSONL logging.

Run:  python3 integration/test_collision_dryrun.py
"""
import os
import sys
import json
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..", "generative_agents", "reverie", "backend_server")
sys.path.insert(0, BACKEND)

import town_collision as tc


def check(label, cond):
    print(f"  [{'OK' if cond else 'FAIL'}] {label}")
    assert cond, label


A, B = "Isabella Rodriguez", "Klaus Mueller"
convo = [
    [A, "情人节本质是个协调博弈，大家都送礼是因为怕自己不送显得冷漠。"],
    [B, "你这是把一段有具体历史脉络的习俗抽象成了支付矩阵，丢了它怎么来的。"],
    [A, "但抽象能预测行为啊，你的史料能预测明年多少人送花吗？"],
    [B, "预测不是历史学的任务，理解才是。"],
]

print("== build_report_prompt ==")
p = tc.build_report_prompt(A, B, convo)
check("prompt contains both names", A in p and B in p)
check("prompt contains convo text", "协调博弈" in p and "支付矩阵" in p)
check("prompt asks for json keys", "emergent" in p and "tension" in p)

print("== parse_report: clean json ==")
clean = json.dumps({
    "topic": "习俗该用模型还是历史脉络理解",
    f"{A}_stance": "用博弈论抽象，可预测",
    f"{B}_stance": "重历史语境，反对过度抽象",
    "emergent": "意识到预测vs理解是两种目标",
    "tension": "抽象是否丢失意义未解决",
}, ensure_ascii=False)
r = tc.parse_report(clean, A, B)
check("topic parsed", r["topic"].startswith("习俗"))
check("emergent parsed", "预测vs理解" in r["emergent"])

print("== parse_report: json wrapped in prose ==")
wrapped = "好的，这是报告：\n" + clean + "\n希望有用。"
r2 = tc.parse_report(wrapped, A, B)
check("extracts json from prose", r2["topic"].startswith("习俗"))

print("== parse_report: malformed -> fail-safe ==")
r3 = tc.parse_report("抱歉我不会输出json", A, B)
check("fail-safe topic", r3["topic"] == "(无法解析)")
check("fail-safe has expected keys", f"{A}_stance" in r3 and "tension" in r3)

print("== generate_collision_report: trivial chat skipped ==")
trivial = [[A, "嗨"], [B, "嗨"]]
got = tc.generate_collision_report(A, B, trivial, llm_fn=lambda p: clean)
check("trivial returns None", got is None)

print("== generate_collision_report: full flow + JSONL log ==")
logp = tempfile.mktemp(suffix=".jsonl")
calls = {"n": 0}
def fake_llm(prompt):
    calls["n"] += 1
    return clean
rep = tc.generate_collision_report(A, B, convo, llm_fn=fake_llm, log_path=logp)
check("llm called once", calls["n"] == 1)
check("report returned", rep is not None and rep["topic"].startswith("习俗"))
check("participants recorded", rep["_participants"] == [A, B])
with open(logp, encoding="utf-8") as f:
    logged = json.loads(f.readline())
check("jsonl logged correctly", logged["emergent"] == rep["emergent"])
os.remove(logp)

print("== llm failure -> None (no crash into tick loop) ==")
def boom(prompt):
    raise RuntimeError("api down")
check("llm exception swallowed", tc.generate_collision_report(A, B, convo, llm_fn=boom) is None)

print("\nALL COLLISION DRY-RUN CHECKS PASSED ✅")
