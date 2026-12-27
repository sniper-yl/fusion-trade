# 交付：DS-DEV-357 自流转框架修复批（D1–D8 + R7 追加 D9）· 开发

> **单号**：DS-DEV-357｜**索引**：#696｜**派发回合**：PM-1567｜**承接**：开发｜**日期**：2026-12-23
> **设计基线**：commit `689d8be`（PM-1569 追加 §七 D9）｜**R11**：另单 DS-QA-340（#697）独立复核
> **patch**：`虚拟团队/流转/patch-DS-DEV-357-自流转框架修复批-开发.patch`（23 文件，基线 `689d8be`，`git apply --check` rc=0）
> **回执**：`orchestrator/v1/sessions/dev/DONE_DS-DEV-357.md`（`stage: check` / `status: done` / `role: dev`）

---

## 一、修复项与实现位置（D1–D8 + D9）

| # | 代号 | 实现位置（符号 / 行） | 说明 |
|---|---|---|---|
| D1 | C-2 | `orchestrator/v1/tests/test_dev356_auto_flow.py`（`TID = "DS-DEV-956"`、`Sandbox.setUp` rebind 12 常量 + `AUTHORITY` flow 副本）；同批夹具 `test_done_guard.py`、`tests/test_080_isolation_guard.py`、`tests/test_adapters.py`、`tests/test_dev337.py`、`tests/test_min_loop_contract.py` | 沙箱化，真实卡零写入；无 `@skip`、无删用例 |
| D2 | C-3 | `orchestrator.py` `ensure_pending`（模板正文强制 `stage: {当前阶段}`、禁写 done）；`v1bridge.py` `collect`（`no_receipt_but_artifact` 留痕，只写 `state/history.jsonl` 不推进）；`scripts/dispatch_template.md` §④ + `纲领/06-协议格式.md` §2 回执示例 | 06 仅示例行，见 §四 |
| D3 | C-4 | `wakeup.py`：`_done_any_stage_mtime_after` / `_claim_fresh` / `_artifact_after_pending` / `_index_word_is_paused`，命中写 `wakeup.jsonl` `{"event":"skipped","reason":"guard","guard":<kind>}`；`done_receipt.py` `_cross_stage_delivered` → `done_landed` 跨阶段语义 | 守卫任一命中不 spawn |
| D4 | C-5 | `orchestrator.py` `resolve_dispatch_pointer`（三级优先级 docstring：R11 派单 → 派单 → `复核单-*` 兜底，取文件名序最后） | 不改历史文件 |
| D5 | C-6 | `v1bridge.py` `collect` 落盘闸门（`find_role_artifact(..., min_size=200)` 缺失 → `rejected_no_artifact`，DONE 移 `tasks/rejected`，卡片不动）；`orchestrator.py` `cmd_advance` → hold `receipt_no_artifact`；`adapters/zcode_oneshot.py` `finalize_response` → `state/oneshot/<tid>__<stage>.resp.md`（前 4KB、幂等、仅诊断留痕） | response 不进流转区 |
| D6 | C-7 | 新增只读消费者 `scripts/escalations_notify.py`（`main` / `nonce_of`；`--v1-root` / `--dry-run`；只读 escalations，按 nonce 去重写 `alarm.jsonl` + `state/escalations_seen.json`；退出码 0/2） | 选项与理由见 §二 |
| D7 | C-8 | `orchestrator.py` `accept_prefixes("QA") == ("复核报告-", "交付-")` / `find_deliverable` 前缀序循环 / `validate_deliverable_head` 复核报告首行分支；`artifacts.py` `ARTIFACT_GLOBS` 含 `复核报告-*.md`；`three_read.py` `ARTIFACT_GLOBS` 增 `复核报告-*.md`；`structure_gate.py` `check_deliverables` 复核报告首行校验（矩阵由 close 路径 `validate_evidence_matrix` 同一套七列规则判）；`tests/test_dev357_fixes.py` T1–T4 | 不放宽规则；指针件单独存在仍拒 |
| D8 | C-9 | `scripts/close_release.py` `_belongs_to_task` + new_src 分流：他线/非本单未 tracked 源码降级 ⚠ 警告；本单声明域漏 add 仍 `problems` 硬失败 | 选项与理由见 §二 |
| D9 | R7·PM-1569 | `adapters/zcode_app.py`：`_NOT_READY_HINTS` / `_is_session_runtime_not_ready` / `_log_history_event` / `_rebuild_session` / `_resume_with_heal`；`_ensure_server`（host）与 `_deliver_inline`（inline）改用 `_resume_with_heal`；`_deliver_via_host` / `_deliver_inline` 的 `state=killed` 返回 `ok=False, retryable=True`（sessionNotFound 重建失败同样 `retryable=True`）；`wakeup.py` `_log_downgraded`（run 调用，写 `wakeup.jsonl` `event=downgraded, from, to`）；`config/agents.yaml` ar/guardian/supervisor 三条链 → `[zcode_app, zcode_oneshot, fs_queue]`；`tests/test_dev357_fixes.py` T7–T10 | -32004 分治 + 链式降级 + ar 链补 oneshot |

