# AI Town 01：世界引擎与 OpenMind 接入方案

> 作者：世界引擎专项调研  
> 日期：2026-06-10  
> 版本：v0.1 草稿  
> 关联文档：aitown-02（世界规则）、aitown-03（记忆认知）、aitown-04（玩家交互）

---

## 一、Stanford Generative Agents 现状调研

### 1.1 仓库结构

```
joonspk-research/generative_agents/
├── reverie/
│   └── backend_server/
│       ├── reverie.py              # 主仿真循环 + CLI
│       ├── maze.py                 # 2D 地图（Tiled CSV 加载）
│       ├── path_finder.py          # A* 寻路
│       ├── global_methods.py       # 工具函数
│       └── persona/
│           ├── persona.py          # Agent 主类，move() 入口
│           ├── cognitive_modules/
│           │   ├── perceive.py     # 感知：扫描视野内 tile 事件
│           │   ├── retrieve.py     # 检索：从 associative_memory 拉相关事件/想法
│           │   ├── plan.py         # 规划：长期日计划 + 短期动作决策
│           │   ├── reflect.py      # 反思：定期从记忆生成高阶洞察
│           │   ├── execute.py      # 执行：将动作映射到地图坐标
│           │   └── converse.py     # 对话：两个 agent 的多轮对话
│           ├── memory_structures/
│           │   ├── associative_memory.py   # 记忆流（事件/想法/对话节点）
│           │   ├── spatial_memory.py       # 环境树（world→sector→arena→object）
│           │   └── scratch.py             # 短期状态（当前动作、日程、社交缓冲）
│           └── prompt_template/
│               ├── gpt_structure.py        # ★ LLM 调用唯一入口
│               └── run_gpt_prompt.py       # 所有 prompt 函数（30+ 个）
└── environment/
    └── frontend_server/             # Django + Phaser 可视化
        ├── manage.py
        ├── storage/                 # 仿真快照（JSON 文件）
        ├── compressed_storage/      # 可回放 demo
        └── templates/              # HTML + Phaser 渲染页
```

### 1.2 前端（Django + Phaser）工作机制

- Django 在 `localhost:8000` 提供 HTTP 接口，Phaser 在浏览器渲染 2D 地图
- **两个服务器必须同时运行**：`environment/frontend_server/`（Django）+ `reverie/backend_server/reverie.py`（仿真引擎）
- 通信协议是**文件轮询**，不是 WebSocket：
  - 后端每 tick 写 `movement/{step}.json`（各 agent 坐标 + 当前动作描述）
  - 前端每 tick 读这个文件，驱动 Phaser sprite 移动
  - 前端把玩家/环境变化写 `environment/{step}.json`，后端下一 tick 读取
- 回放：访问 `localhost:8000/replay/<sim-name>/<step>`，从 `compressed_storage` 读预存快照逐帧播放

### 1.3 仿真主循环（reverie.py `start_server`）

```
每个 tick：
1. 读 environment/{step}.json → 更新 maze tile 上的 agent 位置
2. 对每个 persona 调用 persona.move(maze, personas, tile, time)
   → perceive → retrieve → plan → execute → 返回 (行, 列, 动作描述)
3. 写 movement/{step}.json → 前端消费
4. step++，curr_time += sec_per_step
```

`sec_per_step` 默认 10 秒（1 tick = 游戏内 10 秒）。

### 1.4 GPT 调用集中入口

**`gpt_structure.py`** 是唯一调 LLM 的文件，三个核心函数：

```python
# 现代 ChatCompletion（默认 gpt-3.5-turbo）
def ChatGPT_safe_generate_response(prompt, example_output, special_instruction,
                                    repeat=3, fail_safe_response="error",
                                    func_validate=None, func_clean_up=None,
                                    verbose=False)

# GPT-4 版本（同结构）
def GPT4_safe_generate_response(...)

# 嵌入向量
def get_embedding(text, model="text-embedding-ada-002")
```

每个认知模块调用的是 `run_gpt_prompt.py` 里 30+ 个 wrapper，最终都汇聚到上面三个函数。

