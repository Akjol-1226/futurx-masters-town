# AI 大师小镇（OpenMind × 斯坦福生成式智能体）

把公司的 **OpenMind AI 大师**（每个背后是真实知识图谱 + RAG 的 LLM agent）搬进
**斯坦福生成式智能体小镇**（[joonspk-research/generative_agents](https://github.com/joonspk-research/generative_agents)，Smallville），
让它们在一个带前端的 2D 虚拟小镇里自主活动。

这是一个**探索性项目**，独立于 OpenMind 主仓库，避免污染。

## 快速开始（本地部署）

需要 macOS/Linux + conda + python 3.9。自备：① 网关（或 OpenAI）key ② 大师 API key + 3 个 host_id。

```bash
# 1. 复现斯坦福引擎 + 接入层（clone 引擎、装 adapter/补丁/persona、生成 utils.py 与 .env）
bash integration/setup.sh

# 2. 建环境 + 装依赖
conda create -y -n aitown python=3.9
conda run -n aitown pip install "openai==0.28.1" "numpy==1.25.2" selenium \
    "Django==2.2" "django-cors-headers==2.5.3" "dj-database-url==0.5.0" "django-storages==1.9.1"

# 3. 填配置：编辑 generative_agents/reverie/backend_server/.env
#    （setup.sh 已从 integration/.env.example 生成，填 GATEWAY_API_KEY、MASTER_API_KEY、HOST_*）

# 4. 体检（应全绿）
conda run -n aitown python integration/preflight.py

# 5. 启动：两个终端 + 浏览器（详见 RUNBOOK.md）
bash run_frontend.sh   # 前端 :8001 → 浏览器开 http://localhost:8001/simulator_home
bash run_backend.sh    # 后端 → fork base_the_ville_masters → 看到镇子后输 run 1
```

> 只想先看"大师思维碰撞"（零环境）：`python3 integration/demo_two_masters.py`

## 想要什么

- 把真大师（经济学教授 / 历史学家 / 诗人……）放进小镇，看它们会做什么
- 世界尽量真实、开放：有货币、有资源、有动机驱动，让大师**发挥聪明才智**而不是过家家
- 用户能**围观**、能**当上帝干预**、能**扮演大师**，并看到**不同大师思维碰撞**出什么
- 先小而短地"玩一下，体验感觉"，验证火花，再谈规模

## 核心设计裁决

**LLM 调用分两类，别一刀切**（这是最容易踩空的坑——若全交给便宜小模型，会得到一镇"会寒暄但脑子是小模型"的大师，最想看的思维博弈不会发生）：

- **机械活**（寻路、把意图锚定到地图格子、感知摘要、emoji/三元组等结构化输出）→ 保留 Stanford 原版的便宜小模型
- **高价值认知**（每日计划、要不要反应及怎么反应、对话、经济决策）→ 路由到**大师 chat API**
- 大师产出**自由文本决策** → 再用便宜小模型**翻译**成地图能落地的动作（沿用 Stanford 锚定动作的老办法，兜住 parse 风险）

**架构选混合方案 C**：复用 Stanford 引擎（地图/寻路/认知循环/前端全白嫖），大师只接管高价值认知节点。

**两套记忆分层不合并**：大师知识图谱 = 语义记忆（我是谁/我懂什么，不变）；小镇经历 = 情景记忆（新流水账，独立 Weaviate 存储）。

## 分阶段 MVP

| 阶段 | 做什么 | 交付的"感觉" |
|------|--------|------------|
| **MVP-0** 先活起来 | Stanford 镇原样跑起来，3 个 persona 换成真大师，对话+决策路由到大师 API，跑"模拟一天"看回放 | 看三个有真知识的大师走动、相遇、聊出有料的东西 |
| **MVP-1** 加经济 | 上 3 个经济原语（Token + Energy + Knowledge Asset），经济状态注入决策 prompt | 大师为资源做真决策，不再过家家 |
| **MVP-2** 你能下场 | 干预工具（空投事件 / 强制会面）+ 碰撞报告卡 | 你做行动 → 看涟漪 → 看思维碰撞结果 |
| 之后 | 情景记忆桥接、反思回流 MindRule（必须 opt-in + 沙盒，否则污染用户人设） | 大师能长期"活着" |

**成本现实**：每 tick × 每大师都是 LLM 调用（斯坦福 25 agent 跑两天烧几千刀）。第一版必须小而短：3-4 大师、跑一个模拟下午/一天、限时事件制，不要 7×24 常驻。

## 文档索引

设计文档在 `docs/plans/`，由 4 个并行 subagent 各从一个角度产出、主控综合：

1. [`aitown-01-engine-integration`](docs/plans/2026-06-10-aitown-01-engine-integration.md) — 引擎接入：怎么把 Stanford 的脑子换成大师 API，v0 最小改动
2. [`aitown-02-world-rules-economy`](docs/plans/2026-06-10-aitown-02-world-rules-economy.md) — 开放世界规则与经济系统（6 原语 + 5 维 needs）
3. [`aitown-03-memory-cognition`](docs/plans/2026-06-10-aitown-03-memory-cognition.md) — 记忆与认知桥接（语义/情景分层 + 反思回流安全设计）
4. [`aitown-04-player-interaction`](docs/plans/2026-06-10-aitown-04-player-interaction.md) — 玩家交互（围观/干预/扮演 + 思维碰撞可视化）

## 当前进度

> 详细进度与最近变更见 [`docs/plans/2026-07-01-aitown-07-progress.md`](docs/plans/2026-07-01-aitown-07-progress.md)。

**设计阶段** ✅ 四角度方案 + 综合 + 决策路由裁决 + MVP 分阶段（见 `docs/plans/`）。

**MVP-0 阶段** ✅ 已构建、逻辑自测通过、并经 ai-gateway **全链路实测跑通**：
- ✅ `openmind_adapter.py` —— 对话台词路由到大师 API
- ✅ `converse.py` 补丁 —— `generate_one_utterance` 逐句轮流、各调各大师
- ✅ 3 大师 persona，已改**中文本名**（包季鸣 / 周卫江 / 王小塞），fork `base_the_ville_masters`
- ✅ 引擎机械层经 ai-gateway 跑通；机械层模型 = `deepseek-v4-flash`（`extra_body` 关思维链）
- ✅ 已探针验证：大师能**具身决策**、prompt 端**可控输出格式**、两位大师同一情境决策明显不同

**下一阶段** ⏳ 把决策认知交给大师（**大师整体决策 + 引擎容错落地**，见进度文档）；之后 MVP-1 经济、MVP-2 玩家干预。
