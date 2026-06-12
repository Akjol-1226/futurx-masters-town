# AI Town Memory & Cognition Bridge
# OpenMind 大师 × 斯坦福小镇：记忆与认知桥接设计

**日期**：2026-06-10  
**模块**：AI Town 系列 — 03 记忆认知层  
**状态**：设计草案 v1

---

## 一、两层记忆模型

### 核心原则：不合并，分层访问

```
┌─────────────────────────────────────────────────────┐
│                 运行时 Prompt 拼接                    │
└──────────────────┬──────────────────────────────────┘
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
┌───────────────┐     ┌───────────────────────────────┐
│  语义记忆层   │     │         情景记忆层              │
│  (OpenMind)  │     │  (town-memory, 本文设计)        │
│               │     │                               │
│ • 知识图谱    │     │ • 小镇 observation             │
│ • MindRule   │     │ • 小镇 reflection              │
│ • 人设规则   │     │ • 小镇 plan                    │
│ • 专业知识   │     │ • 对话片段摘要                 │
│               │     │                               │
│  不随小镇     │     │  随小镇经历 append-only         │
│  经历变化     │     │  Memory Stream                 │
└───────────────┘     └───────────────────────────────┘
         │                         │
         │ RAG 召回                │ recency+importance
         │ (Weaviate)              │ +relevance 检索
         └──────────┬──────────────┘
                    ▼
         统一 Prompt Context（见 §3）
```

**语义记忆**：大师的"人"——他是谁、懂什么、信什么。由 OpenMind 维护，不随小镇日常活动自动改变。  
**情景记忆**：大师的"经历"——在小镇里看见了什么、聊了什么、今天计划做什么。独立存储，完全由 town-memory 维护。

---

## 二、情景记忆存哪

**推荐：小镇侧独立 town-memory 存储，不塞进 OpenMind**

### 理由

| 项目 | 塞进 OpenMind | 独立 town-memory |
|------|--------------|-----------------|
| conversation_id 隔离 | 需要为每个小镇实例新建 conv | 自然隔离，无冲突 |
| Memory Stream 的时间戳/重要性字段 | OpenMind 没有这个结构 | 原生支持 |
| 情景记忆增长速度（append-only） | 会污染知识图谱 | 独立管理，可 TTL 清理 |
| 多大师并存隔离 | 需要额外命名空间 | 每大师一个 namespace，天然隔离 |
| 回滚/重置小镇 | 影响大师正式知识 | 直接 truncate town-memory |

### 存储方案

**存储引擎**：复用 Weaviate（已有），新建专属 Collection

```
Collection: TownMemory
字段:
  - master_id: string          # 大师 ID，情景记忆隔离键
  - town_id: string            # 小镇实例 ID（多镇并发时隔离）
  - memory_type: enum          # observation / reflection / plan
  - content: text              # 自然语言描述
  - embedding: vector          # sentence embedding（OpenMind 已有 embed 服务，复用）
  - created_at: timestamp
  - last_accessed_at: timestamp
  - importance_score: float    # 1-10，写入时 LLM 打分
  - is_reflection: bool        # reflection 标记，用于回流判断
  - reflection_source_ids: []  # 生成本条 reflection 的原始 observation ids
```

**每个大师**按 `master_id` 查询，各自完全独立。

---

## 三、检索设计：Weaviate 替代 O(n) 扫描

斯坦福论文的检索 = recency + importance + relevance 三项加权，原版 O(n) 全量扫描。  
用 Weaviate 做两阶段检索，把 relevance 变成 ANN（近似最近邻）：

### 两阶段检索

**阶段 1：Weaviate ANN**（粗召回）

```
输入：当前行动的 query embedding（"我在做什么 / 我需要决策什么"）
过滤：master_id = 当前大师, town_id = 当前小镇
Weaviate nearVector 召回 top-K（K=50~100）
```

**阶段 2：三项打分精排**（在 top-K 上 O(K)）

