---
task_id: DS-DEV-080
stage: dev
role: dev
created_at: 2026-12-08T05:31:30Z
---

# DONE：DS-DEV-080 · v1 单测状态目录隔离修复

> 重落说明：首投（05:15Z）时任务卡仍在 `check`、`pending_at` 未登记，骨架按 §一.4「无 PENDING 投递登记 → 拒收」正确拒收并归档至 `tasks/rejected/DONE_DS-DEV-080.md`（未改写内容）。现卡已在 `dev` 且 `pending_at['dev']` 已登记，由本会话重落同一回执；骨架归档件原样保留，未删未改。本单自身修复即「测试不得删实盘状态」，故重落过程对 `state/receipts`、`state/done_inbox` 零触碰。

- 交付件：`虚拟团队/流转/交付-DS-DEV-080-v1单测状态目录隔离修复-开发.md`（首行 `# 交付：DS-DEV-080`，三必答齐全）
- 改动：`orchestrator/v1/test_done_guard.py`（`+66/−47`，写入/清理全改 `tempfile` 沙箱 + monkeypatch `safeio.V1_ROOT`、`v1bridge.{V1_ROOT,SESSIONS,STATE,TASKS}`，tearDown 只删沙箱句柄）、`orchestrator/v1/test_state_map.py`（`+14`，违规留痕入沙箱）、`orchestrator/v1/tests/test_080_isolation_guard.py`（新增 3 护栏 G1/G2/G3）
- 生产代码零改动：`v1bridge.py` / `safeio.py` `git status` 零输出；`v1bridge.validate` 收取条件未放宽
- §三 J1~J5 全过：J1 跑全套 80 测前后 `git status --porcelain orchestrator/v1/` 新增行数 = 0；J2 receipts/done_inbox 前后 13/13 且 md5 逐份一致；J3 `sessions`/`state/receipts`/`state/done_inbox` 目录 `test -d` 均 0（未被删）；J4 既有 77 测全保留全绿 + 新增 3 护栏 = 80 测 OK；J5 `/tmp` 副本用 HEAD 版 `test_done_guard.py` 复现——`state/receipts`、`state/done_inbox`、`tasks/rejected` 被删，同种子跑修复版 26/26 文件与目录全在、md5 一致（`SENTINELS_IDENTICAL`）
- 取证：`data/dsdev080/`（`status_before/after.txt`、`status_new_lines.txt`、`receipts_*.md5`、`inbox_*.md5`、`tests_full.log`、`prefix_run.log`、`post_run.log`、`j5_j1_summary.txt`、`zero_diff_proof.txt`、`gitdiff_stat.log`）
- 权威三件（台账/索引/流水）与 `justified_exceptions.json`/`state_map.py` 零写入；未 commit/push（提交权归 PM）
- 遗留（不可逆，非本单可修复）：HEAD 时代未提交的 `DONE_DS-AR-071.md` / `DONE_DS-DEV-077.md` 两份回执在缺陷发生当日已丢失，PM 已 `git restore` 恢复 13+13 份已提交内容；本单只保证今后不再发生

*开发（真独立执行会话） · 2026-12-08 · DS-DEV-080*