**替换 LLM 只需改 `gpt_structure.py` 这一个文件。**

### 1.5 记忆数据结构

| 结构 | 位置 | 内容 |
|------|------|------|
| `AssociativeMemory` | `memory_structures/associative_memory.py` | 记忆流：事件/想法/对话节点，含 embedding、poignancy、关键词索引 |
| `SpatialMemory` | `memory_structures/spatial_memory.py` | 已知地图树：world→sector→arena→object |
| `Scratch` | `memory_structures/scratch.py` | 短期状态：姓名/性格、当前动作、日程表、对话缓冲、寻路路径 |
| `Maze` | `maze.py` | 全局地图：2D tile 矩阵，每个 tile 有层级地址 + events set |

### 1.6 运行成本量级

- 原论文 25 agent × 2 游戏日仿真：消耗 ~2500 万 tokens，花费约 $2000
- 折合：约 $2.5/agent/游戏小时，约 1000 tokens/agent/tick
- 使用 GPT-3.5-turbo；GPT-4 成本 ×20
- **对话（converse.py）** 最贵：每次 agent 间对话触发 5–8 个 LLM 调用

### 1.7 社区换 LLM 现状

检索了所有活跃 fork，现状：
- **没有成熟的"一键换 LLM"fork**。drudilorenzo fork（124★）仅加了 Azure 支持 + 成本监控，核心调用未改
- `Crows12138/generative_agents_local_llm_with_godot`：换了 Godot 引擎 + 用 WebSocket 接 gpt4all 本地模型，但整体架构改动较大，不能直接复用
- 换 LLM 的正确路径：**只改 `gpt_structure.py`**，把 `openai.ChatCompletion.create` 换成 OpenAI 兼容格式的 HTTP 调用，工作量约 1–2 天

---

## 二、OpenMind 大师侧特性

| 特性 | 说明 |
|------|------|
| chat API | `POST /v1/chat/{hostId}/stream`（SSE）或 `/complete`（JSON）|
| 鉴权 | API Key（port 8081）|
| 上下文隔离 | 按 `conversation_id` 分组，uuid v4=迁移，v7=原生 |
| 知识底座 | Neo4j 知识图谱 + Weaviate RAG，回复 grounded |
| 当前能力 | 被动问答 agent，无主动规划能力 |
| 认知组件 | 无感知/规划/反思循环，只有一次 chat → response |

---

## 三、核心架构抉择：A/B/C 选哪个

### 选项定义

**方案 A（人格神谕）**：小镇引擎跑全套 Stanford 认知循环，大师只在"该说话时"被问一次"这个人设会怎么回应"。

**方案 B（大师当大脑）**：完全用大师 chat API 替代 Stanford 认知，感知 → 大师 → 动作，小镇只做物理/渲染。

**方案 C（混合）**：小镇管情景记忆 + 短期规划 + 物理（Stanford 的 Scratch/AssociativeMemory），大师管人设一致性 + 专业知识 + 高阶决策。

### 决策：选方案 C（混合），以 A 为 v0 起点

**理由：**

1. **方案 B 的致命问题**：大师是被动问答 agent，没有日计划/动作序列/位置感知能力。把感知 dump 给大师，大师返回自由文本"我想去咖啡馆"，小镇无法解析为 tile 坐标 + 动作类型。需要大量 prompt 工程让大师输出结构化 JSON，且每 tick 都要 chat API 一次，成本爆炸（原本 Stanford 一个 agent 一个 tick ≈1000 tokens，换成我们的 API 是 1 次完整 chat 对话）。

2. **方案 A 的问题**：Stanford 认知循环用自己生成的"人设描述"作为输入，和大师知识图谱完全割裂。大师的专业知识（RAG grounded）永远发挥不了作用，只是偶尔被问一下"台词"。