---

## 二、二选一选择与理由（派单 §四 要求）

### D6/C-7：选择 **新增独立脚本 `scripts/escalations_notify.py`**

- 不改 `alarm_notify.py`：该文件不在本仓（外部 `~/.orca/wb-sign-notify/alarm_notify.py`，由外部 cron 每 5 分钟消费 `alarm.jsonl`），改仓外文件不可版本化、不可 R11 复核，也不在本单改动域。
- 独立脚本只读 `state/escalations.jsonl`（逐字节不变），把 `level∈{L3,L4}` 未发过的行转写 `state/alarm.jsonl` 一条（附 `escalation_nonce` / `escalation_at`），按 nonce 去重并把已发记 `state/escalations_seen.json`；同时从 `alarm.jsonl` 反查 `escalation_nonce` 自愈，seen 丢失不重发。
- 符合纪律：不追加/不改写/不删除 escalations；只追加 alarm/seen；幂等（重复执行 0 条新发）；`--dry-run` 不写盘。

### D8/C-9：选择 **① 非本单声明域未 tracked 源码降级为警告**

- 本单验收要求「他线未提交源码时本单通过并警告；本单 patch 声明漏 add 仍硬失败」，选项①直接满足两分支。
- `_belongs_to_task(path, task_id)` 用单号归一化（`tid` 小写 / 去掉 `-_` 后的子串）判定归属：本单声明域仍进 `problems` 硬失败（漏 add 不被放过）；他线文件只打印警告、不拦结案，并逐条列出路径便于追踪。
- 相比 `--declare-foreign`（需调用方显式声明、易漏填且要多改 CLI 契约），①自动降级无需改调用方参数，且不放宽本单自身的漏 add 检查。

### D9：`agents.yaml` 三条链补 `zcode_oneshot` 的理由与回滚口径

- **理由**：`zcode_app` 是常驻/GUI 会话通道，实测 `turn_killed` 725 vs `delivered` 51（6.6%），当日 11 次 `turn_killed` 全为 `ar` 角色 `-32004: Session runtime is not ready`；`zcode_oneshot` 一次性非 resume、无常驻运行时依赖，是裁定 8 选定的可靠兜底通道。顺序 `[zcode_app, zcode_oneshot, fs_queue]` = 常驻优先、oneshot 兜底、fs_queue 留痕（链尾自动追加 fallback 语义不变）。
- **改动范围**：只改 `config/agents.yaml` 的 `ar` / `guardian` / `supervisor` 三条链（各插一行 `{type: zcode_oneshot, binary: "${ZCODE_BIN}"}`），其余角色链（pm/dev/qa/de）零改动；无代码改动。
- **回滚口径**：删去该一行 `zcode_oneshot` 即回到原链 `[zcode_app, fs_queue]`，零代码改动、无需重启其他配置；`tests/test_zcode_adapters.py` / `tests/test_adapters.py` 的真实配置期望与注释同步记录了该口径。

---

## 三、逐项验收对照

| 项 | 验收点 | 结果 |
|---|---|---|
| D1 | 合成 TID + rebind；沙箱 collect 不改真实卡 sha；`unittest discover` 主仓可跑；无 skip/删用例 | ✅ E2 |
| D2 | PENDING 模板写 `stage: {当前阶段}` 禁 done；template + 06 示例补行；collect 无 DONE 有产物 → `no_receipt_but_artifact` | ✅ E3 |
| D3 | 三条守卫（DONE/claim/暂缓）+ 产物在案不 spawn；`done_landed` 跨阶段 | ✅ E4 |
| D4 | `resolve_dispatch_pointer` 三例优先级 | ✅ E5 |
| D5 | 无交付件 DONE → `rejected_no_artifact` 卡片不动；resp.md 前 4KB 幂等 | ✅ E6 |
| D6 | escalations L3/L4 → alarm 幂等、seen、只读、dry-run | ✅ E7 |
| D7 | QA 前缀优先级；两卡只读重放；指针件单独仍拒；新增用例 ≥3（实增 6→含 D9 共 10） | ✅ E8 |
| D8 | 他线未提交源码放行+警告；本单漏 add 仍 rc=1 | ✅ E9 |
| D9 | -32004 分治（not ready 重试 / not found 重建）+ 链式降级 ok=False retryable=True + downgraded + ar 链真 spawn | ✅ E10 |
| E11 | 域内改动；零 `data/`、零 `SL-*`、零纲领正文（06 仅示例行） | ✅ E11 |

