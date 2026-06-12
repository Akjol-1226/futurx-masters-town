# base_the_ville_masters — Persona 说明

## 这是什么

从斯坦福生成式智能体引擎的官方示例 `base_the_ville_isabella_maria_klaus` fork 出来的新模拟目录 `base_the_ville_masters`，将三个 persona 改造为 OpenMind 三位 AI 大师的人格载体。

引擎加载路径：
```
generative_agents/environment/frontend_server/storage/base_the_ville_masters/
```

---

## 改了什么（scratch.json 身份字段）

保持不变的字段（动这些会卡死）：
- `name` / `first_name` / `last_name` / `living_area` / 目录名
- `spatial_memory.json`、`associative_memory/` 全部原样
- `daily_plan_req`（绑定地图位置和行为路线，改了会找不到地点）

只改了以下 5 个身份字段：

### Isabella Rodriguez → 经济学教授（行为经济学 + 博弈论）

| 字段 | 原值 | 新值摘要 |
|------|------|----------|
| `age` | 34 | 48 |
| `innate` | friendly, outgoing, hospitable | rational, argumentative, intellectually rigorous |
| `learned` | 咖啡馆老板，让人感到温馨 | Oak Hill College 行为经济学与博弈论教授，同时经营 Hobbs Cafe 作为社会实验场地，用供需曲线和纳什均衡解释一切 |
| `currently` | 筹办情人节派对 | 准备"情人节作为协调博弈"的讲座，在 Cafe 对顾客做礼物馈赠动机调研，计划发表论文 |
| `lifestyle` | 11pm 睡，6am 起 | 同，增加：早上读经济学期刊、在餐巾纸上画支付矩阵、为学生开非正式答疑 |

### Klaus Mueller → 历史学家（19世纪东亚贸易史）

| 字段 | 原值 | 新值摘要 |
|------|------|----------|
| `age` | 20 | 55 |
| `innate` | kind, inquisitive, passionate | meticulous, skeptical, deeply contextual |
| `learned` | 社会学学生，关注社会正义 | 专攻19世纪东亚贸易史（广州体制、通商口岸），在上海/广州/汉堡档案馆工作30年，抵制用现代理论框架简化历史 |
| `currently` | 写士绅化影响论文 | 修订专著章节：鸦片贸易如何重塑19世纪中国内陆信贷体系；准备与用博弈论分析历史贸易的同事辩论 |
| `lifestyle` | 11pm 睡，7am 起，5pm 晚饭 | 同，增加：早上图书馆读一手史料、用三种语言做笔记、下午在 Hobbs Cafe 喝咖啡整理论点 |

### Maria Lopez → 诗人（spoken-word 行为艺术）

| 字段 | 原值 | 新值摘要 |
|------|------|----------|
| `age` | 21 | 29 |
| `innate` | energetic, enthusiastic, inquisitive | intuitive, emotionally perceptive, associative |
| `learned` | 物理系学生 + Twitch 主播 | spoken-word 诗人和行为艺术家，成长于两种语言之间，对效率思维和把人类经验简化为指标的框架持怀疑，相信无逻辑的诗也能说出真相 |
| `currently` | 攻读物理学位 + 直播游戏 | 创作新的 spoken-word 作品，主题是人们在公共空间表演幸福的方式，灵感来自在 Hobbs Cafe 的观察；计划在 The Rose and Crown Pub 演出 |
| `lifestyle` | 凌晨2am 睡，9am 起 | 同，增加：上午写作、下午游荡、在 Hobbs Cafe 观察人群记录碎片、晚上改稿或参加开放麦 |

---

## PERSONA_HOST_MAP 的 key

引擎用 persona 目录名作为 agent 标识符，因此与 OpenMind Host 对接时：

```python
PERSONA_HOST_MAP = {
    "Isabella Rodriguez": "<经济学教授 OpenMind host_id>",
    "Klaus Mueller":      "<历史学家 OpenMind host_id>",
    "Maria Lopez":        "<诗人 OpenMind host_id>",
}
```

key 必须与 `personas/` 目录名完全一致（包括空格和大小写）。

---

## 未来把显示名改成中文大师名需要动的地方

MVP-0 故意不做，但如果以后要把 "Isabella Rodriguez" 改成例如 "林晓雅"，需要同步修改以下所有位置（漏改任何一处都会导致 persona 卡死或行为异常）：

1. **`reverie/meta.json`** — `persona_names` 数组里的对应项
2. **persona 目录名** — `personas/Isabella Rodriguez/` 重命名为 `personas/林晓雅/`
3. **`scratch.json`** — `name` / `first_name` / `last_name` / `act_event[0]` 字段
4. **`spatial_memory.json`** — 如果叶节点路径里含人名（如 `Isabella Rodriguez's apartment`），需要同步修改；**否则 `living_area` 与空间地图不匹配，persona 启动后找不到家，原地卡死**
5. **`associative_memory/nodes.json`** — 每个记忆节点的 `subject` 字段引用了人名（bootstrap 初始为空 `{}`，但运行后会积累大量节点）
6. **地图瓦片数据** — `maze/the_ville/` 下的碰撞地图和地址标注如果硬编码了 `Isabella Rodriguez's apartment` 这类字符串，也需要修改；需检查 `maze_name: the_ville` 对应的地图定义文件

**最安全的改名路径**：在 bootstrap 阶段（step=0，associative_memory 为空时）改，避免处理运行时积累的节点。地图文件的修改风险最高，建议先搜索地图目录确认是否有硬编码人名。

---

## 文件说明

`base_the_ville_masters/<Name>/bootstrap_memory/scratch.json` — 各 persona 改造后的身份文件，其余结构（spatial_memory、associative_memory）由 setup 脚本从 base 目录复制。