```python
def score(memory, query_embedding, now):
    # recency: 指数衰减，半衰期可设 1 小时（小镇时间）
    hours_since_access = (now - memory.last_accessed_at).total_seconds() / 3600
    recency = 0.99 ** hours_since_access

    # importance: 静态，写入时 LLM 打的 1-10，归一化到 0-1
    importance = (memory.importance_score - 1) / 9

    # relevance: Weaviate 返回的余弦相似度，已在 0-1
    relevance = memory.weaviate_score

    # 归一化加权（斯坦福论文比例）
    return recency + importance + relevance  # 各项先 min-max 归一化

# 取 top-N（N=10~15）送入 prompt
```

**更新 last_accessed_at**：每次检索后，对进入 top-N 的记忆更新时间戳（recency 重置）。

### 参数说明

| 参数 | 推荐值 | 说明 |
|------|--------|------|
| ANN 粗召回 K | 100 | Weaviate 毫秒级，不是瓶颈 |
| 精排 top-N | 12 | 送入 prompt 的条数 |
| recency 半衰期 | 1h（小镇时间） | 小镇时间轴比现实快，按需调整 |
| importance 阈值触发反思 | 累计 > 150 | 参考斯坦福论文，可调 |

---

## 四、行动时 Prompt 统一拼接

大师在小镇里决策/对话时，prompt 由三段组成：

```
┌─────────────────────────────────────────────────────────┐
│ [A] 大师语义记忆（OpenMind RAG，每次请求）              │
│                                                         │
│ 你是 {master_name}，以下是你的核心知识与人设：           │
│ {mind_rule}                                             │
│ {knowledge_rag_snippets}  # Weaviate 知识图谱 top-5     │
├─────────────────────────────────────────────────────────┤
│ [B] 情景记忆召回（town-memory，两阶段检索 top-N）       │
│                                                         │
│ 你最近的经历与记忆（按相关性排列）：                     │
│ - [reflection] {content} (重要性 8.2)                   │
│ - [observation] {content} (1小时前)                     │
│ - [plan] {content} (今天计划)                           │
│ ...共 N 条                                              │
├─────────────────────────────────────────────────────────┤
│ [C] 当前情境（实时注入）                                │
│                                                         │
│ 当前时间：{town_time}                                   │
│ 当前地点：{location}                                    │
│ 当前对话对象：{other_master_name}                       │
│ 对方刚说：{current_utterance}                           │
└─────────────────────────────────────────────────────────┘
```

**segment A** 走 OpenMind 的 `/v1/knowledge/search` RAG，query = 当前对话主题关键词。  
**segment B** 走 town-memory 两阶段检索，query = 当前行动意图的 embedding。  
**segment C** 实时构造，不缓存。

### Prompt Caching 对接

大师在小镇里重复对话时，segment A（MindRule + 知识）相对稳定，适合加 `cache_control: ephemeral`（BP2）。segment B 每次不同，不缓存。与现有 Prompt Caching 机制天然兼容。

---

## 五、反思回流 MindRule：安全设计

### 分级处理

小镇里产生的 reflection 分三类，处理方式不同：

```
reflection 分类
│
├── 情节性洞察（"我跟张三聊完发现他喜欢下棋"）
│   → 只写 town-memory，不回流
│   → 用途：影响后续小镇行为，不影响大师人设
│
├── 知识性洞察（"经济学里的均衡理论也适用于社交网络"）
│   → 进 MindRule candidate 队列
│   → 需要 opt-in 审批才能写入正式 MindRule
│
└── 人设性洞察（"我发现我其实很外向"）
    → 严格沙盒，永不自动回流
    → 需要用户明确授权 + 二次确认
```

### Opt-in 机制

```
town-memory reflection
        │
        ▼
    分类 LLM（小模型，成本低）
        │
   is_knowledge_insight?
        │
   YES  │  NO → 只存 town-memory
        ▼
  MindRule Candidate 队列
  (pending_reflection 表)
        │
        ▼
   用户在训练端 App 审批
   "大师在小镇里有了新想法，是否让他学习？"
   [显示原文] [接受] [拒绝]
        │
   接受 │  拒绝
        ▼
  调用 OpenMind MindRule 更新 API
```

