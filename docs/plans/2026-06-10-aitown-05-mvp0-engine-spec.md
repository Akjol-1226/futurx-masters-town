# AI Town 05：MVP0 引擎决策路由 + OpenMindAdapter 实现 Spec

> 作者：引擎接入专项  
> 日期：2026-06-12  
> 版本：v0.1  
> 前置文档：aitown-01（引擎集成方案）  
> 定位：可直接编码的函数级规格，不再讲概念

---

## 一、决策路由表（函数级，全量）

以下 33 个 `run_gpt_prompt_*` 函数逐一分档。

**档位定义**：
- **小模型**：保留 OpenAI 兼容小模型（如 gpt-3.5-turbo / 本地 ollama），结构化输出稳定，不走大师
- **大师 API**：调 OpenMind `/complete`，自由文本生成，体现角色知识和人设
- **翻译层**：先调大师拿自由文本，再用小模型或规则把自由文本锚定到地图可落地的结构化值

| # | 函数名 | 档位 | 理由 | 输出格式风险 |
|---|--------|------|------|------------|
| 1 | `wake_up_hour` | 小模型 | 纯数字（整数小时），高度结构化，无人设价值 | 低：整数，失败 fallback=8 |
| 2 | `daily_plan` | **大师 API** | 日计划体现角色专业背景和生活方式，是最高价值认知之一；计划内容是自由文本字符串列表，格式宽松 | 中：需解析为字符串列表；提示大师用编号列表格式 |
| 3 | `generate_hourly_schedule` | **大师 API** | 细化每小时安排，仍属于人设驱动内容；输出单条活动描述字符串 | 低：单行字符串，失败 fallback=idle |
| 4 | `task_decomp` | 小模型 | 把一个动作拆成子任务+时长列表，纯机械分解，格式严格（`[[task, min], ...]`），不需要知识 | 高：列表格式，必须小模型保证结构化 |
| 5 | `action_sector` | **翻译层** | 角色"想去哪"体现人设，但最终必须是地图存在的 sector 名；先问大师意图，再用小模型从 maze 合法列表中选最近匹配 | 高：必须是合法字符串，映射失败则 fallback 到常用 sector |
| 6 | `action_arena` | 小模型 | 在已确定 sector 内选 arena，纯空间决策，无人设价值 | 中：列表选一，失败 fallback=first arena |
| 7 | `action_game_object` | 小模型 | 选交互物件，结构化约束，无人设价值 | 中：列表选一，失败 fallback=first object |
| 8 | `pronunciatio` | 小模型 | 生成 emoji 表情符号（≤3个），纯符号映射，不需要知识 | 低：emoji 字符串，失败 fallback=💭 |
| 9 | `event_triple` | 小模型 | 生成 (subject, verb, object) 三元组，结构化 NLP 任务，不需要人设知识 | 高：固定 tuple 格式，必须小模型 |
| 10 | `act_obj_desc` | 小模型 | 描述物件当前状态（如"电脑正在运行"），无人设价值 | 低：短字符串，失败 fallback=is being used |
| 11 | `act_obj_event_triple` | 小模型 | 物件状态三元组，同 event_triple，结构化 | 高：同 9 |
| 12 | `new_decomp_schedule` | 小模型 | 在日程中插入新活动并重新分配时长，纯数学/时间分配，结构化 | 高：`[[action, min], ...]` 格式 |
| 13 | `decide_to_talk` | **大师 API** | "要不要主动搭话"是人设核心——外向/内向、当前情绪、对目标的态度；大师回复 yes/no 加理由，取首词 | 中：取 yes/no；失败 fallback=no（保守） |
| 14 | `decide_to_react` | 小模型 | 选反应类型（1/2/3 枚举），结构化选择，无需深层知识 | 低：单字符，失败 fallback="1" |
| 15 | `create_conversation` | **大师 API** | 生成完整多轮对话内容，大师核心场景，体现专业知识和人设；返回 `[[speaker, utterance], ...]` | 中：格式可解析；提示大师用"A: ...\nB: ..."格式，后处理解析 |
| 16 | `summarize_conversation` | 小模型 | 对话摘要，纯压缩任务，无需人设知识 | 低：字符串，失败 fallback=空摘要 |
| 17 | `extract_keywords` | 小模型 | 关键词提取，NLP 基础任务 | 低：集合，失败 fallback=空集 |
| 18 | `keyword_to_thoughts` | **大师 API** | 把关键词转为 persona 内心想法，直接体现人设世界观 | 低：自由文本字符串，天然适合大师 |
| 19 | `convo_to_thoughts` | **大师 API** | 对话后 persona 产生的想法，人设驱动 | 低：自由文本 |
| 20 | `event_poignancy` | 小模型 | 给事件打重要性分（1-10），数字输出，不需人设知识 | 低：整数，失败 fallback=5 |
| 21 | `thought_poignancy` | 小模型 | 同上，给想法打分 | 低：整数，失败 fallback=5 |
| 22 | `chat_poignancy` | 小模型 | 给对话打重要性分 | 低：整数，失败 fallback=5 |
| 23 | `focal_pt` | 小模型 | 从记忆中识别焦点话题，NLP 摘要任务 | 低：字符串列表 |
| 24 | `insight_and_guidance` | **大师 API** | 从记忆焦点生成高阶洞察，是大师知识图谱最能发挥的场景；返回 dict（洞察→证据索引） | 中：dict 格式；提示大师用"1. 洞察 [证据编号]"格式后处理 |
| 25 | `agent_chat_summarize_ideas` | 小模型 | 对话前准备期：摘要自己的想法，辅助任务 | 低：字符串 |
| 26 | `agent_chat_summarize_relationship` | 小模型 | 摘要两人关系，辅助任务 | 低：字符串 |
| 27 | `agent_chat` | **大师 API** | 多轮 agent-agent 对话的主生成函数，最重要的大师场景 | 中：同 15 |
| 28 | `summarize_ideas` | 小模型 | 综合陈述回答问题，辅助任务，不需专业知识 | 低：字符串 |
| 29 | `generate_next_convo_line` | **大师 API** | 生成单句对话台词，最细粒度的大师台词输出；输入包含对话历史 | 低：单行字符串，天然适合 |
| 30 | `generate_whisper_inner_thought` | **大师 API** | persona 内心独白，人设最深层表达 | 低：自由文本 |
| 31 | `planning_thought_on_convo` | **大师 API** | 对话后的计划性思考（"下次要...""应该..."），体现角色主动性 | 低：自由文本 |
| 32 | `memo_on_convo` | 小模型 | 对话后生成记忆便签，辅助存储任务 | 低：字符串 |
| 33 | `summarize_chat_relationship` *(若存在)* | 小模型 | 同 26 | 低 |