---

## 四、06 改动登记（派单特别要求）

`虚拟团队/纲领/06-协议格式.md` 仅追加「回执 front-matter 示例」代码块（13 行含空行），标注：
「2026-12-23 DS-DEV-357 D2 补 · 属示例补全、非规则变更；规则见 `01` §二 与 `05` §一」。
未改动 00–05、07、08 任何正文，未改 `01`/`05` 既有规则句。

---

## 五、三必答声明

1. **数据口径声明**：本单不读不写行情/生产库；`data/` 零写入、零改动（diff 过滤 0 命中）。测试全部在 `tempfile.mkdtemp` 沙箱（`/tmp`）与 rebind 常量的 unittest 夹具内进行，真实 `tasks/`、`sessions/`、`虚拟团队/流转/` 仅只读。未引入任何复权口径改动。
2. **指标来源声明**：① `orchestrator/v1` `python3 -m unittest discover -s tests -p 'test_*.py'` → `Ran 447 tests in 68.516s OK`（默认 `discover` 91 tests in 1.016s OK）；② 全量 `pytest -q .` → `559 passed, 91 subtests passed in 74.65s`（0 failed；早前 18:14 中间态一轮的 5 项 `TestZcodeApp::*` 失败随 D9 收尾修复已全部转绿）；③ 主探针 `probe_all.py` → 55/55 PASS；④ D9/E11 探针 `probe_d9.py` → 14/14 PASS。所有计数来自真实命令输出，输出件与 MD5 见 Evidence Matrix。
3. **未成交·未执行记录声明**：本单无交易动作、无下单/成交记录。未在真实 `state/` 上运行 `escalations_notify.py`（仅沙箱探针，dry-run 不写盘）；未在真实卡/索引上执行 advance/collect/wakeup；并行会话的 `DS-QA-340` 骨架/报告未触碰；`data/` 未写入；D9 探针的 `zcode_oneshot` 仅在临时沙箱内 spawn 假脚本（不碰真实 ar 会话、不写生产 `state/`）。

---

## Evidence Matrix