3. **方案 C 的优势**：
   - Stanford 引擎负责机械部分（感知、日程、寻路、动作映射），这部分用结构化 prompt 做效果好且成本低
   - 大师负责"这个角色此刻的真实思考/对话内容"——这正是大师 RAG+知识图谱最擅长的
   - 与 aitown-03（记忆分层设计）天然兼容：小镇情景记忆用独立 Weaviate，大师管语义知识

4. **v0 先用方案 A 起步**：方案 C 需要清晰的接口设计，v0 阶段先用方案 A（大师只出现在 converse.py 的对话中）验证整个跑通链路，然后迭代到 C。

### 两套认知系统分工（方案 C 最终态）

```
┌──────────────────────────────────────────────────────┐
│             Stanford 认知循环（本地 Python）           │
│  perceive → retrieve(本地记忆) → plan(日程/动作选择)  │
│  → execute(坐标映射) → converse(触发时机判断)         │
│                                                      │
│  只处理：空间感知、日程生成、动作类型、对话触发判断    │
│  使用：轻量 LLM 或规则（不用大师 API）               │
└──────────────────┬───────────────────────────────────┘
                   │ 触发：需要生成实质性"说了什么/想了什么"
                   ▼
┌──────────────────────────────────────────────────────┐
│             OpenMind 大师 Chat API                    │
│                                                      │
│  输入：当前情景 context（在哪、和谁、发生了什么）      │
│  输出：大师 grounded 回复（引用知识图谱）              │
│                                                      │
│  只处理：对话内容生成、高阶洞察、专业知识输出         │
└──────────────────────────────────────────────────────┘
```

---

## 四、技术接入路径

### 4.1 LLM 替换方案（最小改动）

**目标**：只改 `gpt_structure.py`，不碰其他文件。

OpenMind 大师 API 不是标准 OpenAI Chat 格式，需要一个适配层：

```
Stanford 引擎 → gpt_structure.py（改造后）
                    ├─ 低频认知调用（规划/反思/判断）→ 轻量 LLM（可用 OpenAI 兼容格式）
                    └─ 对话内容生成 → OpenMind Adapter → 大师 chat API
```

**OpenMind Adapter 接口**：
```python
class OpenMindAdapter:
    def __init__(self, host_id: str, api_key: str, base_url: str):
        self.host_id = host_id
        self.conversation_id = str(uuid.uuid4())  # 每个 agent 一个独立 conv_id

    def chat(self, context_prompt: str) -> str:
        """
        把 Stanford prompt 转成 OpenMind chat 请求
        POST /v1/chat/{host_id}/complete
        Body: { text: context_prompt, conversation_id: self.conversation_id }
        返回: response_text
        """
```

### 4.2 conversation_id 策略

| 场景 | conversation_id 分配 |
|------|---------------------|
| agent 内部独白（plan/reflect） | 每个 agent 一个固定 conv_id（对应一个持续会话） |
| agent-agent 对话 | 每次对话生成新 conv_id（对话结束 conv_id 废弃） |
| agent 与玩家交互 | 每个玩家-agent 对新建 conv_id |

**注意**：大师知识图谱记忆 vs. Stanford 记忆流是两套隔离的系统。小镇情景记忆（去过哪、见过谁）存在 Stanford AssociativeMemory；大师专业知识存在 Neo4j + Weaviate。conv_id 只追踪对话上下文，不替代 Stanford 的记忆流。

### 4.3 tick 节奏与成本控制

Stanford 原版：每 tick 全量触发所有认知模块，成本极高。

**降本策略**：
- **规划类调用**（plan/reflect）：不用大师 API，用规则或轻量 LLM。每 N tick 才触发一次反思（原版是每 150 个 poignancy 积累触发）
- **大师 API 只在对话时调用**：agent-agent 对话、agent-玩家对话，其他时间 Stanford 引擎自主运转
- **嵌入向量**：大师知识图谱有自己的语义检索，小镇情景记忆的 embedding 可以用本地模型（不调 OpenAI）

