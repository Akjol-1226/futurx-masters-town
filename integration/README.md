# integration/ — OpenMind × 斯坦福小镇 接入层

这里是**我们自己写的、纳入版本控制的全部代码**。斯坦福引擎本体（`generative_agents/`，21 万文件）不入库，由 `setup.sh` 重新 clone 并打补丁复现。

## 文件

| 文件 | 作用 |
|------|------|
| `openmind_adapter.py` | 核心：把"说话大师"的台词路由到它自己的 OpenMind chat API（带 fail_safe 降级、SSE/JSON 多形态解析、Scratch 状态注入、会话隔离） |
| `converse_patch.py` | 幂等补丁器：在引擎 `converse.py` 的 `generate_one_utterance` 里插入路由块（锚点插入，可反复运行） |
| `utils.template.py` | 引擎配置模板（OpenAI key + 大师 API key + `persona_host_map`），copy 成 `utils.py` 后填写 |
| `personas/` | 3 大师的 persona 文件（fork base sim，重写身份） |
| `setup.sh` | 从零复现：clone 引擎 → 装 adapter → 建 utils → 打补丁 → 装 persona |
| `test_adapter_dryrun.py` | 不依赖网络/key 的逻辑自测（已全绿） |

## 接入原理（一句话）

斯坦福对话在 `plan.py → converse.agent_chat_v2` 里**已经是逐句轮流**的，但每句都由同一个 GPT 代笔。我们只在**单句生成处** `generate_one_utterance` 插一个判断：

```
说话人是被映射的大师？
 ├─ 是 → 调它自己的 OpenMind master API 出这句话（带对话上下文+检索记忆+当前处境）
 └─ 否/失败 → 原样走 GPT（优雅降级，没配大师也能跑）
```

于是经济学教授和历史学家相遇时，**各说各话、各自从真实知识库出料** —— 这才是"思维碰撞"。

## 路由边界（MVP-0）

| 走大师 API | 留 OpenAI 小模型 |
|-----------|-----------------|
| 对话台词（`generate_one_utterance`） | 寻路、动作锚定、emoji、event-triple、embedding、每日/小时日程 |

> 为什么不在 `gpt_structure.py` 按函数路由？因为那层只收到一个 prompt 字符串，**拿不到 persona 身份和调用意图**，无法分流。路由只能放在已知 persona 的 `converse.py` 层。每日计划（`daily_plan`）走大师是后续增强，非 MVP-0 必需。

## 用法

```bash
bash integration/setup.sh                      # 复现引擎 + 接入
# 填 generative_agents/reverie/backend_server/utils.py：
#   openai_api_key、openmind_api_key、persona_host_map 里的 host id，
#   并把 openmind_enabled 改成 True
python3 integration/test_adapter_dryrun.py     # 逻辑自测（应全绿）
# 然后按 ../RUNBOOK.md 启动前端 + reverie
```

**没填大师配置时**（`openmind_enabled=False`）：整镇纯 GPT 运行，adapter 休眠，什么都不会坏。先用这个模式确认引擎能跑通，再开大师。
