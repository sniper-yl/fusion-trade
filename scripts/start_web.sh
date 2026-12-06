#!/usr/bin/env bash
# FusionTrader 前端 MVP 启动脚本（DS-DEV-026 交付，PM-698 派单 §五.3）
# 用法：仓库根执行 ./scripts/start_web.sh  → 浏览器打开 http://<主机>:8788（经 VPN 亦可访问）
# 说明：生产库全程只读（server.py 内置 prod_ro）；运行留证/模拟成交落 data/fusiontrader_sim.db
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -x .venv/bin/uvicorn ]; then
  echo "[start_web] 缺 .venv/bin/uvicorn —— 先装 web 层依赖（本 venv 由 uv 管理、无 pip）："
  echo "  uv pip install --python .venv/bin/python 'fastapi>=0.110' 'uvicorn[standard]>=0.29' 'pydantic>=2.7'"
  exit 1
fi

if [ ! -f web/dist/index.html ]; then
  echo "[start_web] 缺 web/dist/ —— 先构建前端："
  echo "  cd web && npm install && npm run build"
  exit 1
fi

echo "[start_web] 启动 http://0.0.0.0:8788 （生产库只读；Ctrl+C 停止）"
exec .venv/bin/uvicorn web.server:app --host 0.0.0.0 --port 8788