**成本估算（v0 单 agent）**：
- 1 游戏日 ≈ 144 tick（10 min/tick × 144 = 24h 游戏时间）
- 大师 API 调用：约 10–20 次/天（只有真实对话触发）
- 规划/感知：用轻量 LLM 或规则，约 200–500 tokens/tick × 144 = ~72k tokens/天
- 成本：轻量 LLM 部分 <$0.5/天；大师 API 调用 ≈ 20 次 × 大师成本

---

## 五、v0 Hello-World 里程碑

**目标**：1 个 OpenMind 大师 agent 在 Smallville 地图上走动，并在遇到另一个 agent 时用大师 API 生成对话内容。

### 5.1 需要动的文件（最小 hack）

**文件 1：`reverie/backend_server/persona/prompt_template/gpt_structure.py`**

这是唯一需要大改的文件。

改动：
1. 在文件顶部加 `OpenMindAdapter` 类（见 4.1 节）
2. 新增函数 `OpenMind_chat_request(prompt: str, adapter: OpenMindAdapter) -> str`
3. `ChatGPT_safe_generate_response` 内部：检测是否传入 adapter，是则路由到 OpenMind，否则走原始 OpenAI

```python
# 在 gpt_structure.py 新增
import requests, uuid

class OpenMindAdapter:
    def __init__(self, host_id, api_key, base_url="http://<master-host>:<port>"):
        self.host_id = host_id
        self.api_key = api_key
        self.base_url = base_url
        self.conversation_id = str(uuid.uuid4())

    def complete(self, text: str) -> str:
        resp = requests.post(
            f"{self.base_url}/v1/chat/{self.host_id}/complete",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"text": text, "conversation_id": self.conversation_id},
            timeout=30
        )
        return resp.json().get("response", "")
```

**文件 2：`reverie/backend_server/utils.py`（新建，原本放 API key）**

加入：
```python
OPENAI_API_KEY = "..."
OPENMIND_API_KEY = "..."
OPENMIND_BASE_URL = "http://<master-host>:<port>"
# 大师映射：persona name → host_id
PERSONA_HOST_MAP = {
    "Isabella Rodriguez": "your-host-id-here",
}
```

**文件 3：`reverie/backend_server/persona/cognitive_modules/converse.py`**

改动 `agent_chat_v2` 函数尾部：
```python
# 在生成每轮 utterance 时，如果该 persona 有 OpenMind adapter，路由到大师 API
def generate_utterance_via_openmind(persona, context_prompt, adapter):
    return adapter.complete(context_prompt)
```

仅改 converse.py 中的 utterance 生成部分，不动 `plan.py`、`reflect.py`、`perceive.py`。

**文件 4：`reverie/backend_server/persona/persona.py`**

在 `Persona` 类 `__init__` 中增加：
```python
self.openmind_adapter = None  # 默认为 None，走原 OpenAI 路径
```

在 `reverie.py` 初始化 persona 后，按 `PERSONA_HOST_MAP` 赋值 adapter。

### 5.2 v0 不需要改的部分

- `maze.py`、`path_finder.py`：不动（寻路逻辑完全保留）
- `perceive.py`、`retrieve.py`、`plan.py`、`reflect.py`、`execute.py`：不动（认知循环全部保留，用原 OpenAI 调用）
- Django frontend：不动（文件轮询协议不变）
- Phaser 渲染：不动

### 5.3 v0 验证步骤

1. 启动 Django 前端：`cd environment/frontend_server && python manage.py runserver`
2. 启动仿真：`cd reverie/backend_server && python reverie.py`，基础模拟 fork from `base_the_ville_isabella_maria_klaus`
3. `run 10`：跑 10 个 tick，观察 Isabella 移动
4. 两个 agent 位置靠近时，`converse.py` 触发对话，观察 OpenMind 大师 API 是否被调用并返回对话内容
5. 在浏览器查看对话气泡是否显示大师回复

---

## 六、主要技术风险

### 风险 1：双认知系统上下文割裂

**问题**：Stanford 认知循环用 AssociativeMemory（本地文件）作为大师"脑子"，大师 API 用 conv_id 隔离的对话历史作为上下文。两套记忆不互通——大师不知道 agent 今天去了哪里，Stanford 引擎不知道大师和用户之前聊了什么。