### 路由汇总

| 档位 | 函数数量 | 函数列表（简称） |
|------|---------|----------------|
| 大师 API | **10 个** | daily_plan, hourly_schedule, decide_to_talk, create_conversation, agent_chat, generate_next_convo_line, keyword_to_thoughts, convo_to_thoughts, insight_and_guidance, whisper_inner_thought, planning_thought_on_convo |
| 小模型 | **18 个** | wake_up_hour, task_decomp, action_arena, action_game_object, pronunciatio, event_triple, act_obj_desc, act_obj_event_triple, new_decomp_schedule, decide_to_react, summarize_conversation, extract_keywords, event/thought/chat_poignancy, focal_pt, agent_chat_summarize_*, summarize_ideas, memo_on_convo |
| 翻译层 | **1 个** | action_sector（大师出意图 → 小模型映射到合法地图名） |

> **注**：翻译层函数实际发起两次 LLM 调用：1次大师（意图） + 1次小模型（落地），总调用次数略增，但 sector 决策质量提升。

---

## 二、OpenMindAdapter 实现 Spec（伪代码级）

### 2.1 文件位置

新建文件：`reverie/backend_server/openmind_adapter.py`  
不改任何已有文件（先完成本文件），再最小化改 `gpt_structure.py`。

### 2.2 完整类定义（伪代码+注释）

