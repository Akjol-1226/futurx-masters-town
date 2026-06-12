# Stanford 生成式智能体小镇 MVP0 Runbook

> 基于 [joonspk-research/generative_agents](https://github.com/joonspk-research/generative_agents)，记录从零跑起来的完整步骤 + 3个大师 persona 配置。

---

## 1. 环境搭建

### 1.1 Python 版本

官方测试版本：**Python 3.9.12**。建议用 pyenv 或 conda 隔离环境。

```bash
# 用 conda（推荐）
conda create -n genagents python=3.9.12
conda activate genagents

# 或 pyenv
pyenv install 3.9.12
pyenv local 3.9.12
python -m venv .venv && source .venv/bin/activate
```

### 1.2 克隆仓库

```bash
git clone https://github.com/joonspk-research/generative_agents.git
cd generative_agents
```

### 1.3 安装依赖

仓库有两套 requirements，分别装：

```bash
# 前端（Django）
pip install -r environment/frontend_server/requirements.txt

# 后端（reverie）——如有独立 requirements.txt
# 主要包：openai==0.28.x（旧版！）、tiktoken、numpy、pandas
pip install openai==0.28.1 tiktoken numpy pandas
```

**重要**：原始代码使用 `openai.ChatCompletion.create()`（旧版 API，0.x），**不兼容** openai>=1.0。必须固定 `openai==0.28.1`。

```bash
pip install "openai==0.28.1"
```

### 1.4 配置 utils.py

在 `reverie/backend_server/` 目录下**手动创建** `utils.py`（此文件不在仓库中，不可提交）：

```python
# reverie/backend_server/utils.py

openai_api_key = "sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"
key_owner = "your-name"

# 路径变量（相对于 reverie/backend_server/ 运行时的路径）
maze_assets_loc = "../../environment/frontend_server/static_dirs/assets"
env_matrix = f"{maze_assets_loc}/the_ville/matrix"
env_visuals = f"{maze_assets_loc}/the_ville/visuals"

fs_storage = "../../environment/frontend_server/storage"
fs_temp_storage = "../../environment/frontend_server/temp_storage"

collision_block_id = "32125"
debug = True
```

**注意**：如果使用国内代理或 LiteLLM，可以在此处将 `openai.api_base` 也一并设置（见第 9 节踩坑）。

---

## 2. 启动前端（Django）

```bash
cd environment/frontend_server
python manage.py runserver
```

- 启动后访问 http://localhost:8000/ 验证
- **保持此终端窗口开启**，不要关闭

---

## 3. 启动后端（Reverie）

**新开一个终端窗口**：

```bash
cd reverie/backend_server
python reverie.py
```

程序会依次提示：

```
Enter the name of the forked simulation: base_the_ville_isabella_maria_klaus
Enter the name of the new simulation: my-test-sim-01
```

- **fork simulation**：选 `base_the_ville_isabella_maria_klaus`（3人版，最轻量）
- **new simulation name**：自定义，不能与已有目录重名

---

## 4. 启动模拟（交互命令）

后端启动后进入交互命令行：

```
Enter option: 
```

| 命令 | 作用 |
|------|------|
| `run 10` | 运行 10 步（每步 = 10 秒游戏时间，约消耗数十次 LLM 调用） |
| `run 360` | 运行 1 小时游戏时间（谨慎，费用高） |
| `save` | 保存当前状态 |
| `fin` / `finish` | 保存并退出 |
| `exit` | 不保存直接退出（删除该模拟目录） |
| `print persona schedule Klaus Mueller` | 打印单个 agent 的日程 |
| `print all persona schedule` | 打印所有 agent 日程 |
| `print current time` | 显示当前游戏时间和步数 |
| `call -- analysis Klaus Mueller` | 进入与指定 agent 的无状态对话 |

### 在浏览器中观察

前端跑起来之后，访问：

```
http://localhost:8000/simulator_home
```

模拟运行中会实时看到 agent 在地图上移动。也可以回放：

```
http://localhost:8000/replay/my-test-sim-01/0
```

---

## 5. Persona 文件结构说明

每个 persona 存放在：

```
environment/frontend_server/storage/<sim_name>/personas/<Persona Name>/
└── bootstrap_memory/
    ├── scratch.json            # 当前状态 + 人物设定
    ├── spatial_memory.json     # 空间地图知识（世界树）
    └── associative_memory/
        ├── nodes.json          # 记忆节点（事件/想法/对话）
        ├── embeddings.json     # 各记忆的向量（key→embedding list）
        └── kw_strength.json    # 关键词权重累计
```

### 5.1 scratch.json 字段说明

```json
{
  "vision_r": 8,              // 感知半径（格子数），决定能"看到"多远
  "att_bandwidth": 8,         // 注意力带宽，同时能关注几件事
  "retention": 8,             // 记忆保留强度（影响遗忘速度）
  "curr_time": null,          // 运行时填入当前游戏时间
  "curr_tile": null,          // 运行时填入当前格子坐标
  "daily_plan_req": "...",    // 关键！每日例行计划（自然语言，LLM 用此生成日程）
  "name": "Isabella Rodriguez",
  "first_name": "Isabella",
  "last_name": "Rodriguez",
  "age": 34,
  "innate": "friendly, outgoing, hospitable",  // 天生性格（逗号分隔形容词）
  "learned": "Isabella is a cafe owner...",    // 后天习得的身份背景
  "currently": "Isabella is planning a Valentine's Day party...", // 当前关注事项/进行中的事
  "lifestyle": "Goes to bed around 11pm, wakes at 6am.",  // 作息习惯
  "living_area": "the Ville:Isabella Rodriguez's apartment:main room", // 冒号分隔的空间路径

  // 记忆权重参数（一般不用改）
  "concept_forget": 100,       // 遗忘阈值
  "daily_reflection_time": 180,// 每天反思触发时间（秒）
  "daily_reflection_size": 5,  // 每次反思生成几条新想法
  "overlap_reflect_th": 4,
  "kw_strg_event_reflect_th": 10,
  "kw_strg_thought_reflect_th": 9,
  "recency_w": 1,              // 最近性权重
  "relevance_w": 1,            // 相关性权重
  "importance_w": 1,           // 重要性权重
  "recency_decay": 0.995,      // 遗忘衰减率（越小遗忘越快）

  // 运行时状态（bootstrap时全为null/empty）
  "act_address": null,
  "act_start_time": null,
  "act_duration": null,
  "act_description": null,
  "act_event": ["PersonaName", null, null],
  "chatting_with": null,
  "chat": null,
  "chatting_with_buffer": {},
  "chatting_end_time": null,
  "planned_path": [],
  "f_daily_schedule": [],
  "f_daily_schedule_hourly_org": [],
  "daily_req": []
}
```

**最重要的4个字段**（直接决定 agent 行为）：
- `daily_plan_req`：每日固定程序，自然语言，越具体越好
- `innate`：性格标签，LLM 的 few-shot prompt 会引用
- `currently`：当前关注的事，驱动跨 agent 传播（Isabella 告诉别人开派对）
- `living_area`：早晚在哪里，必须与 spatial_memory 路径完全匹配

---

## 6. spatial_memory.json 最简初始环境树

格式：`世界 → 建筑 → 房间 → [家具/设施列表]`

```json
{
  "the Ville": {
    "Hobbs Cafe": {
      "cafe": [
        "behind the cafe counter",
        "cafe customer seating",
        "cooking area",
        "kitchen sink",
        "refrigerator",
        "piano"
      ]
    },
    "Isabella Rodriguez's apartment": {
      "main room": [
        "bed",
        "desk",
        "refrigerator",
        "closet",
        "shelf"
      ]
    },
    "Johnson Park": {
      "park": [
        "park garden"
      ]
    },
    "Dorm for Oak Hill College": {
      "common room": [
        "common room sofa",
        "pool table",
        "common room table"
      ],
      "garden": [
        "dorm garden"
      ]
    }
  }
}
```

**规则**：
- `living_area` 路径必须在此树中存在（`the Ville:建筑:房间`）
- 叶子节点（设施列表）决定 agent 可以"使用"什么物品
- 自定义 persona 时，先在此处加入他的居住地，再在 scratch.json 里引用

---

## 7. 三个大师 Persona 配置（scratch.json 模板）

### 7.1 经济学教授 — Professor Chen Wei

```json
{
  "vision_r": 8,
  "att_bandwidth": 8,
  "retention": 8,
  "curr_time": null,
  "curr_tile": null,
  "daily_plan_req": "Chen Wei wakes up at 7am, has breakfast at home, and arrives at his office in the Dorm for Oak Hill College by 9am. He works on research and writes papers until noon, then has lunch. In the afternoon he holds office hours from 2pm to 5pm. He exercises in the park at 6pm, then returns home for dinner and reads until 11pm when he goes to sleep.",
  "name": "Chen Wei",
  "first_name": "Chen",
  "last_name": "Wei",
  "age": 52,
  "innate": "analytical, methodical, curious, patient",
  "learned": "Chen Wei is an economics professor at Oak Hill College specializing in behavioral economics and game theory. He has published over 40 papers and is known for explaining complex economic concepts with real-world examples. He mentors graduate students and enjoys discussing the intersection of psychology and market behavior.",
  "currently": "Chen Wei is preparing a lecture on market failure and externalities for next week. He is also reviewing a graduate student's dissertation chapter on mechanism design.",
  "lifestyle": "Chen Wei wakes up at 7am and goes to sleep around 11pm. He drinks green tea in the morning and takes a 30-minute walk in the park every evening.",
  "living_area": "the Ville:Dorm for Oak Hill College:faculty office",
  "concept_forget": 100,
  "daily_reflection_time": 180,
  "daily_reflection_size": 5,
  "overlap_reflect_th": 4,
  "kw_strg_event_reflect_th": 10,
  "kw_strg_thought_reflect_th": 9,
  "recency_w": 1,
  "relevance_w": 1,
  "importance_w": 1,
  "recency_decay": 0.995,
  "importance_trigger_max": 150,
  "importance_trigger_curr": 150,
  "importance_ele_n": 0,
  "thought_count": 5,
  "daily_req": [],
  "f_daily_schedule": [],
  "f_daily_schedule_hourly_org": [],
  "act_address": null,
  "act_start_time": null,
  "act_duration": null,
  "act_description": null,
  "act_pronunciatio": null,
  "act_event": ["Chen Wei", null, null],
  "act_obj_description": null,
  "act_obj_pronunciatio": null,
  "act_obj_event": [null, null, null],
  "chatting_with": null,
  "chat": null,
  "chatting_with_buffer": {},
  "chatting_end_time": null,
  "act_path_set": false,
  "planned_path": []
}
```

**对应 spatial_memory.json 补充**：需在 `Dorm for Oak Hill College` 下增加 `faculty office` 房间和设施。

---

### 7.2 历史学家 — Dr. Sarah Blackwood

```json
{
  "vision_r": 8,
  "att_bandwidth": 8,
  "retention": 8,
  "curr_time": null,
  "curr_tile": null,
  "daily_plan_req": "Sarah Blackwood wakes up at 6am and reads historical documents for two hours. She walks to Hobbs Cafe for coffee at 8am and works on her manuscript until noon. After lunch she visits the library in Dorm for Oak Hill College to research primary sources. She returns home by 6pm, cooks dinner, and spends the evening writing until 10:30pm when she goes to sleep.",
  "name": "Sarah Blackwood",
  "first_name": "Sarah",
  "last_name": "Blackwood",
  "age": 45,
  "innate": "meticulous, thoughtful, introverted, passionate",
  "learned": "Sarah Blackwood is a historian specializing in 19th-century East Asian trade history. She is currently writing a book about the Silk Road's transformation during the industrial age. She values primary sources over secondary interpretations and is known for her meticulous archival research. She teaches two seminars at Oak Hill College.",
  "currently": "Sarah Blackwood is in the final stages of writing Chapter 7 of her book about trade routes between China and Europe in the 1850s. She is particularly excited about newly discovered merchant letters she found in the college archive last week.",
  "lifestyle": "Sarah Blackwood wakes up at 6am and goes to sleep around 10:30pm. She drinks black coffee every morning at Hobbs Cafe and takes detailed research notes by hand in a leather notebook.",
  "living_area": "the Ville:Sarah Blackwood's apartment:main room",
  "concept_forget": 100,
  "daily_reflection_time": 180,
  "daily_reflection_size": 5,
  "overlap_reflect_th": 4,
  "kw_strg_event_reflect_th": 10,
  "kw_strg_thought_reflect_th": 9,
  "recency_w": 1,
  "relevance_w": 1,
  "importance_w": 1,
  "recency_decay": 0.995,
  "importance_trigger_max": 150,
  "importance_trigger_curr": 150,
  "importance_ele_n": 0,
  "thought_count": 5,
  "daily_req": [],
  "f_daily_schedule": [],
  "f_daily_schedule_hourly_org": [],
  "act_address": null,
  "act_start_time": null,
  "act_duration": null,
  "act_description": null,
  "act_pronunciatio": null,
  "act_event": ["Sarah Blackwood", null, null],
  "act_obj_description": null,
  "act_obj_pronunciatio": null,
  "act_obj_event": [null, null, null],
  "chatting_with": null,
  "chat": null,
  "chatting_with_buffer": {},
  "chatting_end_time": null,
  "act_path_set": false,
  "planned_path": []
}
```

---

### 7.3 诗人 — Marcus Rivera

```json
{
  "vision_r": 8,
  "att_bandwidth": 8,
  "retention": 8,
  "curr_time": null,
  "curr_tile": null,
  "daily_plan_req": "Marcus Rivera sleeps until 9am. He spends the morning in Johnson Park observing nature and writing in his notebook. He visits Hobbs Cafe around 11am for breakfast and conversation. In the afternoon he works on his poetry collection at home. On most evenings he performs at The Rose and Crown Pub from 7pm to 9pm, then returns home to write until midnight.",
  "name": "Marcus Rivera",
  "first_name": "Marcus",
  "last_name": "Rivera",
  "age": 31,
  "innate": "creative, empathetic, spontaneous, observant",
  "learned": "Marcus Rivera is a poet and spoken word artist who has published two collections of poetry. He draws inspiration from urban life, nature, and human connection. He performs regularly at local venues and teaches a creative writing workshop for teenagers on weekends. He is deeply interested in the power of language to document history and emotions.",
  "currently": "Marcus Rivera is working on a new collection of poems about memory and place. He recently had a poem accepted by a literary journal and is excited to share the news. He is also preparing a new set of spoken word pieces for his Friday night performance at The Rose and Crown Pub.",
  "lifestyle": "Marcus Rivera sleeps until 9am and stays up until midnight or later. He spends time outdoors every morning for inspiration, drinks coffee slowly, and always carries a notebook to capture fleeting thoughts.",
  "living_area": "the Ville:Marcus Rivera's apartment:main room",
  "concept_forget": 100,
  "daily_reflection_time": 180,
  "daily_reflection_size": 5,
  "overlap_reflect_th": 4,
  "kw_strg_event_reflect_th": 10,
  "kw_strg_thought_reflect_th": 9,
  "recency_w": 1,
  "relevance_w": 1,
  "importance_w": 1,
  "recency_decay": 0.995,
  "importance_trigger_max": 150,
  "importance_trigger_curr": 150,
  "importance_ele_n": 0,
  "thought_count": 5,
  "daily_req": [],
  "f_daily_schedule": [],
  "f_daily_schedule_hourly_org": [],
  "act_address": null,
  "act_start_time": null,
  "act_duration": null,
  "act_description": null,
  "act_pronunciatio": null,
  "act_event": ["Marcus Rivera", null, null],
  "act_obj_description": null,
  "act_obj_pronunciatio": null,
  "act_obj_event": [null, null, null],
  "chatting_with": null,
  "chat": null,
  "chatting_with_buffer": {},
  "chatting_end_time": null,
  "act_path_set": false,
  "planned_path": []
}
```

---

## 8. 新增 Persona 的完整步骤

1. 在 `reverie/meta.json` 的 `persona_names` 数组里加入新名字
2. 在 `personas/<Persona Name>/bootstrap_memory/` 下创建三个文件：
   - `scratch.json`（用上面模板填写）
   - `spatial_memory.json`（从已有 persona 复制，确保 `living_area` 路径存在）
   - `associative_memory/` 目录 + 三个空文件：
     ```bash
     mkdir -p "personas/Chen Wei/bootstrap_memory/associative_memory"
     echo "{}" > "personas/Chen Wei/bootstrap_memory/associative_memory/nodes.json"
     echo "{}" > "personas/Chen Wei/bootstrap_memory/associative_memory/embeddings.json"
     echo '{"kw_strength_event": {}, "kw_strength_thought": {}}' > \
       "personas/Chen Wei/bootstrap_memory/associative_memory/kw_strength.json"
     ```
3. 在 `spatial_memory.json` 的世界树中加入该 persona 的居住建筑和房间

---

## 9. 与 OpenMind Adapter 的绑定点

当 generative_agents 作为"大师行为引擎"与 OpenMind 集成时，需要一个映射表将 persona 名字对应到 OpenMind 的 host_id：

```python
# adapter/persona_host_map.py
PERSONA_HOST_MAP = {
    "Chen Wei":       "host_uuid_economics_professor",
    "Sarah Blackwood": "host_uuid_historian",
    "Marcus Rivera":  "host_uuid_poet",
}
```

**关键绑定点**（按集成方式分）：

| 绑定位置 | 作用 | 建议方案 |
|---------|------|---------|
| `gpt_structure.py` 的 LLM 调用 | 替换 OpenAI 为 OpenMind 的对话接口 | 在此拦截，将 prompt 转发到 `/v1/chat/{hostId}/stream` |
| `scratch.json → currently` | persona 的当前关注事项 | 每次 OpenMind 训练完成后，更新此字段以反映新知识 |
| `reverie/meta.json → persona_names` | 决定哪些 agent 参与模拟 | 新增大师时同步维护此列表 |
| agent 对话输出（`chat` 字段） | persona 之间的对话内容 | 可提取为训练素材回传 OpenMind |
| `associative_memory/nodes.json` | 记忆事件 | 可将 OpenMind 的知识检索结果注入为历史记忆节点 |

---

## 10. Base Map 选型建议

| 选项 | Persona 数 | 适用场景 |
|------|-----------|---------|
| `base_the_ville_isabella_maria_klaus` | 3人 | **推荐**：MVP0 验证，LLM 调用量最小，成本可控 |
| `base_the_ville_n25` | 25人 | 压力测试、涌现行为研究，费用高 10x 以上 |

**结论**：先用 3 人版 `base_the_ville_isabella_maria_klein` 验证整体流程，API 成本约 $0.5~2/小时（取决于模型）。25人版留到机制稳定后再上。

---

## 11. 最可能踩的坑（TOP 9）

### 坑 1：openai 版本不兼容（最高频）

原始代码调用 `openai.ChatCompletion.create()`，这是 **openai<1.0** 的旧 API。安装最新版 openai 后直接报 `AttributeError: module 'openai' has no attribute 'ChatCompletion'`。

**解决**：
```bash
pip install "openai==0.28.1"
```
如果想用新版 API 或本地模型，需要修改 `reverie/backend_server/gpt_structure.py` 里所有 `openai.ChatCompletion.create()` 调用。

---

### 坑 2：utils.py 路径写错导致各种 FileNotFoundError

utils.py 里的路径是相对于**运行目录**（即 `reverie/backend_server/`）的相对路径。如果从项目根目录运行 `python reverie/backend_server/reverie.py`，所有路径会失效。

**解决**：始终 `cd reverie/backend_server && python reverie.py`。

---

### 坑 3：living_area 路径与 spatial_memory 不匹配

`scratch.json` 里的 `living_area` 值（格式：`世界:建筑:房间`）必须在 `spatial_memory.json` 的树形结构中**完全匹配**。大小写、空格都不能差一个字符，否则 persona 找不到起始位置，运行时报 KeyError。

**解决**：先写 spatial_memory，再从中复制路径到 scratch.json 的 living_area。

---

### 坑 4：persona 目录名必须与 persona_names 完全一致

`meta.json` 里的 `persona_names` 数组中的名字，必须与 `personas/` 目录下的子目录名完全一致（含空格和大小写）。例如 `"Chen Wei"` 对应目录名就是 `Chen Wei`（有空格）。

**解决**：建目录时用引号：`mkdir "Chen Wei"`。

---

### 坑 5：Rate Limit 导致模拟挂起

当 OpenAI API 达到每小时速率限制时，整个模拟会**静默挂起**（不报错、不退出），只有超时才会报错。25人模拟 1 小时可能触发数百次调用。

**解决**：
- 先用 `run 10` 小步运行，确认流程通了再跑大步
- 每隔几十步手动 `save`
- 配置 retry 逻辑或换高配额 API key

---

### 坑 6：associative_memory 目录必须存在且格式正确

新建 persona 时，`associative_memory/` 目录下的三个文件不能为空文件，必须是有效 JSON：
- `nodes.json`：`{}`
- `embeddings.json`：`{}`
- `kw_strength.json`：`{"kw_strength_event": {}, "kw_strength_thought": {}}`

否则加载时 `json.load()` 报 `JSONDecodeError`。

---

### 坑 7：Django 和 Reverie 的通信依赖文件系统

两个进程通过共享文件（`curr_sim_code.json`、`curr_step.json` 等）同步状态，不是 socket/HTTP。如果 storage 路径配置错误，前端地图根本不会动，但后端也不会报错。

**解决**：在浏览器 http://localhost:8000/simulator_home 看到地图后，先确认 persona 头像出现了再跑 `run`。

---

### 坑 8：gensim 在新版 Python 上安装失败

官方 requirements 里的 gensim 版本比较老，在 Python 3.10+ 上编译会失败。

**解决**：严格使用 Python 3.9.x，或将 gensim 升级到最新版并测试兼容性。

---

### 坑 9：用国内代理时需要在 utils.py 显式设置 api_base

如果通过 LiteLLM、Azure 或国内中转接口使用 Claude/其他模型替代 OpenAI，需要在 utils.py 或 `gpt_structure.py` 头部加：

```python
import openai
openai.api_base = "http://your-litellm-gateway/v1"
openai.api_key = "your-key"
```

旧版 openai 库（0.28.x）通过模块级变量配置，不是通过 client 实例，容易忘记。

---

## 附录：reverie/meta.json 结构

```json
{
  "fork_sim_code": "base_the_ville_isabella_maria_klaus",
  "sim_code": "my-test-sim-01",
  "start_date": "February 13, 2023",
  "curr_time": "February 13, 2023, 00:00:00",
  "sec_per_step": 10,
  "maze_name": "the_ville",
  "persona_names": [
    "Isabella Rodriguez",
    "Maria Lopez",
    "Klaus Mueller"
  ],
  "step": 0
}
```

自定义模拟时，将 `persona_names` 替换为自己的大师名字列表，并确保每个名字都有对应的 `personas/<name>/bootstrap_memory/` 目录。
