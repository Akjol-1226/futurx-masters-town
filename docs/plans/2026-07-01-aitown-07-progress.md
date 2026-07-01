# AI 大师小镇 — 进度说明（截至 2026-07-01）

> 一句话：把 OpenMind 真大师（真实知识库 + RAG 的 LLM agent）接进斯坦福生成式小镇。
> 当前 **MVP-0（对话路由到大师）已跑通并多次加固**，下一步把"决策认知"也交给大师。

项目背景与设计裁决见 [`README.md`](../../README.md) 与 `docs/plans/2026-06-10-aitown-0X-*.md`。

---

## 阶段进度总览

| 阶段 | 状态 |
|------|------|
| 设计（四角度方案 + 综合 + MVP 分阶段） | ✅ 完成 |
| MVP-0 代码：对话台词路由到大师 + 3 大师 persona | ✅ 逻辑自测通过 |
| 引擎机械层经 ai-gateway 跑通 | ✅ 全链路实测 |
| 机械层模型切换到 deepseek-v4-flash（关思维链） | ✅ 本次会话 |
| 三位大师改中文本名 | ✅ 本次会话 |
| 大师"具身决策"可行性验证 | ✅ 探针验证（尚未接入引擎） |
| **决策认知层接大师**（架构升级） | ⏳ 方向已定，未实施 |
| MVP-1 经济系统 / MVP-2 玩家干预 | ⏳ 未开始 |

---

## 怎么跑起来

见 [`RUNBOOK.md`](../../RUNBOOK.md)。最快路径：
```bash
conda run -n aitown python integration/preflight.py   # 体检，应全绿
bash run_frontend.sh                                   # 终端1，前端 :8001
#   浏览器打开 http://localhost:8001/simulator_home
bash run_backend.sh                                    # 终端2，fork base_the_ville_masters
#   看到小镇后在后端输入: run 1   (先验证一帧，再 run 300)
```

---

## 本次会话（2026-06 ~ 07）做了什么

### 1. 定位并确认"上次 run 不了"的根因已修复
- 历史 4 次 run 的 `movement/` 全为空 → 每次都 boot 成功但 `run` 第一帧即崩。
- 根因（已在 commit `3ff1aab` 修复）：① 网关用 `openai/` 前缀会路由到 claude，其输出格式破坏引擎 parser；② `spatial_memory` 解析无防线。
- 已全链路实测绿：ai-gateway chat / embedding(dim1536) / 大师 API 均可调通。

### 2. 机械层模型：gpt-4o-mini → deepseek-v4-flash
- 目标模型 `tokenhub/openai/deepseek-v4-flash-202605` 是 **reasoning 模型**：小 `max_tokens` 下思维链吃光输出预算 → 正文恒空 → 引擎机械层（emoji=15、wake_hour=5 等写死小 token）会崩。
- 解决：通过网关（litellm）用 `extra_body={"thinking":{"type":"disabled"}}` 关闭思维链。裸传 / `allowed_openai_params` 均无效，只有 `extra_body` 能透传到底层。
- 落地：`gpt_structure.py` 改为**配置驱动**（`om_chat_extra_body` / `om_gpt4_extra_body`），可逆；分 chat / gpt4 两层注入，避免给纯 OpenAI 模型误传 thinking。
- 顺带查明：引擎实际调用**全部走 `_CHAT_MODEL`**；`om_gpt4_model`（gpt-4o）是**死代码，从不被调用**。

### 3. 三位大师改中文本名
| 原名（斯坦福） | 现名（大师本名，本人自报） |
|---|---|
| Isabella Rodriguez | 包季鸣（复旦管院教授） |
| Klaus Mueller | 周卫江 ⚠️ |
| Maria Lopez | 王小塞 |

- 改动 6 处耦合：storage 目录名、`scratch.json`、`environment/0.json`、`meta.json`、`utils.py` host_map、`preflight.py` 校验名单（integration tracked 源同步）。
- 验证：preflight 全绿 + 引擎 `Persona` 对象加载 + `is_master` 路由（三位→True，负样本→False）全部通过。
- ⚠️ **待核对**：`周卫江` 的 host 原注释标为"子电"，但该 host 自报"周卫江"。若为 host 配错，改回一行即可。

### 4. 验证大师能"具身决策"（关键前置验证）
- **能以角色身份在小镇情境做决策**：规划一天 / 临场遇人如何反应，输出像"一个在过日子的人"，非答题机。
- **思维碰撞是真的**：同一情境下两位大师决策逻辑与语言明显不同（学者 vs 创业者）。
- **prompt 端能约束格式**：强约束下可直接吐引擎要的数字 / JSON，且人格不丢；但**非 100% 可靠**（有大师漏了 JSON 外层括号）——引擎自带的 `safe_generate_response` 重试容错可兜底。

---

## 下一步架构方向（已定，未实施）

核心裁决：**大师负责所有"想和决定"，小模型退化成不含决策的格式翻译器。**

1. **决策用"整体调用"替代碎片化原子调用**：斯坦福把认知拆成几十个小调用（wake_up_hour / daily_plan / hourly_schedule / task_decomp…）是为 2023 年弱模型设计的历史包袱；对大师是浪费。改为**一次整体决策**（如一次出全天计划），prompt 里喂【地图上真实存在的地点 + 格式要求】，解析用引擎自带重试容错。
2. **纯机械的留小模型**：寻路、把动作锚定到地图坐标、emoji、event-triple、embedding —— 这些是"把大师的决定翻译成斯坦福地图数据"，与地图强绑定，不是认知。
3. **斯坦福引擎降级为"世界 + 身体"**：地图 / 寻路 / 前端 / 感知全留用，只把"认知大脑"换成大师。

**遗留难点**：大师一次给出全天计划后，运行中被临时打断（如路上遇人聊起来）→ 剩余日程如何重排。斯坦福有专门机制，改成大师整体决策也可做（把新情况告诉大师让它重排），需设计。

---

## 关键事实 / 配置

- 运行环境：conda env `aitown`，python 3.9 + `openai==0.28.1`（新版接口不兼容）。
- 网关：`https://ai-gateway.futurx.cc/v1`（底层 litellm）。chat=deepseek-v4-flash（thinking off），embedding=text-embedding-3-small（dim 1536 == ada-002）。
- 大师 API：`POST http://<master-host>:<port>/v1/chat/{host}/stream`，Bearer 认证，body `{user_id, conversation_id, text}`，SSE 返回。
- **所有配置集中在 `.env`**（网关 key/url/模型名、大师 IP/key/host_id），位于 gitignored 的引擎目录；`utils.py` 是从 `.env` 读取的 loader（无密文，可入库）；`integration/.env.example` 是占位模板（入库）。

## 待办 / 风险

- [ ] 前端中文名的**浏览器视觉**未亲验（数据层已中文，`run` 时确认名字显示）。
- [ ] `周卫江` host 与原"子电"注释的出入待核对。
- [ ] 决策层接大师（含打断重排）、经济系统（MVP-1）、玩家干预（MVP-2）未做。
- [ ] 真实配置在 `backend_server/.env`（gitignored），**切勿提交**；换机复现从 `integration/.env.example` 复制填写。