```python
# reverie/backend_server/openmind_adapter.py

import requests
import uuid
import json
import re
from typing import Optional

# ─────────────────────────────────────────────
# Persona → Host 映射表（MVP0 手填）
# host_id 从 OpenMind Admin 后台获取
# ─────────────────────────────────────────────
PERSONA_HOST_MAP: dict[str, str] = {
    "Isabella Rodriguez": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",  # 填真实 host_id
    "Maria Lopez":        "yyyyyyyy-yyyy-yyyy-yyyy-yyyyyyyyyyyy",
    "Klaus Mueller":      "zzzzzzzz-zzzz-zzzz-zzzz-zzzzzzzzzzzz",
}

OPENMIND_BASE_URL = "http://<master-host>:<port>"
OPENMIND_API_KEY  = "sk-xxxxx"  # 从 utils.py 或环境变量读取

# conversation_id 策略（见 2.4 节）：
#   - 每个 persona 有一个"独白专用 conv_id"：town_solo_{persona_name}_{date}
#   - 每对 agent 有一个"对话专用 conv_id"：town_chat_{sorted(A,B)}_{date}
# date 用 YYYYMMDD，每天隔离，不跨天累积上下文（减少 token 消耗）

def make_solo_conv_id(persona_name: str, date_str: str) -> str:
    """独白/规划/内心想法的 conv_id，每天重置"""
    safe_name = persona_name.replace(" ", "_")
    return f"town_solo_{safe_name}_{date_str}"

def make_chat_conv_id(persona_a: str, persona_b: str, date_str: str) -> str:
    """两个 agent 对话的 conv_id，同一对每天用同一个"""
    names = sorted([persona_a.replace(" ", "_"), persona_b.replace(" ", "_")])
    return f"town_chat_{'_'.join(names)}_{date_str}"


class OpenMindAdapter:
    """
    单个 persona 的大师 API 适配器。
    每个 Persona 对象持有一个 adapter 实例。
    """

    def __init__(
        self,
        persona_name: str,
        host_id: str,
        api_key: str = OPENMIND_API_KEY,
        base_url: str = OPENMIND_BASE_URL,
        timeout: int = 30,
    ):
        self.persona_name = persona_name
        self.host_id = host_id
        self.api_key = api_key
        self.base_url = base_url
        self.timeout = timeout

    # ─────────────────────────────────────────────
    # 核心调用方法
    # ─────────────────────────────────────────────

    def complete(
        self,
        text: str,
        conversation_id: str,
        scratch_context: Optional[dict] = None,
    ) -> str:
        """
        调用 OpenMind /complete（非流式 JSON）。

        【为什么用 /complete 而非 SSE /stream】
        Stanford tick 是同步循环，主循环调 persona.move() 必须等返回值才能继续。
        SSE 需要流式消费，额外引入 asyncio 或 thread，在 MVP0 阶段不值得。
        /complete 同步阻塞，简单直接，符合当前架构。
        延迟可接受：单次 2-10s，对话触发频率低（约 10-20 次/游戏日），主循环 sleep 可放长。

        Args:
            text: 发给大师的完整 prompt（已注入 scratch_context）
            conversation_id: 见 2.4 节策略
            scratch_context: Scratch 状态快照，若非 None 则拼入 text 前缀

        Returns:
            大师回复的纯文本字符串；失败时返回空字符串
        """
        if scratch_context:
            text = self._inject_scratch_prefix(text, scratch_context) + "\n\n" + text

        payload = {
            "text": text,
            "conversation_id": conversation_id,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        try:
            resp = requests.post(
                f"{self.base_url}/v1/chat/{self.host_id}/complete",
                headers=headers,
                json=payload,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            # OpenMind /complete 响应字段：{"response": "...", ...}
            return data.get("response", "").strip()
        except requests.exceptions.Timeout:
            print(f"[OpenMindAdapter] timeout for {self.persona_name}, conv={conversation_id}")
            return ""
        except Exception as e:
            print(f"[OpenMindAdapter] error: {e}")
            return ""

    # ─────────────────────────────────────────────
    # Scratch 状态注入
    # ─────────────────────────────────────────────

    def _inject_scratch_prefix(self, original_text: str, scratch: dict) -> str:
        """
        把当前 Scratch 状态拼成 context 前缀，注入到发给大师的 text 开头。

        解决"双认知割裂"问题：大师知道自己"此刻在哪、在干什么、在和谁说话"。

        scratch 字段说明（调用方从 persona.scratch 读取）：
          - curr_tile: (row, col) 当前地图坐标
          - curr_sector: str  当前所在 sector 名
          - curr_arena: str   当前所在 arena 名
          - curr_action: str  当前正在做的动作描述
          - curr_time: str    当前游戏内时间，如 "2023-02-13 14:30:00"
          - chatting_with: str | None  正在和谁对话（对话场景）
          - daily_req: list[str]  今日计划摘要（前3条）
        """
        lines = [
            "[当前情景（小镇仿真引擎注入，你的身份背景保持不变）]",
            f"时间：{scratch.get('curr_time', '未知')}",
            f"位置：{scratch.get('curr_sector', '')} - {scratch.get('curr_arena', '')}",
            f"当前动作：{scratch.get('curr_action', '无')}",
        ]
        if scratch.get("chatting_with"):
            lines.append(f"正在与之交谈：{scratch['chatting_with']}")
        if scratch.get("daily_req"):
            plan_preview = "；".join(scratch["daily_req"][:3])
            lines.append(f"今日计划摘要：{plan_preview}")
        lines.append("[以下是系统问题]")
        return "\n".join(lines)

    # ─────────────────────────────────────────────
    # Fail-safe：解析大师自由文本 → 结构化
    # ─────────────────────────────────────────────

    @staticmethod
    def parse_daily_plan(raw: str) -> list[str]:
        """
        把大师返回的日计划自由文本解析为字符串列表。
        支持：编号列表（1. / 1、）、短横线列表（- / •）、换行分割。
        失败时返回 ["idle"] 保守 fallback。
        """
        lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
        result = []
        for line in lines:
            # 去掉编号前缀
            clean = re.sub(r"^(\d+[\.、]|\-|\•|\*)\s*", "", line)
            if clean:
                result.append(clean)
        return result if result else ["idle"]

    @staticmethod
    def parse_yes_no(raw: str, default: str = "no") -> str:
        """
        从大师自由文本中提取 yes/no 决策。
        取第一个单词，不区分大小写。
        """
        first_word = raw.strip().split()[0].lower() if raw.strip() else default
        if first_word in ("yes", "是", "对", "会", "要"):
            return "yes"
        return "no"

    @staticmethod
    def parse_conversation(raw: str, persona_a: str, persona_b: str) -> list[list[str]]:
        """
        解析大师返回的对话文本为 [[speaker, utterance], ...] 格式。

        期望格式（提示大师时要求）：
            Isabella: 你好，今天过得怎么样？
            Maria: 还不错，刚从图书馆回来。

        失败时返回 [[persona_a, raw]] 作为单条 fallback。
        """
        result = []
        pattern = re.compile(r"^([^:：]+)[：:]\s*(.+)$")
        for line in raw.strip().splitlines():
            m = pattern.match(line.strip())
            if m:
                speaker = m.group(1).strip()
                utt = m.group(2).strip()
                result.append([speaker, utt])
        return result if len(result) >= 2 else [[persona_a, raw]]

    @staticmethod
    def parse_insight_and_guidance(raw: str) -> dict[str, list[int]]:
        """
        解析大师返回的洞察文本为 {洞察: [证据索引, ...]} 格式。

        期望格式（提示大师时要求）：
            1. 人们在压力大时更倾向于寻求社交支持。[1, 3]
            2. 早起有助于提高工作效率。[2]

        失败时返回 {raw: []} 单条 fallback。
        """
        result = {}
        pattern = re.compile(r"^\d+\.\s*(.+?)\s*\[([^\]]*)\]")
        for line in raw.strip().splitlines():
            m = pattern.match(line.strip())
            if m:
                insight = m.group(1).strip()
                indices_str = m.group(2)
                indices = [int(x.strip()) for x in indices_str.split(",") if x.strip().isdigit()]
                result[insight] = indices
        return result if result else {raw.strip(): []}


# ─────────────────────────────────────────────
# 工厂函数：按 persona 名字创建 adapter
# 返回 None 表示该 persona 无大师映射（走原 OpenAI）
# ─────────────────────────────────────────────
def get_adapter_for_persona(persona_name: str) -> Optional[OpenMindAdapter]:
    host_id = PERSONA_HOST_MAP.get(persona_name)
    if not host_id:
        return None
    return OpenMindAdapter(
        persona_name=persona_name,
        host_id=host_id,
        api_key=OPENMIND_API_KEY,
        base_url=OPENMIND_BASE_URL,
    )
```

