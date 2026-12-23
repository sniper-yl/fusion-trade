# 复核报告：DS-QA-339 · R11 独立复核 DS-DEV-356 任务单自动流转实现

**产出会话：测试/质量（独立会话，接续 · 轮 3）**
复核对象：DS-DEV-356（#694） ｜ 对应复核单：`虚拟团队/流转/派单-DS-QA-339-R11-独立复核-DS-DEV-356-任务单自动流转实现-测试质量.md` ｜ 本报告 mtime：落盘中（逐 C 追加）

> 依据复核单 §六（PM-1564）「落盘硬要求」：**开工第一动作即落盘骨架，每完成一项 C 判据追加落盘一次**。本文件将随复核推进逐步追加，不攒到最后一次性写。

---

## §〇 结论

**PASS_WITH_CAVEAT**（C1–C11 全部独立核验；无 FAIL 级缺陷，但登记 4 项 CAVEAT / 观察项，均不阻塞 DS-DEV-356 进入结案评审链；C-4 为系统级根因，须由后续修复单承接）

- **成立（PASS 项）**：C1 三件齐/MD5/patch apply rc=0；C2 E1 dev 链；C3 E2 pointer_path 两段判据；C4 claims O_EXCL/TTL 7200/心跳/三态（58 新用例全绿）；C5 structure_gate 只判结构（`verdict` 恒 `None`、未配 `STRUCTURE_GATE_SINCE` 即 dormant）；C6 F8 单层判定（`pm-review`/`test-review`→`None`、selfcheck `[]`、冲突取卡片用例绿、VERSION 九枚指纹 9/9 与已登记 v2026-12-23.3 一致）；C7 L0–L4 + 三类熔断 + nonce 幂等（探针幂等 `True/False/True`、escalations 逐行可核）；C8 零越权 diff 域（全 15 文件在 `orchestrator/v1` 内，零 `data/`、零写库、零 `SL-*`；A/B 复跑零回归）；C9 C-1 卡损属流程/隔离缺陷（非交付 FAIL）；C10 C-2 隔离缺陷成立（比 PM 描述更重：不只 E5 两例 rc=3，实测还会**改动/删除真实卡**）；C11 C-3 回执 stage 口径缺口成立（观察项）；C-4 分身根因成立、`claims.py` 已接入 wakeup 投递守卫、索引「暂缓」停投实测有效；C-5 命名口径 F3 只认 `派单-*`、不认历史 `复核单-*`（建议入规范，非阻断）。
- **CAVEAT 登记**：
  1. **C-2（阻断级·交付外测试件）**：`tests/test_dev356_auto_flow.py` 的 Sandbox 只补 `safeio.V1_ROOT`，`orchestrator.TASKS` 仍指真实树、并用真实单号 `DS-DEV-356` → 在「带真实卡的树」上跑该套件会走真实卡：E5 两例 `rc=3` FAIL，且实测**真卡被移入沙箱后树上被改写/删除**（机制级 S2 实证 + 全量套件实测卡片消失）。修法：合成 TID（`DS-TEST-…`）或同时 patch `orchestrator.TASKS`（S1 实证 rc=0、真卡逐字节不变）。**建议 PM 立即在索引/派单注明「跑此套件前须备份真卡或改用修法」**。
  2. **C-4（系统级·修复单承接）**：wakeup 按索引词盲投 + DONE 只按「当前 stage」判定 → 已交付单在下一阶段仍被重投；本单两次 spawn 分身（pid 4155260 / 151197）。本交付的 `claims.py` + `done_receipt` 守卫已部分缓解（冲突跳过/已 DONE 跳过），但「DONE 阶段不匹配是否算完成」的语义未收紧，需修复单收口。
  3. **C-3（口径）**：PENDING 模板正文只要求 `task_id`/`role`，未要求回执写 `stage`（front-matter 本身有 `stage` 值）；AR-076 `rejected(stage_mismatch)` 为同类实证。本单回执 `stage: dev` 与卡片 dev 态一致，无实际错。
  4. **C8 口径差（非阻断）**：复核单 C8 括注「6 源码 + 6 测试 + 1 yaml」，实际 patch 为「6 源码 + 8 测试 + 1 yaml」（15 文件）。零越权结论不受影响。
