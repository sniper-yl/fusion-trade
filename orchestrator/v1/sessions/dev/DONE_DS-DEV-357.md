---
task_id: DS-DEV-357
stage: check
role: dev
created_at: 2026-12-23T10:22:00Z
done_at: 2026-12-23T10:22:00Z
---

# DONE · DS-DEV-357 · 自流转框架修复批（D1–D8 + R7 追加 D9）

> **单号**：DS-DEV-357　**索引**：#696　**台账回合**：DEV-108（DEV-107 已被 SL-DEV-060 占用，取下一个空闲号）
> **承接角色**：开发（本会话）　**基线**：`689d8be`　**R11**：预取 DS-QA-340（#697，dev 不代判）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-357-自流转框架修复批-开发.md`（22,594B，MD5 `46cdf261d2ecf26bfe4136e67170a97f`）
> **patch**：`虚拟团队/流转/patch-DS-DEV-357-自流转框架修复批-开发.patch`（98,956B，MD5 `b149dcf25d547cbc42a7831d88b5f2c9`，23 文件，689d8be `git apply --check` rc=0，23/23 应用后 MD5=工作区）

## 一、交付内容

- **D1/C-2 测试隔离**：`test_dev356_auto_flow.py` 改用合成 TID `DS-DEV-956` + Sandbox rebind（12 常量 + `three_read.AUTHORITY` flow）；同批夹具 `test_done_guard` / `test_080` / `test_adapters` / `test_dev337` / `test_min_loop_contract` 同步沙箱化；无 `@skip`/删用例。
- **D2/C-3 回执 stage 口径**：`ensure_pending` 模板正文写死 `stage: {当前阶段}` 禁写 done；`scripts/dispatch_template.md` §④ + `纲领/06-协议格式.md` §2 补回执示例（06 属示例补全、非规则变更）；`collect` 无 DONE 有产物 → `state/history.jsonl` 记 `no_receipt_but_artifact`（只留痕不推进）。
- **D3/C-4 wakeup 三条守卫 + 产物在案**：`wakeup.py` 新增 `_done_any_stage_mtime_after` / `_claim_fresh` / `_artifact_after_pending` / `_index_word_is_paused`，命中写 `skipped reason=guard` 不 spawn；`done_receipt.py` 跨阶段 `done_landed`。
- **D4/C-5 pointer 兜底**：`resolve_dispatch_pointer` 三级优先级（R11 派单 → 派单 → `复核单-*`），docstring 写明，不改历史文件。
- **D5/C-6 落盘闸门**：`collect` 按 `accept_prefixes(role)` 查交付件且 size>200B，缺失 → `rejected_no_artifact`（DONE 移 `tasks/rejected`、卡片不动、不判 PASS/FAIL）；`zcode_oneshot.finalize_response` 落 `state/oneshot/<tid>__<stage>.resp.md` 前 4KB（诊断留痕、幂等）。
- **D6/C-7 escalations 消费者**：新增只读独立脚本 `scripts/escalations_notify.py`（不改仓外 alarm_notify.py，理由见交付件 §二），L3/L4 → alarm.jsonl 按 nonce 幂等 + `state/escalations_seen.json`，`--dry-run`，escalations 逐字节只读。
- **D7/C-8 QA 交付件**：`accept_prefixes("QA")=("复核报告-","交付-")`（按括号显式优先级；派单字面元组矛盾已在交付件登记）、`find_deliverable` 前缀序、`artifacts.ARTIFACT_GLOBS`/`three_read.ARTIFACT_GLOBS` 含 `复核报告-*.md`、`validate_deliverable_head` 复核报告首行分支、`structure_gate` 首行校验 + close 矩阵同规则；两卡 DS-QA-339/337 只读重放通过；指针件单独仍拒。
- **D8/C-9 new_src 假阳性**：`scripts/close_release.py` `_belongs_to_task` 分流：他线未 tracked 源码降级 ⚠ 警告，本单声明域漏 add 仍硬失败。
- **D9/R7（PM-1569 追加）**：`adapters/zcode_app.py` 新增 `_NOT_READY_HINTS` / `_is_session_runtime_not_ready` / `_log_history_event` / `_rebuild_session` / `_resume_with_heal`；host `_ensure_server` 与 inline `_deliver_inline` 走分治（not ready 有界重试≤2 + 短退避、`app_resume_retry`；not found `session/new` + 角色/工作区绑定后重投、`app_session_rebuilt`）；`killed`/重建失败返回 `ok=False, retryable=True`（禁 `ok=True+killed` 掩盖）；`wakeup._log_downgraded` 记 `wakeup.jsonl event=downgraded from/to`；`config/agents.yaml` ar/guardian/supervisor 链 → `[zcode_app, zcode_oneshot, fs_queue]`（回滚：删该行即回原链）；`zcode_oneshot` 非 resume 语义零改动，`turn_killed` 不计 delivered。
- **新增回归用例**：`orchestrator/v1/tests/test_dev357_fixes.py` 10 条（T1–T4 D7、T5 D4、T6 D5、T7–T9 D9 分治/降级、T10 ar 链配置）全绿；同步更新 `tests/test_zcode_adapters.py`、`tests/test_adapters.py` 两处真实配置期望与 e6 notfound 新口径。

## 二、验证结果

- `cd orchestrator/v1 && python3 -m unittest discover -s tests -p 'test_*.py'` → **Ran 447 tests in 68.516s — OK**（默认入口 91 tests OK）。
- `.venv/bin/python -m pytest -q .` → **559 passed, 91 subtests passed in 74.65s**（0 failed）。
- `python3 /tmp/dsdev357/probes/probe_all.py` → **55/55 PASS**；`probe_d9.py` → **14/14 PASS**（D9/E11 四例含真 spawn 假脚本）。
- 交付件 `validate_deliverable_head`=True、`validate_evidence_matrix`=(True, [])；patch 在干净 689d8be worktree `git apply --check` rc=0，应用后 23/23 文件 MD5 与工作区一致。

## 三、三必答（摘要，全文见交付件 §五）

1. **数据口径**：`data/` 零写入；测试全在 `/tmp` 沙箱；未引第三套复权口径。
2. **指标来源**：上述 unittest/pytest/探针真实输出计数，证据件与 MD5 见交付件 Evidence Matrix。
3. **未成交·未执行记录**：无交易动作；未在真实 `state/` 跑 escalations_notify / advance / collect / wakeup；未动并行 DS-QA-340 产物；未动 `SL-*` 与纲领正文（06 仅示例行）。

## 四、边界与自检

- 不判 gate、不写复核报告、不代签；等待 R11（DS-QA-340）独立复核。
- `doc_maintenance_check.py` WARN 项（索引状态滞后、备份/git 同步、流转区活跃文件约 2593）已登记交付件 §七-6，待 PM 按 `纲领/08` 处置。
- **终检复跑**：`zcode_app._resume_with_heal` 重建失败保留原 `Session not found` 详情（`test_e6_session_not_found_permanent` 转绿）；patch/交付件 MD5 与计数同步重算；索引 #696 保持「已派发」不动；回执 stage 按卡片当前阶段 `check`。