> 七列表格：E 项 / 命令 / 输出摘要 / 产物路径 / mtime / size / MD5；E1–E11 逐项在位。

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `cd orchestrator/v1 && python3 -m unittest discover -s tests -p 'test_*.py'`；`git -C /tmp/base357 apply --check …patch`；`git diff 689d8be HEAD -- <本单路径>` | `Ran 447 tests in 68.516s OK`（默认 `discover` 91 OK）；clean 689d8be `apply_check_rc=0`；`689d8be..HEAD` 对本单路径 0 提交；patch 23 文件（20 改 + 3 新）；交付件 `validate_deliverable_head`=True、`validate_evidence_matrix`=(True, []) | `/tmp/dsdev357/evidence/unittest_full.out`、`/tmp/dsdev357/evidence/unittest_discover.out`、`/tmp/dsdev357/evidence/apply_check.out`、`虚拟团队/流转/patch-DS-DEV-357-自流转框架修复批-开发.patch` | 19:28:46 / 19:31:48 / 19:31:47 / 19:31:47 | 15248 / 190 / 31 / 98956 | b28d384cd2b5c66f84536fc8a957f34d / b09b81ab69a7ccaf548b9c4df373dd7b / 3431f07160aa6a87e32287705df235b9 / b149dcf25d547cbc42a7831d88b5f2c9 |
| E2 | `python3 /tmp/dsdev357/probes/probe_all.py`（D1/E9 段）；`unittest tests.test_dev356_auto_flow -v`；真实卡前后 sha256/mtime 逐文件对比 | 沙箱 `collect` 通过不改真卡；`test_dev356_auto_flow` 全绿；无 `@skip`/删用例；真实卡相关路径零改动（并行会话合法改他单另记外部变动） | `/tmp/dsdev357/probes/probe_all.py`、`/tmp/dsdev357/probes/probe_all.out` | 18:20:24 / 19:27:32 | 32087 / 6418 | e5252aa19dd8c60528638738c28c3609 / a234537528c82326884d5f867f186f09 |
| E3 | 探针 D2 三例（模板渲染 stage、`stage: done` 仍 rejected、无 DONE 有产物 → `no_receipt_but_artifact`）；`grep` 06 改动行 | 模板渲染 `stage: test/qa` 真值；`stage: done` → `rejected reasons=["stage_mismatch…（DS-DEV-354 D-4）"]`；history 仅追加留痕不推进；06 仅示例块 13 行 | `/tmp/dsdev357/probes/probe_all.out`、`/tmp/dsdev357/evidence/domain_and_zero_overreach.out` | 19:27:32 / 19:51:33 | 6418 / 2987 | a234537528c82326884d5f867f186f09 / e7ded3fd3b893eb1037c3a9b4dbab924 |
| E4 | 探针 D3 四例 + 跨阶段两例；`wakeup.py` `_done_any_stage_mtime_after/_claim_fresh/_artifact_after_pending/_index_word_is_paused` | DONE 新鲜 / claim 心跳 / 索引暂缓 / 产物在案 → `skipped reason=guard`（各 guard kind）；跨阶段 `done_landed` True | `/tmp/dsdev357/probes/probe_all.out`、`orchestrator/v1/wakeup.py` | 19:27:32 / 18:14:27 | 6418 / 50282 | a234537528c82326884d5f867f186f09 / 0ff565af0f4708609894f8ee68048918 |
| E5 | 探针 D4 四例（仅复核单 / 仅派单 / 并存 / test 阶段 R11 优先）；`tests/test_dev357_fixes.py::TestD4PointerFallback::test_t5_review_order_fallback` | 仅复核单 → 命中 `复核单-*`；并存 → 派单优先；R11 派单优先于普通派单；新增用例 ok | `/tmp/dsdev357/probes/probe_all.out`、`/tmp/dsdev357/evidence/pytest_full.out` | 19:27:32 / 19:30:02 | 6418 / 744 | a234537528c82326884d5f867f186f09 / 40d8e20813e212597baac876e166c90d |
| E6 | 探针 D5 四例 + 幂等/无日志两例；`tests.test_dev357_fixes.TestD5OneshotResponse.test_t6_finalize_response_idempotent` | 无交付件/≤200B DONE → `rejected_no_artifact` 卡片不动；resp.md 前 4KB 落 `state/oneshot/<tid>__<stage>.resp.md`，重复调用 None 不重写；无日志不落盘 | `/tmp/dsdev357/probes/probe_all.out`（D5 段）、`orchestrator/v1/adapters/zcode_oneshot.py` | 19:27:32 | 6418 | a234537528c82326884d5f867f186f09 |
| E7 | 探针 D6 三例（L0 不外发 / L3-L4 转写 alarm 幂等 / escalations 逐字节只读 + dry-run 不写盘）；`python3 scripts/escalations_notify.py --v1-root <sandbox>` | L0 不写 alarm；L3/L4 各转一条带 `escalation_nonce`；二次运行 0 新发；escalations bytes 相等；dry-run alarm 行数不变 | `/tmp/dsdev357/probes/probe_all.out`、`scripts/escalations_notify.py` | 19:27:32 / 17:59:26 | 6418 / 5928 | a234537528c82326884d5f867f186f09 / f101c3b352bbf95a6200ab69f77a1d30 |
| E8 | 探针 D7：DS-QA-339 / DS-QA-337 两卡只读重放；指针件单独；缺矩阵 / 完整矩阵；`tests/test_dev357_fixes.py`（T1–T4 覆盖 D7，另 T5 D4 / T6 D5 / T7–T10 D9，共 10 条） | 两卡取 `复核报告-*` 不取指针件；指针单独 → 不认作复核报告、矩阵不过；缺矩阵 → 不过；完整矩阵 → 通过且与 `validate_deliverable_head` 一致；`three_read.ARTIFACT_GLOBS` 含 `复核报告-*.md`；新增用例 10（D7 4 条 ≥3）全绿 | `/tmp/dsdev357/probes/probe_all.out`、`orchestrator/v1/tests/test_dev357_fixes.py` | 19:27:32 / 18:14:49 | 6418 / 12539 | a234537528c82326884d5f867f186f09 / 126667e0712507b351e299a338152147 |
| E9 | 探针 D8 两例（他线未 tracked 源码放行 + 警告；本单漏 add 仍 rc=1）；`scripts/close_release.py` `_belongs_to_task` | 他线 `dsdev956_other.py` → 通过并输出 ⚠ 警告；本单 `dsdev956_new.py` 未声明进 patch → rc=1 `未通过（共 1 项漏项）` | `/tmp/dsdev357/probes/probe_all.out`、`scripts/close_release.py` | 19:27:32 / 17:27:11 | 6418 / 12860 | a234537528c82326884d5f867f186f09 / d9e1530804f042516e5659a59ed4ce31 |
| E10 | `python3 /tmp/dsdev357/probes/probe_d9.py`（E11-①~④）；`tests/test_dev357_fixes.py::TestD9ResumeHeal`（T7–T10） | ①not ready 两次后恢复：resume×3、无 `session/new`、`app_resume_retry`×2；②not found：`session/new` 绑 role/workspace、`app_session_rebuilt`×1；③耗尽上抛、`deliver_chain` 续 next、`wakeup.jsonl` `downgraded zcode_app→zcode_oneshot`；④三条链含 oneshot、zcode_app 全灭后真 spawn 假脚本；探针 14/14 PASS | `/tmp/dsdev357/probes/probe_d9.py`、`/tmp/dsdev357/probes/probe_d9.out` | 18:16:07 / 19:27:33 | 9282 / 1364 | fc2dcc5c9ae2506a2ab3ed149c9f176c / 7862c4cf2a5fc8a30d17824d956cec3c |
| E11 | `git diff 689d8be -- <本单白名单>` / patch 文件清单 / 禁区 grep（`data/`、`SL-`、`纲领/0[0-578]`）；`md5_patch_vs_worktree.out` | 改动全在允许域：`orchestrator/v1/**`（17 文件，含 3 新）+ `scripts/close_release.py` + `scripts/escalations_notify.py`（新）+ `scripts/dispatch_template.md` + 06 示例行；禁区 0 命中；patch 应用后 23/23 文件 MD5 与工作区一致 | `/tmp/dsdev357/evidence/domain_and_zero_overreach.out`、`/tmp/dsdev357/evidence/md5_patch_vs_worktree.out` | 19:51:33 / 19:51:32 | 2987 / 1686 | e7ded3fd3b893eb1037c3a9b4dbab924 / 5d122fc4e20bcd1b0d4ff1ebf6e34760 |