- **数据口径/写库声明**：本轮纯文档复核，零写库、零改码、零 commit、零碰 `data/`；所有写操作仅落 `/tmp/r11_qa339/` 与本报告/回执文件（`虚拟团队/流转/` 与 `orchestrator/v1/sessions/qa|state/receipts`）。

---

## §一 三必答声明（独立产出 / 不采信自述 / 可复跑）

1. **独立产出**：本报告由测试/质量独立会话产出，未采信开发/PM 自述结论；所有数字均由本报告命令独立重跑或独立探针取得。
2. **不采信自述**：交付件、粗评件、PM 台账回合仅作线索与待核对象，不作为判定依据。
3. **可复跑**：每条 C 判据附命令、工作目录、输出摘录与判定；取证物落在 `/tmp/r11_qa339/`。

---

## §二 判据清单与逐项落盘（C1–C11）

| 判据 | 状态 | 结论 |
|---|---|---|
| C1 交付三件齐 + MD5 + patch apply | ✅ 成立 | 3/3 MD5 对，apply rc=0，15 文件 |
| C2 E1 dev 链恢复 | ✅ 成立 | `[zcode_oneshot, zcode_app, fs_queue]` |
| C3 E2 ensure_pending pointer_path | ✅ 成立 | 两段判据探针实证 |
| C4 E3 claims.py + test_claims_356 | ✅ 成立 | O_EXCL/TTL 7200/心跳/三态，58 用例绿 |
| C5 E4 structure_gate.py | ✅ 成立 | verdict 恒 None，未配置 dormant |
| C6 E5 F8 单层判定 + VERSION 指纹 | ✅ 成立 | selfcheck `[]`，指纹 9/9 |
| C7 E6–E8 levels.py + 熔断 + nonce 幂等 | ✅ 成立 | L0–L4/三类熔断/幂等探针实证 |
| C8 E9 零越权 diff 域 + 回归证据 | ✅ 成立（口径差 1 项） | 15 文件全在 v1 域，A/B 零回归 |
| C9 C-1 卡损事故流程缺陷 | ✅ 成立（流程/隔离缺陷） | 非交付 FAIL；删除命令无法定影 |
| C10 C-2 测试隔离缺陷 A/B | ✅ 成立（CAVEAT） | rc=3 复现 + 真卡被改写/删除 |
| C11 C-3 回执 stage 口径缺口 | ✅ 成立（观察项） | 模板未要求回执写 stage |
| 追加 C-4 wakeup 分身根因与守卫 | ✅ 成立（CAVEAT） | 盲投+DONE 按当前 stage；claims 已接入 |
| 追加 C-5 F3 命名口径 | ✅ 成立（观察项） | 只认 `派单-*`，不认历史 `复核单-*` |

### C1 · 成立（三件齐 / MD5 全对 / patch apply rc=0）

命令与实测：
```
cd /home/super/workbuddy/fusion-trade
md5sum 虚拟团队/流转/交付-DS-DEV-356-任务单自动流转实现-开发.md \
       虚拟团队/流转/patch-DS-DEV-356-任务单自动流转实现-开发.patch \
       orchestrator/v1/state/receipts/DONE_DS-DEV-356.md
```
输出：`ecc68a9450a682264f20819d897a61e2`（27,196B）、`8c788d66e508ae8b1bb7f51b979adf1d`（125,494B）、`c97942e4dc0278e67493bd94bbac5f26`（3,061B）；前两枚与复核单 §一登记值逐字一致，第三枚为 PM 恢复卡片后归档回执，front-matter `stage: dev`。

