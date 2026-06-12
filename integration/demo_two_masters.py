"""
Live demo: two real OpenMind masters hold a turn-by-turn conversation in a town
scene — each speaks from its OWN knowledge graph (not one GPT role-playing both).
A third, non-participating master acts as observer and writes the collision card.

This bypasses the Stanford engine + OpenAI entirely: it only needs the master API,
so it validates the project's CORE ("看大师思维碰撞") right now.

Run:  python3 integration/demo_two_masters.py
"""
import os
import sys
import types
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..", "generative_agents", "reverie", "backend_server")
sys.path.insert(0, BACKEND)

import openmind_adapter as oa
import town_collision as tc

LOCATION = "Hobbs Cafe in the Ville"
NOW = datetime.datetime(2026, 6, 10, 15, 0)

# topic that two knowledgeable masters can genuinely collide over
SEED = ("你们在 Hobbs 咖啡馆偶遇，聊起一个话题：在 AI 已经能批量生产内容的今天，"
        "普通人到底还要不要做'个人品牌'？怎么做才不被淘汰？")


def persona(name, doing):
    p = types.SimpleNamespace()
    p.scratch = types.SimpleNamespace(name=name, act_description=doing, curr_time=NOW)
    return p


A = persona("Isabella Rodriguez", "在咖啡馆喝着咖啡")   # -> AI包老师
B = persona("Maria Lopez", "在咖啡馆角落记笔记")          # -> AI王小塞
OBSERVER_HOST = "019cd34c-d8e9-756e-a1ac-b03ba1b4dbeb"    # AI子电 (非参与者，当观察者)

TURNS = 3  # round-trips (A,B) x3 = 6 utterances


def render(convo):
    return "\n".join(f"{r[0]}: {r[1]}" for r in convo)


def speak(speaker, target, convo):
    """Use the adapter's real building/calling/cleaning, but a per-speaker
    conversation id so the two masters' server-side contexts don't mix."""
    prompt = oa._build_prompt(speaker, target, LOCATION, "", render(convo), SEED)
    short = speaker.scratch.name.split()[0].lower()
    conv_id = f"town_demo_{short}_20260610"
    raw = oa._call_master(oa._host_for(speaker.scratch.name), prompt, conv_id)
    return oa._clean_utterance(raw, target.scratch.name)


def main():
    if not oa.openmind_enabled:
        print("openmind_enabled=False — 先在 utils.py 打开"); return
    print(f"场景：{LOCATION}")
    print(f"话题：{SEED}\n" + "=" * 70)
    convo = []
    for t in range(TURNS):
        for speaker, target in ((A, B), (B, A)):
            utt = speak(speaker, target, convo)
            if not utt:
                print(f"  ({speaker.scratch.name} 没出话，跳过)")
                continue
            convo.append([speaker.scratch.name, utt])
            tag = "包老师" if speaker is A else "王小塞"
            print(f"\n【{speaker.scratch.name}／{tag}】\n{utt}")
    print("\n" + "=" * 70)
    print("观察者(AI子电)生成碰撞报告卡 …\n")
    report = tc.generate_collision_report(
        A.scratch.name, B.scratch.name, convo,
        llm_fn=lambda p: oa._call_master(OBSERVER_HOST, p, "town_demo_analyst_20260610"),
    )
    if report:
        print(f"  议题   : {report.get('topic','')}")
        print(f"  {A.scratch.name} 立场: {report.get(A.scratch.name + '_stance','')}")
        print(f"  {B.scratch.name} 立场: {report.get(B.scratch.name + '_stance','')}")
        print(f"  碰撞出 : {report.get('emergent','')}")
        print(f"  未解张力: {report.get('tension','')}")


if __name__ == "__main__":
    main()