### 2.3 gpt_structure.py 改动（最小 hack）

在 `gpt_structure.py` 顶部加导入，在 `ChatGPT_safe_generate_response` 入口加路由逻辑：

```python
# 新增导入（gpt_structure.py 顶部）
from openmind_adapter import OpenMindAdapter, get_adapter_for_persona

# 修改签名（加 openmind_adapter 和 conversation_id 参数，默认 None 保持向后兼容）
def ChatGPT_safe_generate_response(
    prompt,
    example_output,
    special_instruction,
    repeat=3,
    fail_safe_response="error",
    func_validate=None,
    func_clean_up=None,
    verbose=False,
    openmind_adapter=None,       # ← 新增
    conversation_id=None,        # ← 新增
    scratch_context=None,        # ← 新增
):
    # ── 大师 API 路由 ─────────────────────────────
    if openmind_adapter is not None and conversation_id is not None:
        raw = openmind_adapter.complete(
            text=prompt,
            conversation_id=conversation_id,
            scratch_context=scratch_context,
        )
        if raw:
            # 尝试 validate + clean_up，失败则 fallback 到原 OpenAI 调用
            if func_validate and func_clean_up:
                try:
                    if func_validate(raw, prompt):
                        return func_clean_up(raw, prompt)
                except Exception:
                    pass
            else:
                return raw
        # raw 为空或 validate 失败 → fallback 到原 OpenAI（不 raise，静默降级）
        print(f"[OpenMindAdapter] fallback to OpenAI for prompt[:50]={prompt[:50]!r}")
    # ── 原 OpenAI 路径（不动）────────────────────
    # ... 原有代码 ...
```