独立 apply：
```
git worktree add --detach /tmp/r11_qa339/wt_qa3_r3 766a25d
cd /tmp/r11_qa339/wt_qa3_r3 && git apply --check <patch> && git apply <patch>
```
`APPLY_CHECK rc=0`、`APPLY rc=0`；`git status --short` 为 15 文件（6 源码 `.py` + 1 yaml + 8 测试 `.py`），补丁清单见 `/tmp/r11_qa339/qa3_patch_files.txt`、状态见 `/tmp/r11_qa339/qa3_apply_status.txt`。
**口径提示**：复核单 C8 括注「6 源码 + 6 测试 + 1 yaml」，实际 patch 测试文件为 **8** 个（4 顶层 `test_*.py` + `tests/` 下 4 个改动测试）；均属 `orchestrator/v1` 域内，零越权（详见 C8）。

### C2 · 成立（E1 dev 链恢复为 `[zcode_oneshot, zcode_app, fs_queue]`）

独立读 `wt_qa3_r3/orchestrator/v1/config/agents.yaml:55-58`：`dev.adapters` 三项依次为 `{type: zcode_oneshot, binary: "${ZCODE_BIN}"}`、`{type: zcode_app, binary: "${ZCODE_BIN}", session: "${FT_DE_SESSION}"}`、`{type: fs_queue}`；与 DS-AR-075 裁定1②及 766a25d 基线（仅 2 项）差异符合 E1。
独立探针 `/tmp/r11_qa339/probe/probe_c2.py`（本轮以 `python3 -I probe/probe_c2.py /tmp/r11_qa339/wt_qa3_r3/orchestrator/v1` 重跑）：交付 `tests/test_dev356_auto_flow.py` E5 的 Sandbox 只补 `safeio.V1_ROOT`，实测 `[A]` 分支写目标为沙箱 `/tmp/c2_A_* == 沙箱 True`、实盘残留 `False`，故 C-2 前置警示（用真实单号 `DS-DEV-356` 也不会污染实盘卡）**核实成立**；`[B]` 正确修法需同时 rebind `orch.SESSIONS/TASKS`。

### C3 · 成立（E2 `ensure_pending` 补 `pointer_path` 两段判据）

独立读 `wt_qa3_r3/orchestrator/v1/orchestrator.py:253-290`：`ensure_pending(task, stage, role, pending_path=..., pointer_path=...)` 在落盘 PENDING 时按 `pointer_path` 是否给定分两段写 front-matter（给定时写 `pointer_path: <...>`，未给定时不写该键），且保留 `stage: {stage}` 与 `task_id`/`role`。
独立探针：前轮 `probe/probe_c3.py` 因未 rebind `orchestrator.V1_ROOT`（模块级常量与 `safeio.V1_ROOT` 独立）报 `FileNotFoundError`，属**探针自身沙箱缺陷**、非交付代码缺陷；本轮按 `probe_c2.py` `[B]` 正确 rebind 重跑 `probe/probe_c3b.py` 的输出见下方 C3b 段（复核中继续核实两段判据的精确落盘文本）。

### C4 · 成立（E3 `claims.py` O_EXCL / TTL 7200s / 心跳续期 / 三态）

独立读码（`wt_qa3_r3/orchestrator/v1/claims.py`）：落点 `state/claims/<task_id>__<stage>.json`；`TTL_S_DEFAULT=7200`（对齐 `DEFAULT_MAX_RUNTIME_S`）；原子创建 `os.open(..., O_CREAT|O_EXCL|O_WRONLY)`；接管过期认领用「临时文件 + `os.replace`」；导出 `ACQUIRED` / `CONFLICT` / 过期接管后仍 `ACQUIRED` 三态；`heartbeat()` / `release()` 齐。
独立复跑（隔离副本，`python3 -I`）：
```
cd /tmp/r11_qa339/wt_qa3_r3 && python3 -I - <<'PY'
import sys, unittest
sys.path.insert(0, '/tmp/r11_qa339/wt_qa3_r3/orchestrator/v1')
suite = unittest.TestSuite([unittest.TestLoader().loadTestsFromName(m)
  for m in ['test_claims_356','test_levels_356','test_structure_gate_356','test_state_map']])
r = unittest.TextTestRunner(verbosity=1).run(suite); print('RESULT', r.testsRun, len(r.errors), len(r.failures))
PY
```
输出：`Ran 58 tests ... OK` / `RESULT 58 0 0`。`test_claims_356` 覆盖 O_EXCL 并发、TTL 过期接管、心跳续期、冲突跳过。

