#!/usr/bin/env bash
# 起后端 reverie（写死用 aitown 的 python 3.9，无需 conda activate）
# 用法：bash run_backend.sh
# 启动后按提示填：
#   forked simulation -> base_the_ville_masters
#   new simulation    -> 随便起个新名，如 masters-run-2
# 然后先去浏览器开 http://localhost:8001/simulator_home，再回来输 run 300
cd "$(dirname "$0")/generative_agents/reverie/backend_server" || exit 1
echo "[后端] 用 aitown python 起 reverie …"
exec /Users/akjol/miniforge3/envs/aitown/bin/python reverie.py
