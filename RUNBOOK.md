# RUNBOOK — 把大师小镇跑起来

> 详细版字段说明见 `docs/plans/2026-06-10-aitown-06-mvp0-runbook.md`。本文件是**实际操作步骤**。

## 0. 一键接入

```bash
bash integration/setup.sh
```
做了：clone 引擎（若缺）→ 装 adapter → 建 `utils.py` → 打 converse 补丁 → fork `base_the_ville_masters` 并覆盖 3 大师身份。

## 1. Python 环境（有坑，按版本来）

```bash
cd generative_agents
python3.9 -m venv .venv && source .venv/bin/activate   # 必须 3.9.x
pip install -r requirements.txt
pip install "openai==0.28.1"                            # 必须降版，新版接口不兼容
```

## 2. 填配置 `generative_agents/reverie/backend_server/utils.py`

| 字段 | 填什么 | 缺了会怎样 |
|------|--------|-----------|
| `openai_api_key` | OpenAI key | **引擎根本起不来**（寻路/embedding 全靠它） |
| `openmind_api_key` | 大师 API key（端口 8081） | 大师不出话，降级回 GPT |
| `persona_host_map` | 3 个真实 host_id（经济学教授/历史学家/诗人） | 同上 |
| `openmind_enabled` | 改成 `True` | False 时整镇纯 GPT 跑（adapter 休眠） |

## 2.5 开跑前体检

```bash
python3 integration/preflight.py
```
检查 python/openai 版本、key 是否填、persona 是否就位、大师 API 是否可达。**全绿或只剩 ⚠️ 才启动。**

## 3. 启动（两个终端）

```bash
# 终端 A：前端
cd generative_agents/environment/frontend_server
python manage.py runserver

# 终端 B：后端 reverie
cd generative_agents/reverie/backend_server
python reverie.py
#   提示 fork 哪个 sim   -> 输入: base_the_ville_masters
#   给新 sim 起名        -> 例如: masters-test-1
#   命令行输入           -> run 100      （跑 100 步）
```
浏览器看：`http://localhost:8000/simulator_home`

## 4. 确认大师真的在说话

reverie 终端里看日志：
```
[OpenMindAdapter] Isabella Rodriguez (host=...) -> '...' end=False
```
看到这行 = 这句台词来自大师本人的知识库，不是 GPT 代笔。没看到就是降级了（检查 key/host_id/openmind_enabled）。

## ⚠️ 当前唯一的硬阻塞

代码、补丁、persona、配置框架全部就绪并通过逻辑自测。**真正跑起来还差你提供：**
1. **OpenAI API key**（引擎机械层必需，否则连地图都加载不了）
2. **大师 API key + 3 个 host_id**（经济学教授 / 历史学家 / 诗人，端口 8081）

这两样我手上没有，无法替你 live 跑（也不会用 mock 假数据糊弄）。你给齐，按上面 3 步就能看到三个大师在镇里相遇、对话、碰撞。