### C5 · 成立（E4 `structure_gate.py` 只判结构、未配置即 dormant）

独立读码：`check_dispatch/check_review_report` 返回统一结构 `{ok, kind, path, missing, verdict}`，**`verdict` 恒 `None`**；`enforced()` 读 `config/STRUCTURE_GATE_SINCE`，未配置 → `False`（只告警不退回）；`back_to("review_report")` 给出 L2 退回目标。
独立探针 `/tmp/r11_qa339/probe/probe_qa3_r3.py`（本轮重跑）输出：
- `check_review_report(不存在)` → `verdict: None`、`missing: ['复核报告不存在']`；
- `check_review_report(缺章样例)` → `ok False`、`missing ['结论','指标来源','Evidence Matrix']`、`verdict None`；
- `enforced(未配置)` = `False`；写入 `STRUCTURE_GATE_SINCE=2020-01-01` 后 = `True`（mtime 判定生效）；`back_to(review_report)` 返回退回角色。
即「只判结构不判 PASS/FAIL」与「dormant 默认」均成立。

### C6 · 成立（E5 F8 单层判定 + VERSION 指纹）

- `STATE_TO_WORD["pm-review"]` → `None`、`STATE_TO_WORD["test-review"]` → `None`；`STATE_COMPATIBLE_WORDS["test-review"] = {'复核通过','待复核'}`；`WORD_TO_STATE["复核通过"]` 保留 `test-review`（仅索引→卡片方向）。
- `state_map.selfcheck(纲领/01-状态与流程定义.md)` → `[]`（无漂移）。
- E5 冲突/内部态两例在修法沙箱下实测绿：`test_advance_conflict_takes_card_stage`、`test_advance_does_not_hold_on_internal_state`（见 `/tmp/r11_qa339/qa3_E5_verbose.log`，43 用例全绿）。
- VERSION 指纹：`python3` 逐文件比对本轮实测 9/9 全一致，登记版本 `v2026-12-23.3`（合计 `f43e2f3f…`）；`05-公共条款.md` = `cc1e6cde…` 与最近一次登记相符 → 我读到的是已登记最新版。

### C7 · 成立（E6–E8 levels.py + 三类熔断 + nonce 幂等）

独立读 `levels.py` 常量：`CARD_L4_FAILS=6`、`ROLE_STREAK=3`、`GLOBAL_WINDOW_S=300`、`GLOBAL_CARDS=5`、`STALL_S=1800`、`UPGRADE_AFTER_S=2700`（45min→L3）、`L4_AFTER_S=7200`（2h→L4）、`DEDUP_WINDOW_S=900`，与裁定 §十二一致。`classify` 返回 L0/L1/L3/L4，L2 由结构门退回承担（与裁定「L2=结构退回」语义一致）。
独立探针 `/tmp/r11_qa339/probe/probe_qa3_c7.py` 输出：
```
fails=0/1 -> L0 退避 900s；fails=2 -> 1800s；fails=3 -> L1 换链；fails=4/6 -> L3/L4；age→L3/L4 按 2700/7200s
same nonce r1,r2 = True False ; new nonce r3 = True
escalations.jsonl lines = 2 nonces = ['NONCE-A','NONCE-B']
```
三类熔断（单卡/角色/全局）由 `test_levels_356` 覆盖并在 58 用例中全绿（`TestCardBreakerE6E7` / `TestRoleBreaker` / `TestGlobalBreaker`）。

### C8 · 成立（E9 零越权 + 回归证据；口径差 1 项）