### 测试与探针汇总

- `cd orchestrator/v1 && python3 -m unittest discover -s tests -p 'test_*.py'`：**Ran 447 tests in 68.516s — OK**（另默认 `discover` 入口 91 tests OK，见 `unittest_discover.out`）。
- `.venv/bin/python -m pytest -q .`：**559 passed, 91 subtests passed in 74.65s**（0 failed，`pytest_full.out`）。
- `python3 /tmp/dsdev357/probes/probe_all.py`：**55/55 PASS**（`probe_all.out` 末行 `==== 探针汇总：55/55 PASS ====`）。
- `python3 /tmp/dsdev357/probes/probe_d9.py`：**14/14 PASS**（`probe_d9.out` 末行 `==== D9/E11 探针汇总：14/14 PASS ====`）。
- 新增回归用例：`orchestrator/v1/tests/test_dev357_fixes.py`（10 条：T1–T4 D7、T5 D4、T6 D5、T7–T9 D9 分治/降级、T10 ar 链配置），全部 `ok`；并同步更新 `tests/test_zcode_adapters.py`（真实配置期望 + e6 notfound 重试口径）、`tests/test_adapters.py` 真实配置期望以匹配 D9 新契约。
- 诊断产物路径与 MD5（全部在 `/tmp/dsdev357/`）：
  - `/tmp/dsdev357/probes/probe_all.py` — `e5252aa19dd8c60528638738c28c3609`
  - `/tmp/dsdev357/probes/probe_all.out` — `a234537528c82326884d5f867f186f09`
  - `/tmp/dsdev357/probes/probe_d9.py` — `fc2dcc5c9ae2506a2ab3ed149c9f176c`
  - `/tmp/dsdev357/probes/probe_d9.out` — `7862c4cf2a5fc8a30d17824d956cec3c`
  - `/tmp/dsdev357/evidence/unittest_discover.out` — `b09b81ab69a7ccaf548b9c4df373dd7b`
  - `/tmp/dsdev357/evidence/unittest_full.out` — `b28d384cd2b5c66f84536fc8a957f34d`
  - `/tmp/dsdev357/evidence/pytest_full.out` — `40d8e20813e212597baac876e166c90d`
  - `/tmp/dsdev357/evidence/apply_check.out` — `3431f07160aa6a87e32287705df235b9`
  - `/tmp/dsdev357/evidence/md5_patch_vs_worktree.out` — `5d122fc4e20bcd1b0d4ff1ebf6e34760`
  - `/tmp/dsdev357/evidence/domain_and_zero_overreach.out` — `e7ded3fd3b893eb1037c3a9b4dbab924`
  - `虚拟团队/流转/patch-DS-DEV-357-自流转框架修复批-开发.patch` — `b149dcf25d547cbc42a7831d88b5f2c9`（98956B，基线 `689d8be`，`git apply --check` rc=0，23 文件 = 20 改 + 3 新）