### 沙盒隔离：多大师互动不污染

**场景**：经济学教授（A）跟历史学家（B）对话，A 从 B 那学到了历史观点。

风险：A 的 reflection 把 B 的观点写进了 A 的 MindRule，但这个观点可能是 B 的用户不希望 A 学到的（或者是错的）。

**隔离规则**：
1. 跨大师对话产生的 reflection，来源大师标注 `source_master_id`
2. 回流候选队列里，**跨大师来源的洞察**额外标注 `cross_master: true`，审批界面高亮警告
3. 用户可在大师设置里全局关闭"跨大师学习"（`allow_cross_master_reflection: false`，默认关闭）

### 不回流的情况

- 纯小镇社交（吃饭、散步、问候）产生的 reflection
- 来自未知/随机 NPC 大师的对话内容
- 与大师专业领域无关的洞察（分类 LLM 过滤）

---

## 六、多大师并存隔离

每个大师在 town-memory 里以 `master_id` 完全隔离：

```
TownMemory 查询总是带过滤器：
  WHERE master_id = {this_master_id} AND town_id = {this_town_id}
```

不同大师之间**不共享情景记忆**，即使他们在同一小镇。  
大师 A 可以记住"我和大师 B 聊过"，但这条记忆存在 A 的 master_id 下，而不是共享给 B。

---

## 七、v1 最简可行版（MVP）

### 砍掉什么

| 功能 | v1 决策 | 原因 |
|------|---------|------|
| reflection 自动触发 | 砍，手动触发 | 减少 LLM 调用，先跑通主流程 |
| MindRule 回流 | 砍 | 人设污染风险高，先观察 |
| importance 打分（LLM） | 砍，改为固定规则 | observation=3, reflection=7, plan=5 |
| recency 三项加权精排 | 砍，只用 Weaviate ANN top-N | 先跑通检索再调参 |
| 跨大师学习审批 UI | 砍 | 没有回流功能所以不需要 |
| plan 类型记忆 | 砍 | v1 只做 observation |

### v1 实际要做的事

1. **Weaviate 新建 TownMemory Collection**（按上文 schema，简化版）
2. **写入 observation**：大师每完成一个行动/对话 → 写一条 observation（自然语言 + master_id + town_id + 固定重要性）
3. **ANN 检索**：行动前 query top-12 observation，直接按 Weaviate score 排序（跳过三项加权）
4. **Prompt 拼接**：segment A（MindRule 直接塞，不做 RAG）+ segment B（top-12 observation）+ segment C（实时情境）
5. **conversation_id 管理**：小镇对话用 `town_{town_id}_{master_id}_{turn}` 作为 conv_id，与正式对话完全隔离

### v1 的两个关键接口

```
POST /v1/town/memory/write
  body: { master_id, town_id, content, memory_type="observation" }
  → 生成 embedding，写 Weaviate

POST /v1/town/memory/retrieve
  body: { master_id, town_id, query_text, top_n=12 }
  → Weaviate ANN 召回，返回 content 列表
```

这两个接口可以挂在现有 OpenMind HTTP 服务下，不需要新服务。

---

## 八、技术风险与注意事项

| 风险 | 严重性 | 缓解 |
|------|--------|------|
| Weaviate TownMemory 无限增长 | 中 | 按 town_id + 时间 TTL 清理 |
| 情景记忆 embedding 与知识图谱 embedding 空间不一致 | 低 | 两者都用同一 embed model，已复用 |
| 大师小镇对话被 OpenMind conversation_id 系统当成正式对话 | 高 | 强制 conv_id 前缀 `town_` 区分，API 层过滤 |
| MindRule 被意外修改（即使有审批） | 高 | v1 完全不实现回流，v2 再做 |

---

## 附：与现有 OpenMind Prompt Caching 的兼容性

segment A（MindRule）= BP2 缓存目标，稳定。  
segment B（情景记忆）每次不同，不缓存，追加在 BP3（用户输入）之前。  
segment C 实时构造，是 BP3 的一部分。

拼接顺序与现有 pipeline 一致，无冲突。