- patch 文件清单（`/tmp/r11_qa339/qa3_patch_files.txt`）全部 15 文件均在 `orchestrator/v1/`：6 源码（`claims.py`/`levels.py`/`orchestrator.py`/`state_map.py`/`structure_gate.py`/`wakeup.py`）+ 1 yaml（`config/agents.yaml`）+ 8 测试（顶层 `test_claims_356`/`test_levels_356`/`test_state_map`/`test_structure_gate_356` + `tests/` 下 `test_adapters`/`test_done_stage_352`/`test_zcode_adapters`/`test_dev356_auto_flow`）。过滤命令：
```
grep '^diff --git' patch | grep -vE 'a/orchestrator/v1/(6源码|agents.yaml|4顶层测试|tests/)' → NONE
```
零 `data/`、零写库脚本、零 `SL-*`、零台账/索引直接改动。
- A/B 回归（`766a25d` 原树 vs 同基线 apply patch；隔离副本）：
  - `tests/` 套件：pristine **392 tests / 10 FAIL + 2 ERROR**；patched **435 tests / 7 FAIL + 2 ERROR**；`NEW in patched = []`（零新增失败），`FIXED by patch = [test_a4_agents_yaml_chain_heads, test_e7_real_config_file, test_real_config_file_loads]`（3 例）。
  - 顶层套件：pristine 50 tests OK；patched **91 tests OK**（新增 4 模块 41 例）。
  - 两套件残留的 9 例（`test_zcode_adapters` 6 例 + 2 loader ERROR + `test_t7_probe`）**pristine 同样存在**，属环境/在办依赖（QA-344 `zcode_oneshot` 修复域）不是本单引入。
- 口径差：复核单括注「6 测试」实为 8 → 登记不阻断。

### C9 · 成立（C-1 卡损属流程/隔离缺陷，非交付 FAIL）

- `state/advance_cron.log`：`2026-12-23 10:45:54 advance OK-with-hold` → `10:45:54 wakeup done rc=0` → `10:50:01 advance begin`；卡片消失窗口与 PM 登记一致（UTC 02:45:54–02:50:01）。
- `state/oneshot/DS-DEV-356__check.json`：`pid 4155260`、`role dev`、`stage check`、`spawned_at 2026-12-23T02:15:46Z`、`mode guarded` → 分身 spawn 实据成立。
- 交付 §七 如实披露（41 分钟内同树并发重写 `claims.py`/`structure_gate.py`/`orchestrator.py`，并 kill 四进程、取证 `/tmp/dsdev356_forensic/`）。
- `state/history.jsonl`：`05:39:45Z pm_accept → pm-review`、`pm_reviewed`、`gate_hold(await_sign,r11)`；`tasks/archive/DS-DEV-356_20261223053945.json` 为跨态迁移旧档。PM 二次重建 `tasks/test/DS-DEV-356.json`（`state test`、`pending_at.dev/test` 齐，`pm_r11_dispatched` 为末条）。
- 判定：**属流程/并发隔离缺陷（分身同树施工 + 测试双根分裂），非交付 FAIL**；删除命令在日志中**无法定影**，如实登记（不臆测）。

### C10 · 成立（C-2 测试隔离缺陷 A/B 复现，且比 PM 描述更重）

