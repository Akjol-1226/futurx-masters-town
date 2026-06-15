#!/usr/bin/env bash
# 起前端（写死用 aitown 的 python 3.9，无需 conda activate）
# 用法：bash run_frontend.sh
cd "$(dirname "$0")/generative_agents/environment/frontend_server" || exit 1
echo "[前端] 用 aitown python，端口 8001 …"
exec /Users/akjol/miniforge3/envs/aitown/bin/python manage.py runserver 8001