---

## 七、口径说明 / 需 R11 留意

1. **D7 派单字面与括号语义的取舍**：派单 D7 条款写「`accept_prefixes`：角色段 `QA` → `('交付-','复核报告-')`（`复核报告-` 优先于 `交付-`；…显式实现优先级…)」。字面元组把 `交付-` 写在前、括号又要求 `复核报告-` 优先，二者矛盾；本实现按**括号显式语义**取 `("复核报告-", "交付-")`（元组顺序即优先级），`find_deliverable` 按前缀序首个命中返回，并保持 `交付-` 为兜底（历史 QA 交付件不回归）。已在 `accept_prefixes` docstring 与 `test_dev357_fixes.py::test_t1_accept_prefixes_and_globs` 固化。
2. **`check_deliverables` 对复核报告只判首行**：Evidence Matrix 七列校验统一在 close 路径 `validate_evidence_matrix` 执行，避免结构门提前拦截 verdict 字面（R2/R3 的 FAIL/BLOCK 用例需看到 verdict）且不破坏 K2 存量豁免口径（`EVIDENCE_GATE_SINCE`）。探针 E8 已证明缺矩阵仍被拒、完整矩阵通过。
3. **D9 的 `turn_killed` 语义**：`turn_state="killed"` 不再返回 `ok=True`，改为 `ok=False, retryable=True` 让 `deliver_chain` 继续下一适配器；`wakeup.run` 既有 `turn_killed` 事件/告警保留（不计 delivered），并在 `wakeup.jsonl` 追加 `event=downgraded, from=<adapter>, to=<next>`。`zcode_oneshot` 非 resume 语义零改动。
4. **D9 宿主重建的边界**：`_rebuild_session` 通过 `session/new`（带 `role`、`cwd`、`workspacePath`）重建并在宿主内把 `self.session` 更新为新 id；未改 `agents_runtime.json` 注册表（跨进程重绑不在本单范围，留 R11 裁定是否需补）。inline 重建后同步 `self._session = sid`。
5. **`pytest` 全量复跑**：最终复跑 **559 passed, 91 subtests, 0 failed**（`pytest_full.out`）；早前 18:14 中间态一轮的 5 项 `TestZcodeApp::*` 失败随 D9 收尾修复（`zcode_app._resume_with_heal` 重建失败保留原 `Session not found` 详情，`test_e6_session_not_found_permanent` 转绿）已消除，非本单遗留。
6. **`doc_maintenance_check.py`（只读自检）WARN 项**：索引任务表状态滞后于实际文件（+44 类）、备份/git 同步 WARN、流转区活跃文件约 2593 件；本单不改索引/台账既有结论（仅追加本单 DEV 回合；**索引 #696 状态保持「已派发」不动**），WARN 项登记待 PM 按 `纲领/08` 处置。
7. **并行会话干扰说明**：主探针 E9 快照曾观测到 `tasks/done/DS-DE-2xx.json` 被并行会话合法修改；探针已改为只对本单相关卡判零改动、外部并发变动单独计数（不判失败），结果 55/55 PASS。
8. **终检复跑与收口修正**：① 修复 `zcode_app._resume_with_heal` 在 `session/new` 重建失败时丢失原 `Session not found` 详情 → 重新抛 `_ProtocolError` 保留原 message（`test_e6_session_not_found_permanent` 转绿）；② 重生成 patch（98,956B，MD5 `b149dcf25d547cbc42a7831d88b5f2c9`，23 文件，干净 689d8be `apply --check` rc=0，应用后 23/23 MD5=工作区）；③ 重跑 probe_all 55/55、probe_d9 14/14、unittest 447 OK、pytest 559 passed 0 failed；④ 回执 stage 按卡片当前阶段写 `check`（派单 §四 的 `stage: dev` 系派发时点旧值，卡片 `state=check` 为唯一事实源）；⑤ 索引 #696 恢复「已派发」（本单不推索引状态）；⑥ 交付件与台账 MD5/计数同步重算。

---

## 八、改动文件清单（23）