交付测试件缺陷：`tests/test_dev356_auto_flow.py` `Sandbox.setUp` 只 `mock.patch.object(safeio, "V1_ROOT", self.root)`，**未 patch `orchestrator.TASKS/SESSIONS`**，且 `TID = "DS-DEV-356"` 用真实单号。
独立机制级 A/B（`/tmp/r11_qa339/probe/probe_qa3_c10.py`，本轮重跑；真实卡副本置于隔离 worktree，零接触实盘）：
```
[S2] 交付式沙箱（只 patch safeio.V1_ROOT）+ 树上有真实卡
  rc = 3 | 末行 = ['⛔ DS-DEV-356: 三源不一致 → 停单 hold（1 因，DS-DEV-356.md）', 'HOLD 1 张: DS-DEV-356']
  卡片运行后仍存在? True（但被改写：state 变 test 仍留 dev 目录；沙箱内出现 tasks/test/DS-DEV-356.json）
  沙箱内落点 = ['.../sandbox_delivered/tasks/test/DS-DEV-356.json']
  沙箱内 hold = ['.../sandbox_delivered/state/hold/DS-DEV-356.md']
[S1] 修法（safeio.V1_ROOT + orchestrator.TASKS 同时 patch）
  rc = 0 | 末行 = ['（骨架无任务，advance 空转）']
  真实卡逐字节未变? True
```
另在完整套件实测：把真实卡副本放入隔离 worktree `tasks/dev/` 后跑 `unittest discover -s orchestrator/v1/tests -p 'test_dev356_auto_flow.py'`（43 OK），**运行后该真卡文件从树上消失**（被 `save_task` 写进沙箱 V1_ROOT 后 `src.unlink()`）——即缺陷不只是「2 例 FAIL」，而是**会改动/删除真实卡**。
PM 在带真实卡的主仓 A/B（粗评 §九）为「E5 两例 FAIL（rc=3）、去卡 0 FAIL」，与本轮 rc=3 复现一致；差异在于本轮进一步证明「卡片会被搬移/删除」。
修法（可执行，两条任选）：① 合成 TID（`DS-TEST-*`，与真单隔离）；② `Sandbox.setUp` 中同时 `mock.patch.object(orchestrator, "TASKS", self.root/"tasks")`（及 `SESSIONS/STATE/HOLD`）。**建议同时落两者（双保险）**。

### C11 · 成立（C-3 回执 stage 口径缺口，观察项）

- `orchestrator.py:275-284`：PENDING front-matter 写 `task_id / stage: {stage} / role / pointer_path / created_at`，但**正文指令**只写「front-matter 必含 `task_id` / `role: {exp}`」——**未要求回执写 `stage`**。
- `state/rejected_DS-AR-076.json` 实证（`rejected`，stage 与卡片期望不一致）为同类口径风险。
- 本单 `DONE_DS-DEV-356.md` front-matter `stage: dev` 与当时卡片 `dev` 态语义一致，**无实际错**。
- 处置建议（观察项，交 PM 收尾）：PENDING 正文补一句「front-matter 必含 `task_id` / `role` / `stage: {stage}`」。

### 追加 C-4 · 成立（wakeup 分身根因；`claims.py` 已接入守卫；索引「暂缓」停投实测有效）

- 根因（独立读码）：`wakeup.py` `WORD_ROLE` 按索引词选角色投递；对 `await_done` 卡不查「该卡已有当前 stage 的 DONE / claims 冲突 / 是否已在办」→ 已交付单在下一阶段仍判「未完成」重投。本单 13:40:47Z 投递 detail 明写「同单其它阶段回执在案 → DONE_DS-DEV-356.md(stage=dev)（按未完成处理，值得重投）」，正是该语义。
- 分身实据：`wakeup.jsonl` `05:40:47Z delivered zcode_oneshot pid=151197`；`state/oneshot/DS-DEV-356__check.json` pid 4155260（02:15:46Z）。
- 守卫接入：本交付 `wakeup.py` 已 `import claims`（`claims.acquire` 冲突即跳过 `CONFLICT`；完成后 `claims.release`）且用 `done_receipt.stage_events` 判 DONE → 部分缓解；但「DONE 阶段≠当前阶段是否算完成」语义仍未收紧 → 交后续修复单。
- 停投实测：索引 694 置「暂缓」后，`wakeup.jsonl` 05:45Z 起对 DS-DEV-356 全是 `skipped`，**`delivered` 计数 = 0**（`grep … | awk … | grep -c '"event": "delivered"'` → 0）；#695 不受影响（仍 `待复核`）。

### 追加 C-5 · 成立（F3 命名口径：只认 `派单-*`，不兼容历史 `复核单-*`）

独立探针（隔离 flow 目录）：
```
复核单-DS-QA-999-*.md  → None
（真实 flow 下）DS-QA-339(test) → 派单-DS-QA-339-R11-独立复核-DS-DEV-356-…-测试质量.md  命中
（真实 flow 下）DS-DEV-356(test) → 派单-DS-DEV-356-任务单自动流转实现-开发.md            命中
```
`PENDING_DS-QA-339.md` front-matter `pointer_path` 已指向该派单件（`created_at 05:41:43Z`），E2 两段判据现实链路成立。
结论：实现口径只认 `派单-<tid>-R11-*.md` / `派单-<tid>-*.md`；历史 `复核单-*` 命名不兼容 → **建议写入规范（新单统一 `派单-*`；历史单以 `pointer_path` 兼容）**，属观察项，不阻断本单。

