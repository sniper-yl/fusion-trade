# 派单：DS-QA-192 · DS-DE-261 独立复核（统一 run manifest）

- 线别：系统线 · 角色：测试/质量 · 索引 #544 · 派发回合 PM-958
- 依据：PM-958 粗评 PASS（代码改动 run_daily_chain.py + monitor_tasks.py，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DE-261-统一run-manifest-链每步一行-数据工程.md`（2026-12-03 16:54，台账 DE-273）+ `粗评-DS-DE-261-统一run-manifest-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsde261/`（2 diff + e2e_evidence + 3 manifest fixture）

## §一 复核范围

1. **E1 写入（只读/隔离跑）**：`run_daily_chain.py` `append_run_manifest` 函数 + cmd_run/cmd_backfill 双接线在位；隔离跑 manifest 每 step 一行 JSONL（六字段 trade_date/step_id/status/elapsed_s/ts/note）
2. **E2 格式+幂等**：同 trade_date 同 step 重跑**追加不覆盖**（ts 区分、首行 md5 不变）——C2 反例
3. **E3 监控三 metric（重点）**：`monitor_tasks.py` `_chain_manifest` 聚合——全景 N 步/ok/fail/skip、失败清单、漏步 critical（对照 daily_chain.yaml 期望步骤）、manifest 缺失/为空「无链记录」warning 不静默（E5）
4. **既有输出保留**：data/daily_chain/、dsde155/231/258 既有 json 全在（C1 反例）
5. **最小 diff**：`git diff --stat` 仅两文件；链判定/阈值/调度函数（run_chain/health_step/alert_step/should_alert）字节零变化
6. **C3 监控只读**：监控实跑前后 manifest md5/行数一致
7. **取证时序**：交付 mtime 16:54:36 > 派单 16:44；三必答齐全

## §二 复核约束

- 只读连库/只读权威三件；manifest 复跑隔离造数据（不污染真实 run manifest——用 fixture 或临时路径）
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-958 · DS-QA-192 · DE-261 独立复核*