### 2.4 conversation_id 策略（结论）

**推荐方案：每天一个 conv_id + 按场景区分**

| 场景 | conv_id 格式 | 示例 | 理由 |
|------|-------------|------|------|
| persona 独白/规划/内心想法 | `town_solo_{name}_{YYYYMMDD}` | `town_solo_Isabella_Rodriguez_20230213` | 每天隔离，不让多天计划混入上下文；同天的独白保持连贯性 |
| 两个 agent 对话 | `town_chat_{A}_{B}_{YYYYMMDD}` | `town_chat_Isabella_Rodriguez_Maria_Lopez_20230213` | 同一对今天内的多次相遇共享上下文，让大师记住上次说了什么；每天重置避免无限累积 |
| agent 与玩家对话 | `town_player_{playerid}_{name}_{YYYYMMDD}` | `town_player_p001_Isabella_20230213` | 每个玩家独立隔离 |

**不推荐"整场一个 conv_id"**：单个 conv_id 跨越整个仿真会话会导致大师上下文长度爆炸（OpenMind 有历史 token 上限），且日期切换后昨天的对话内容对今天毫无意义，白占 context window。

**日期同步**：`date_str` 从 `persona.scratch.curr_time` 的日期部分提取（游戏内时间，非真实时间）。

### 2.5 run_gpt_prompt.py 改动点（10 个大师函数）

每个需要大师的函数调用 `ChatGPT_safe_generate_response` 时，传入额外参数：

```python
# 示例：run_gpt_prompt_daily_plan
def run_gpt_prompt_daily_plan(persona, wake_up_hour, test_input=None, verbose=False):
    # ... 原有 prompt 构造 ...
    prompt = ...
    example_output = ...
    special_instruction = "请用编号列表格式列出今日计划，每条一行。"

    # 构造 scratch_context
    scratch_ctx = {
        "curr_time": persona.scratch.curr_time.strftime("%Y-%m-%d %H:%M:%S"),
        "curr_sector": persona.scratch.curr_sector,
        "curr_arena": persona.scratch.curr_arena,
        "curr_action": persona.scratch.act_description,
        "daily_req": [],  # daily_plan 时还没有 daily_req
    }

    adapter = getattr(persona, "openmind_adapter", None)
    conv_id = make_solo_conv_id(
        persona.scratch.name,
        persona.scratch.curr_time.strftime("%Y%m%d")
    ) if adapter else None

    return ChatGPT_safe_generate_response(
        prompt, example_output, special_instruction,
        repeat=1,  # 大师调用不重试（贵），失败直接 fallback
        fail_safe_response=["wake up and start the morning routine"],
        func_validate=lambda x, p: bool(x.strip()),
        func_clean_up=lambda x, p: OpenMindAdapter.parse_daily_plan(x),
        verbose=verbose,
        openmind_adapter=adapter,
        conversation_id=conv_id,
        scratch_context=scratch_ctx,
    )
```