**影响**：大师对话内容和 agent 的行为序列可能矛盾（大师说"我想去图书馆"但 Stanford 计划他在健身房）。

**缓解**：每次调大师 API 前，将 Scratch 的当前状态（位置、当前动作、对话对象）拼入 prompt context，作为 system 层注入。这是 prompt 工程问题，不是架构问题，v0 阶段够用。

### 风险 2：conversation_id 语义错位

**问题**：大师 API 的 conv_id 设计是人类用户长期对话上下文。小镇里 agent 每次遇到不同 agent 都可能生成新 conv_id，同一大师的"记忆"在多个 conv_id 里碎片化，且 OpenMind 的历史上限限制了长期记忆。

**影响**：大师"记不住"上次和同一 agent 说了什么（除非用同一 conv_id），但 Stanford 的 AssociativeMemory 里有记录。

**缓解**：agent-agent 固定对 conv_id（同一对大师 A+B 总用同一 conv_id），或在每次调用时把上次对话摘要注入 prompt。长期方案：aitown-03 记忆桥接设计负责解决。

### 风险 3：tick 节奏与 API 延迟不匹配

**问题**：Stanford 原版每 tick sleep 很短（约 1–2 秒），大师 chat API 响应时间约 2–10 秒（有 RAG 检索）。对话触发时，主循环会阻塞等待大师 API 返回，导致所有 agent 都卡住。

**影响**：多 agent 仿真时，一个 agent 的对话卡住整个 tick 循环。

**缓解**：
- v0 单 agent 可接受同步阻塞
- v1 改成异步：对话请求起 thread，tick 继续推进，对话结果在下一 tick 或 N tick 后写入

### 风险 4：Stanford prompt 格式与大师 API 语义不兼容

**问题**：Stanford 的 prompt 是结构化约束输出（如"从以下列表选一个：[选项A, B, C]"），大师 API 的回复是自由文本，RAG grounded，可能不遵守格式约束。

**影响**：`gpt_structure.py` 的 `func_validate` + `func_clean_up` 回调可能无法解析大师回复，触发 `fail_safe_response`，agent 退化为默认行为。

**缓解**：
- v0 只用大师 API 替换 **对话内容生成**（自由文本场景），不替换规划/判断类调用
- 规划/判断保留用 OpenAI 格式的小模型（结构化输出稳定）
- 长期：为大师 API 加 system prompt 约束输出格式（利用 OpenMind 的 tool_invocation_strategy）

---

## 七、与其他子系统的接口约定

### 与 aitown-03（记忆认知）的接口

本方案预留的接口：
- `AssociativeMemory` 中的 `embedding` 字段：v0 仍用 OpenAI embedding；aitown-03 可以替换为独立 Weaviate 实例
- `Scratch.curr_action` 和 `curr_tile`：每次调大师 API 前注入，aitown-03 设计的记忆桥接层可以读取这个字段同步到大师侧

### 与 aitown-02（世界规则经济）的接口

- `Maze` 的 tile events 系统是最小状态后果的挂载点：世界规则触发后写 tile event，perceive.py 自然感知
- 大师 API 调用时可附带当前 Token/Energy 值（Scratch 扩展字段），让大师的回复受经济状态约束

---

## 八、参考资料

- [joonspk-research/generative_agents](https://github.com/joonspk-research/generative_agents)
- [drudilorenzo/generative_agents fork（最活跃，Azure + 成本控制）](https://github.com/drudilorenzo/generative_agents)
- [Crows12138/generative_agents_local_llm_with_godot（本地 LLM 替换参考）](https://github.com/Crows12138/generative_agents_local_llm_with_godot)
- [Affordable Generative Agents 论文（降成本方案）](https://arxiv.org/abs/2402.02053)
- [Lyfe Agents（低成本实时社交互动方案）](https://arxiv.org/abs/2310.02172)
- OpenMind 大师 chat API：`<master-host>:<port>/v1/chat/{hostId}/complete`