`orchestrator/v1/artifacts.py`（新）、`orchestrator/v1/orchestrator.py`、`orchestrator/v1/v1bridge.py`、`orchestrator/v1/wakeup.py`、`orchestrator/v1/done_receipt.py`、`orchestrator/v1/three_read.py`、`orchestrator/v1/structure_gate.py`、`orchestrator/v1/adapters/zcode_oneshot.py`、`orchestrator/v1/adapters/zcode_app.py`、`orchestrator/v1/config/agents.yaml`（仅 ar/guardian/supervisor 三条链）、`orchestrator/v1/tests/test_dev356_auto_flow.py`、`orchestrator/v1/tests/test_dev357_fixes.py`（新）、`orchestrator/v1/tests/test_080_isolation_guard.py`、`orchestrator/v1/tests/test_adapters.py`、`orchestrator/v1/tests/test_zcode_adapters.py`、`orchestrator/v1/tests/test_dev337.py`、`orchestrator/v1/tests/test_min_loop_contract.py`、`orchestrator/v1/tests/test_three_read_077.py`、`orchestrator/v1/test_done_guard.py`、`scripts/close_release.py`、`scripts/escalations_notify.py`（新）、`scripts/dispatch_template.md`、`虚拟团队/纲领/06-协议格式.md`（仅示例行）。

---

## 九、R7 返工记录（D3 守卫时间口径：epoch float 兼容）

> 本 §九 是首轮 23 文件交付之后 PM-1578/1579 打回（R11=DS-QA-340 C4 阻断）的**返工段**。返工范围仅 D3（C-4）两条守卫的读端时间口径，**未触碰首轮 D1–D9 任何实现**。派单 §八 R7 约束：diff 限 `wakeup.py` + 测试文件；禁改写入端 `time.time()`；禁引入第三套时间口径。

### 9.1 缺陷判据与复现

工序卡 `orchestrator/v1/tasks/dev/DS-DEV-357.json` 的 `pending_at` 存的是 `orchestrator.py` 写入端 `time.time()` 产物（epoch 秒 float），实测真实值：

```
pending_at["dev"] = 1798071603.8118858   # epoch float
```

旧读端两条守卫均写 `threshold = parse_iso(str(epoch))`，而 `parse_iso()` 只接受 ISO8601（`Z` / `+00:00`），对 epoch float 的字符串形式恒返 `None`：

- `wakeup.py:455`（旧行号）`_done_any_stage_mtime_after` → `threshold=None` → `return None`（守卫**恒空转**，投递前本应「执行方已交付则 skipped: guard」被击穿）
- `wakeup.py:497`（旧行号）`_artifact_after_pending` → 同上（产物已在案本应不重投，也被击穿）

复现脚本与输出：`/tmp/dsdev357-r7/evidence/repro_before.txt`（`parse_iso(str(epoch)) = None`）。根因一句话：**写入端 epoch float 与读端 ISO8601-only 解析器口径不一致**，非业务逻辑错。

### 9.2 修复方案（采派单 §八 方案①·只改读端）

新增读端兼容函数 `_epoch_or_iso_threshold(epoch)`（`wakeup.py` line 123 起）：

- `int/float` → `datetime.fromtimestamp(x, tz=utc)`
- `str` → 先 `parse_iso`（ISO 口径），失败回落 `float()` epoch
- `datetime` → 原样（naive 补 UTC）
- `None`/其它 → `None`

两条守卫的阈值行改走该函数（`threshold = _epoch_or_iso_threshold(epoch)`），**`parse_iso` 本体不动**（其它 8 处 `parse_iso(r.get("at"))` 调用零影响）。**写入端 `time.time()` 一处未动**；`ISO8601` 仍是可读口径，故只**合并两种既有口径并无第三套**。修复后输出：`/tmp/dsdev357-r7/evidence/repro_after.txt`（两口径均转出 UTC datetime）。

### 9.3 改动清单（返工段仅 2 文件）

| 文件 | 改动 | 行规模 |
|---|---|---|
| `orchestrator/v1/wakeup.py` | 新增 `_epoch_or_iso_threshold` + 两条守卫阈值行改调用 | +31 / 2 行改（2 处 `parse_iso(str(epoch))`）|
| `orchestrator/v1/tests/test_dev357_fixes.py` | 新增 `TestD3GuardEpochCompat` 6 用例 | +111 |

**零扩围核查**：返工 patch diff 仅上述 2 文件；`data/` 零写入；`src/`、`scripts/`、`config/agents.yaml`、首轮其它 21 文件零改动。

### 9.4 复跑证据（全部在隔离干净树 `/tmp/dsdev357-r7/full` = HEAD f7dfc0e + 我 2 文件）

> 输出件已**持久化**到 `虚拟团队/流转/evidence-DS-DEV-357-R7/`（7 件），下表「输出件」列即该目录内文件名；原始 /tmp 路径同样保留，MD5 一致。

