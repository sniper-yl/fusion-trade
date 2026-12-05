#!/usr/bin/env bash
# DS-DE-274 · fundflow-daily ExecStopPost 告警（单行脚本引用，根治 unit 内嵌套引号）
# 由 systemd 在服务停止/失败后调用；EXIT_CODE/SERVICE_RESULT 由 systemd 注入环境。
# 告警逻辑复用 slde094_fundflow_notify.py（notify-send 通道，DS-DE-260）。
# 告警失败不影响 unit 结果（与原 `|| true` 语义一致）。
PY=/home/super/workbuddy/fusion-trade/.venv/bin/python
"$PY" /home/super/workbuddy/fusion-trade/scripts/slde094_fundflow_notify.py || true
exit 0