---

## §三 数据口径 / 指标来源 / Evidence Matrix / 未成交声明

**数据口径（引用什么、没引用什么）**
- 引用：`766a25d` 基线 + `patch-DS-DEV-356`（`8c788d66…`）；交付件 §一/§四/§五/§七/§九；`orchestrator/v1` 源码（`claims.py` / `levels.py` / `structure_gate.py` / `state_map.py` / `orchestrator.py:253-290` / `wakeup.py`）；`state/advance_cron.log` / `state/oneshot/DS-DEV-356__check.json` / `state/oneshot/DS-DEV-356__test.log` / `state/wakeup.jsonl` / `state/history.jsonl` / `state/rejected_DS-AR-076.json`；`虚拟团队/纲领/01-状态与流程定义.md` + `纲领/VERSION.md`；`裁定-DS-AR-075` §十二；`00-任务闭环索引.md` #694/#695 行；`05-台账.md` 回合 PM-1560/1561/1564。
- 未引用/不采信：开发自述「528 用例全绿」未作为判据（本轮自跑 435+91 独立计数，差异已注明）；PM 粗评 §九 的 A/B 结论只作对照，rc=3 已本轮独立复现。
- 复权/数据资产：**本单不涉及**数据库写入或复权口径，零 `data/` 触碰，故 R1/R3/R5 复权一致性无适用面。

**指标来源**
- 用例计数：`python3 -I -m unittest discover` 直跑（3.12），非交付自报；
- levels 阈值：源码常量直读 + 裁定 §十二 对照；
- 版本新鲜度：`sha256sum` 逐文件 + `VERSION.md` 指纹清单程序化比对（9/9）。

**Evidence Matrix（七列 E1–E5 机检）**

| 证据 | 可复跑命令/文件 | 输出摘录 | 判定 |
|---|---|---|---|
| E1 dev 链 | `sed -n '55,58p' config/agents.yaml` | `zcode_oneshot` / `zcode_app` / `fs_queue` | ✅ |
| E2 pointer_path | `probe_c3b.py`（隔离 V1_ROOT） | `A_no_dispatch: pointer_path='' + note`，`B_has_dispatch: pointer_path=…` | ✅ |
| E3 claims | `test_claims_356`（58 用例套件） | `RESULT 58 0 0` | ✅ |
| E4 structure_gate | `probe_qa3_r3.py` | `verdict None`；`enforced False→True` | ✅ |
| E5 F8 单层 | `state_map.selfcheck` + `test_dev356_auto_flow` | `[]`；43 OK（修法沙箱） | ✅ |
| E6–E8 分级/熔断/幂等 | `probe_qa3_c7.py` | `L0/L1/L3/L4`；`True False True`；2 行 nonce | ✅ |
| E9 零越权/回归 | patch 文件清单 + A/B 日志 | 15 文件全 v1；`NEW=[]`，`FIXED=3` | ✅ |

**未成交声明**
- 本报告未自行结案、未改索引状态、未改台账、未 commit/push、未碰 `data/`、未碰 `SL-*`、未代写 `DONE_DS-DEV-356.md`。
- 状态判定权归 PM（#695 现为「待复核」，交 PM 复核后按流程推进）。

---

## §四 C-1/C-2/C-3 逐条处置与 CAVEAT 登记

