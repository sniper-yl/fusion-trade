#!/usr/bin/env python3
"""Batch add Restart=on-failure to all fusiontrader service units."""
from pathlib import Path

sd = Path("scripts/systemd")
files = [
    "fusiontrader-de152-monitor.service",
    "fusiontrader-dsde118-disclosure.service",
    "fusiontrader-dsde119-spotcheck.service",
    "fusiontrader-dsde122-monthly.service",
    "fusiontrader-dsde125-guard.service",
    "fusiontrader-dsde155.service",
    "fusiontrader-dsde242-adjfactor.service",
    "fusiontrader-calendar-retry.service",
    "fusiontrader-postclose.service",
    "fusiontrader-live-sampler-sina.service",
]

retry_lines = [
    "# 失败重试：Restart=on-failure + StartLimitBurst=3 → 首次 + 2 次重试",
    "Restart=on-failure",
    "RestartSec=300",
    "StartLimitIntervalSec=3600",
    "StartLimitBurst=3",
]

for fname in files:
    fpath = sd / fname
    if not fpath.exists():
        print(f"SKIP {fname} (not found)")
        continue
    text = fpath.read_text()
    if "Restart=on-failure" in text:
        print(f"SKIP {fname} (already has Restart)")
        continue
    lines = text.split("\n")
    new_lines = []
    inserted = False
    for line in lines:
        if not inserted and (line.startswith("TimeoutStartSec=") or
                              line.startswith("Nice=") or
                              line.startswith("StandardOutput=") or
                              line.startswith("IOScheduling")):
            new_lines.extend(retry_lines)
            inserted = True
        new_lines.append(line)
    if not inserted:
        new_lines2 = []
        for line in new_lines:
            if line == "[Install]":
                new_lines2.extend(retry_lines)
            new_lines2.append(line)
        new_lines = new_lines2
    fpath.write_text("\n".join(new_lines))
    print(f"OK {fname}")

# daily-chain
dc = sd / "fusiontrader-daily-chain.service"
dc.write_text("""[Unit]
Description=FusionTrader 每日数据链编排器 run_daily_chain（20:40，S0~S7，对齐 dsde155 20:00 到达戳）
Documentation=file:///home/super/workbuddy/fusion-trade/scripts/run_daily_chain.py

[Service]
Type=oneshot
User=super
WorkingDirectory=/home/super/workbuddy/fusion-trade
Environment=PYTHONUNBUFFERED=1
ExecStart=/home/super/workbuddy/fusion-trade/.venv/bin/python /home/super/workbuddy/fusion-trade/scripts/run_daily_chain.py run --wait-stamp
# 失败重试：Restart=on-failure + StartLimitBurst=3 → 首次 + 2 次重试
Restart=on-failure
RestartSec=300
StartLimitIntervalSec=3600
StartLimitBurst=3
StandardOutput=append:/home/super/workbuddy/fusion-trade/data/dsde241/service.log
StandardError=append:/home/super/workbuddy/fusion-trade/data/dsde241/service.log
Nice=10
TimeoutStartSec=3h

[Install]
WantedBy=timers.target
""")
print("OK fusiontrader-daily-chain.service (created)")