其余 9 个大师函数改法类似，差异在于：
- `conv_id` 用 `make_solo_conv_id` 还是 `make_chat_conv_id`（对话类用后者）
- `func_clean_up` 用对应的 parse 函数（`parse_yes_no` / `parse_conversation` / `parse_insight_and_guidance` / 直接返回字符串）
- `fail_safe_response` 针对函数语义设置合理默认值

### 2.6 翻译层：action_sector 双调用实现

```python
def run_gpt_prompt_action_sector(action_description, persona, maze,
                                  test_input=None, verbose=False):
    # Step 1：询问大师"角色想去哪个类型的地方"（自由文本意图）
    adapter = getattr(persona, "openmind_adapter", None)
    intent = ""
    if adapter:
        intent_prompt = (
            f"你现在要{action_description}，你倾向于去哪种类型的地方？"
            f"（只需一句话描述地点类型，不需要解释）"
        )
        conv_id = make_solo_conv_id(
            persona.scratch.name,
            persona.scratch.curr_time.strftime("%Y%m%d")
        )
        intent = adapter.complete(intent_prompt, conv_id)

    # Step 2：用小模型从合法 sector 列表中选最匹配的
    # 把大师意图注入到原始 prompt 作为额外 hint
    original_prompt = ...  # 原有 prompt 构造
    if intent:
        original_prompt = f"[角色意图：{intent}]\n\n" + original_prompt

    # 走原 OpenAI 小模型路径（不传 adapter）
    return ChatGPT_safe_generate_response(
        original_prompt, example_output, special_instruction,
        func_validate=...,
        func_clean_up=...,
        verbose=verbose,
    )
```

---

## 三、未决问题（需主控拍板）

| # | 问题 | 当前默认方案 | 需要决策 |
|---|------|------------|---------|
| 1 | 大师 API 调用超时（2-10s）导致 tick 阻塞 | MVP0 同步阻塞，接受延迟；主循环 `sec_per_step` 调大到 30s | 是否 MVP0 就上 threading.Thread 异步化？如上，需改主循环写 scratch 的线程安全 |
| 2 | `daily_plan` 和 `hourly_schedule` 都走大师，同一天调用 N 次 hourly_schedule（最多 24 次） | 限制 hourly_schedule 只在大师首次规划时调一次，其余小时用小模型补全 | 是否接受 hourly_schedule 也全量走大师（成本 ×24） |
| 3 | PERSONA_HOST_MAP 里没有的 persona 走原 OpenAI | fallback 到原 gpt-3.5-turbo | 是否所有 persona 都要映射大师？没有 host 的 persona 走什么 LLM？ |
| 4 | `insight_and_guidance` 格式解析依赖大师输出格式 | system prompt 里要求大师用"1. 洞察 [证据编号]"格式 | OpenMind 当前的大师是否支持 system-level 输出格式约束？还是只能靠 user text prompt 约束？ |
| 5 | 大师 API 地址 `<master-host>:<port>` 是测试地址 | 开发期用测试地址 | MVP0 是否就用这个地址，还是需要先确认生产 host_id 再开工？ |

---

## 四、Persona 初始化改动（reverie.py，2 行）

```python
# reverie.py，persona 初始化之后加：
from openmind_adapter import get_adapter_for_persona

for persona_name, persona in personas.items():
    persona.openmind_adapter = get_adapter_for_persona(persona_name)
    # None 表示该 persona 无大师映射，完全走原 OpenAI 路径
```

`persona.py` 的 `__init__` 加一行：
```python
self.openmind_adapter = None  # 由 reverie.py 在初始化后注入
```

---

## 五、MVP0 编码优先级

1. **新建 `openmind_adapter.py`**（本文 2.2 节完整代码）— 独立文件，不改任何已有代码
2. **改 `gpt_structure.py`**（2.3 节，加 3 个参数 + 路由逻辑）— 改动 <20 行
3. **改 `persona.py`**（加 `self.openmind_adapter = None`）— 1 行
4. **改 `reverie.py`**（注入 adapter）— 2 行
5. **改 `run_gpt_prompt.py`**（10 个大师函数，逐个加参数）— 最大工作量，但每个函数改法一致，复制粘贴为主

**不在 MVP0 范围**：action_sector 翻译层（2.6 节）可在 MVP1 再加；insight_and_guidance 格式解析等边缘场景 fallback 兜底即可。