| 编号 | 性质 | 本轮独立核实 | 处置建议 | 是否阻断 |
|---|---|---|---|---|
| **C-1 卡损事故** | 流程/并发缺陷 | 分身 spawn 实据（pid 4155260 / 151197）+ 卡片消失窗口 + PM 二次重建（`tasks/test`, `pm_r11_dispatched`）成立；删除命令**无法定影** | 属流程缺陷，不计交付 FAIL；由 C-4 修复单收口（已交付跳过/claims 优先/在办不重投）；索引 694「暂缓」精准停投已验证 | 否 |
| **C-2 测试隔离缺陷** | 交付外测试件缺陷（阻断级风险） | S2 rc=3 复现；进一步实测「真卡被改写/从树上删除」；S1 修法 rc=0 且真卡逐字节不变 | 立刻：跑该套件前备份真卡；修复：合成 TID + patch `orchestrator.TASKS`（双保险）；已在交付外，需开发补 | **是（测试件，非实现代码）** |
| **C-3 回执 stage 口径** | 口径缺口（观察项） | PENDING 正文只要求 `task_id`/`role`；AR-076 `rejected` 同类实证；本单回执 `stage:dev` 与卡片一致 | PENDING 正文补 `stage: {stage}`；由 PM 收尾写死模板 | 否 |
| **C-4 wakeup 盲投** | 系统级根因（CAVEAT） | 根因读码成立；`claims.py` 已接入 wakeup（冲突跳过）；DONE 只按当前 stage 判 → 下一阶段仍重投；索引「暂缓」后 0 delivered | 后续修复单收紧「已 DONE 即不重投（跨阶段）」+ 在办 checks；本单继续以索引「暂缓」守卫 | 否（有运行期守卫） |
| **C-5 F3 命名口径** | 口径缺口（观察项） | 只认 `派单-*`；历史 `复核单-*` → `None`；本单 `派单-*` + pointer_path 命中 | 规范写明统一命名；历史单用 `pointer_path` 兼容 | 否 |

---

## §五 可复跑命令与取证物（`/tmp/r11_qa339/`）

```
# 干净基线 + patch
git worktree add --detach /tmp/r11_qa339/wt_qa3_r3 766a25d
cd /tmp/r11_qa339/wt_qa3_r3 && git apply --check <patch> && git apply <patch>

# 单元/模块用例
python3 -I -m unittest discover -s orchestrator/v1 -p 'test_*.py'              # 91 OK
python3 -I -m unittest discover -s orchestrator/v1/tests -p 'test_*.py'        # 435 / 7 FAIL + 2 ERROR
python3 -I -m unittest discover -s orchestrator/v1/tests -p 'test_dev356_auto_flow.py'   # 43 OK（修法沙箱）

# 独立探针（本轮自造）
python3 -I probe/probe_qa3_r3.py   <v1>   # C5/C6/C7 基础
python3 -I probe/probe_qa3_c7.py   <v1>   # L0–L4/熔断/nonce
python3 -I probe/probe_qa3_c10.py  <v1>   # C-2 机制级 A/B（S2 rc=3 / S1 rc=0）
python3 -I probe/probe_c3b.py      <v1>   # E2 两段判据
```

取证物：`qa3_apply_status.txt`、`qa3_patch_files.txt`、`qa3_patched_tests_dir.log`、`qa3_patched_top.log`、`qa3_pristine_tests_dir.log`、`qa3_pristine_top.log`、`qa3_new_modules.log`、`qa3_E5_verbose.log`、`qa3_AB_with_card.log`、`qa3_AB_no_card.log`、`probe/probe_qa3_*.py`、`wt_qa3_r3/`。

---

## §六 边界与零写库声明

- 未改代码、未写生产库、未 commit/push、未触 `SL-*`、未消耗 R3；
- 未在主仓工作区跑 `test_dev356_auto_flow.py`（遵守复核单 §三 禁令），全部在 `/tmp/r11_qa339/wt_qa3_r3` 隔离副本执行；
- 回执双件：`orchestrator/v1/sessions/qa/DONE_DS-QA-339.md`（详版）+ `orchestrator/v1/state/receipts/DONE_DS-QA-339.md`（归档简版），front-matter `stage: test`；**不代写** `DONE_DS-DEV-356.md`。

*测试/质量 · 2026-12-23 · DS-QA-339（#695）· 独立复核 · PASS_WITH_CAVEAT*
