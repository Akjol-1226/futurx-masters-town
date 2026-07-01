# RUNBOOK — 把大师小镇跑起来

四层全部实测可用（2026-06-10）：① 大师对话路由 ② 引擎LLM经ai-gateway ③ 前端Django ④ 后端带3大师boot。

## A. 只想看"大师思维碰撞"（最快，零额外环境）

```bash
python3 integration/demo_two_masters.py
```
两个真大师在咖啡馆场景逐句对话、第三个大师当观察者出碰撞报告卡。已跑通（包老师 × 王小塞）。
> 需要大师服务 <master-host>:<port> 在线。曾遇到它临时下线返回空回复——重试或确认服务即可。

## B. 完整 2D 可视小镇（大师自己走动/过日子/自发相遇）

### 本机现状（已就绪，无需重装）
- conda env `aitown`（python 3.9）已建，依赖已装
- `backend_server/.env` 已填：网关（引擎机械层，chat=deepseek-v4-flash 关思维链）+ 3 大师 host（对话层）
- sim `base_the_ville_masters` 已 fork，persona 已改中文本名：包季鸣 / 周卫江 / 王小塞

### 启动（两个终端 + 浏览器）
```bash
conda activate aitown

# 终端1：前端（8000 可能被占，用 8001）
cd generative_agents/environment/frontend_server
python manage.py runserver 8001

# 终端2：后端
cd generative_agents/reverie/backend_server
python reverie.py
#   Enter the name of the forked simulation:  base_the_ville_masters
#   Enter the name of the new simulation:     masters-run-1
```
**浏览器打开** `http://localhost:8001/simulator_home` —— 看到小镇和三个 agent 后，回到后端终端输入：
```
run 300
```
浏览器会动起来，大师们按各自日程活动、相遇。

### 怎么确认大师在"用脑子"
后端终端里看：
- `[OpenMindAdapter] 包季鸣 (host=<host-id>...) -> '...'` = 这句话来自包季鸣本人知识库
- `[CollisionReport] 包季鸣 × 周卫江 | 议题:... | 碰撞:...` = 两个大师相遇并碰撞，已生成卡片（落盘 `storage/collision_reports.jsonl`）

## C. 换台机器从零复现

```bash
bash integration/setup.sh          # clone引擎+装adapter/补丁/persona+生成 utils.py(loader)与 .env
conda create -y -n aitown python=3.9
conda run -n aitown pip install "openai==0.28.1" "numpy==1.25.2" selenium \
    "Django==2.2" "django-cors-headers==2.5.3" "dj-database-url==0.5.0" "django-storages==1.9.1"
# 填 generative_agents/reverie/backend_server/.env（setup.sh 已从 .env.example 生成）：
#   GATEWAY_API_KEY、MASTER_API_KEY、HOST_BAO / HOST_ZHOU / HOST_WANG
conda run -n aitown python integration/preflight.py    # 体检
# 然后按 B 启动
```

## 已验证的关键事实
- 大师 API：`POST 8081/v1/chat/{host}/stream`，header `Bearer key`，body `{user_id,conversation_id,text}`，SSE `data:{"type":"answer","data":{"chunk":...}}`
- ai-gateway：chat=`deepseek-v4-flash`（reasoning 模型，须 `extra_body` 关思维链，否则小 max_tokens 输出为空）、embedding=`text-embedding-3-small`（dim 1536）；模型名/key/host 等全在 `.env`
- python 必须 3.9 + openai 0.28.1（新版接口不兼容）