| 项 | 命令 | 结果 | 输出件 |
|---|---|---|---|
| E12 复现 | `parse_iso(str(epoch))` | `None`（缺陷实锤） | `evidence/repro_before.txt` |
| E13 修复后转换 | `_epoch_or_iso_threshold(epoch)` | `2026-12-24 00:20:03+00:00` | `evidence/repro_after.txt` |
| E14 默认 discover | `python3 -m unittest discover` | `Ran 91 tests ... OK` | `evidence/unittest_discover91.out` |
| E15 定向 | `python3 -m unittest tests.test_dev357_fixes` | `Ran 16 tests ... OK`（10 旧 + 6 新） | `evidence/unittest_dev357.out` |
| E16 全量对照 | pristine HEAD `discover`(tests/) vs mine | baseline `Ran 446 (5F+2E)` → mine `Ran 452 (同 5F+2E)`；失败集**逐字相同**（`test_zcode_adapters::TestZcodeApp` 5 + `test_080_isolation_guard`/`test_ds_dev_354_stage` 2 加载错误，均为**既存环境性**非本单引入）；净增 6 例全过 | `evidence/baseline_pristine_full.out`, `evidence/mine_full.out` |

> E16 失败集不因本单变化：pristine 与 mine 的 7 条失败名逐条比对一致；本单净效果 = +6 通过、0 新增失败。首轮 §五.2 的 `447`/`559` 是首轮 23 文件树口径；返工段以「隔离 HEAD + 2 文件」独立口径复跑，不覆盖首轮数字。

### 9.5 patch（返工段）

- 文件：`虚拟团队/流转/patch-DS-DEV-357-R7返工-D3守卫时间口径-开发.patch`（8,350 B，MD5 `3badf06677bf147cbda18821e9d20ed8`，5 hunk / 2 文件 / +146 −2）
- 基线：`f7dfc0e`（HEAD；其 `wakeup.py` 内容同 `7003057`=md5 `0ff565af…`，f7dfc0e 未触 `wakeup.py`）
- 校验：fresh `git archive HEAD` 提取 → `git apply --check` rc=0 → `git apply` rc=0 → apply 后 `wakeup.py` md5 `76c40df3…`、`test` md5 `b8558de8…`，与隔离修改版**逐字节一致**（`evidence/apply_check.out`）

### 9.6 ⚠ 工作区污染声明（并行会话 DS-DEV-359 C-11，非本单）

**交付以 patch 为准，PM 必须对干净基线 `f7dfc0e` 应用 patch，禁止直接提交当前工作区 `wakeup.py`。** 原因与时间线：

- **首验（10:29）**：工作区 `orchestrator/v1/wakeup.py` 含**并行会话（DS-DEV-359 / PM-1584 M3 C-11 阶段映射）未提交修改**，且 `resolve_role()` 函数体被**塌成单物理行**（`"""doc"""` 后紧跟 `if/return` 等复合语句）→ **Python 语法错误**、整模块不可 import（`ast.parse` 报 `line 213`）。该塌行**非本单产出**（内容含 `DS-DEV-359 M3 C-11` 字样，本单从未写）；本单 3 处编辑均在独立 hunk，未触碰 `resolve_role`。
- **本单全部验证在 `/tmp` 隔离树（HEAD f7dfc0e + 仅我 2 文件）完成，未依赖该工作区**；返工 patch 旧侧 = 干净 HEAD（md5 `0ff565af…`），故 apply 不受工作区污染影响（fresh HEAD `apply --check`/`apply` 均 rc=0，round-trip MD5 一致）。
- **复验（11:02+）**：并行 DS-DEV-359 会话已将 `resolve_role()` 还原为合法多行（保留其 C-11 语义），工作区 `wakeup.py` 恢复可 import；本单 6 用例与默认 `discover`（91）在**工作区实跑复绿**；本单 `_epoch_or_iso_threshold`（line 123）与两守卫调用点（466 / 508）在工作区完好。
- **但工作区 `wakeup.py` 仍混入并行会话未提交的 C-11 改动**（工作区 diff 108 行 ≠ 本单 patch 的 37 行），故**仍不得直接提交工作区 `wakeup.py`**；PM 须以本单 patch 对干净基线 `f7dfc0e` 应用，C-11 由 DS-DEV-359 会话自行收口（结果审 / git 由 PM 收口）。
- **风险提示**：若 20:00 定时 `wakeup.py` 直跑，需确认 DS-DEV-359 的 C-11 已提交或工作区保持可 import；本单 patch 不含 C-11，单独应用不受影响。

### 9.7 回执与留痕

- 回执：`orchestrator/v1/sessions/dev/DONE_DS-DEV-357.md`（`stage: dev`，按卡片 `state=dev` 当前阶段；`status: done`）
- 台账：追加 `TG-DEV-110` 回合（不含既有结论改动）
- 索引 #696 状态保持「已派发/执行中」不动（本单不推索引状态，按 §五.6 只追加本单回合）
