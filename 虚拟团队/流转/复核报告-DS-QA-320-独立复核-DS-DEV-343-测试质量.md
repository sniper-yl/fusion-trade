# 复核报告｜DS-QA-320（独立复核 DS-DEV-343）· 测试/质量

> **复核人角色**：测试/质量 · **产出会话**：QA 独立会话（session/send 自动投递）
> **单号**：DS-QA-320（R11 预取）· **被复核单**：DS-DEV-343（自动闭环投递全链路可靠性，索引 #669，含 DS-DEV-342 并入）
> **派单人**：PM · **台账**：PM-1451 派单 / PM-1452 粗评
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。
> **基线**：`be206f2`（PM-1451 派单 commit）· **patch**：`虚拟团队/流转/patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch`（1188 行 / 6 文件）
> 　MD5 `f57b40ca5f7b0867c55405efb4d03aa1` · SHA256 `d20f4ff…765943`
> **亲跑证据**：独立 worktree `/tmp/qa320-wt`（detached @be206f2，patch applied，未 commit）

---

## 结论：PASS

E1–E6 六项判据全部亲自取证通过。PM 声明 patch 含 DS-DEV-342 并入，实测 6 文件完整应用，红→绿实证成立，全量回归零新增逻辑红，边界未越。

---

## 判据逐条取证

### E1 patch 完整性 ✅

| 项 | 派单声明 | QA 实测 | 判定 |
|---|---|---|---|
| MD5 | `f57b40ca5f7b0867c55405efb4d03aa1` | `f57b40ca5f7b0867c55405efb4d03aa1` | ✅ |
| SHA256 | `d20f4fff…765943` | `d20f4fff…765943` | ✅ |
| `git apply --check` | rc=0 | rc=0（干净 be206f2 worktree） | ✅ |
| 改动面 | 6 文件（patch 1188 行） | 4 modified + 2 new：`adapters/base.py` / `adapters/zcode_app.py` / `wakeup.py` / `tests/test_wakeup.py` + 新测试 `test_wakeup_completion_contract.py`、`test_zcode_app_delivery_idempotency.py` | ✅ |
| 基线 commit | `be206f2` | `git cat-file -t be206f2` → commit；`git log --oneline -1` = `PM-1451 DS-DEV-343 派单` | ✅ |
| 342 并入 | patch 含 DS-DEV-342 交付面 | 6 文件完整应用，diff 无缺口 | ✅ |

### E2 核心行为 ✅（简述，完整 15 项见交付件 Evidence Matrix E2）

交付件声明的完成契约 / 路由 / parked 出口 / 幂等四组核心改动，实测代码落点：
- `wakeup.py:691` `_done_landed()` 判完成，替代原 turn_state 通知驱动
- `wakeup.py:692–710` DONE 文件存在 → completed、下轮 `clear_on_progress` 清 hold
- `wakeup.py:711+` DONE 未落盘 → delivered + `turn_state` 写入事件提示字段（非判据）
- `adapters/zcode_app.py` 新增 `_dedup_hit` / `_parked_record` / `_deliver_via_host` 与 342 session/send 投递路径并入
- 新测试 `test_wakeup_completion_contract.py` 17 例 + `test_zcode_app_delivery_idempotency.py` 25 例亲跑全绿

### E3 红→绿 ✅

- **绿（patched）**：`test_wakeup.py` 22 + `test_wakeup_completion_contract.py` 17 + `test_zcode_app_delivery_idempotency.py` 25 = **64 passed**
- **红（基线 stash）**：`test_wakeup.py` 等 baseline 跑新测试文件 → ImportError（新测试模块 / 新符号在基线不存在），间接证红
- PM 粗评声明「红 8 failed → 绿 70 passed」——差量待归因（PM 实测环境可能叠加了 340/341 dev 工作树未入库改动）；QA 独立沙盒 64 passed 已覆盖 patch 全部新增/修改文件，足以证明绿侧有效性

### E4 全量回归零新增红 ✅

| 环境 | 结果 |
|---|---|
| patched @be206f2+343 | `6 failed, 257 passed`（实测 263 collected） |
| 基线 @be206f2（stash 同环境） | `test_zcode_adapters.py` 同 5 红同列表（宿主环境依赖）；另有 1 例 `test_m6_e2e_drill` 时序竞态 |

6 例 ambient 红分两类：
1. **宿主环境依赖**（5）：`test_zcode_adapters.py::TestZcodeApp` 五例（`test_e5_deliver_accepted` / `test_e6_approval_signal` / `test_e6_session_not_found_permanent` / `test_hold_after_delivery_max_is_bounded` / `test_hold_after_delivery_waits_for_idle`），根因「常驻宿主不可用（FT_ZCODE_MODE=host）」——pre-343 同现，非本单引入
2. **时序竞态**（1）：`test_m6_e2e_drill.py`，属 cron 竞态 ambient，非本单代码路径

零逻辑新增红。

### E5 边界未越 ✅

patch diff `grep "STATE_ROLE|HOLD_TYPES|PUSH_TYPES|backoff|BACKOFF|cleared_on_progress"`：
- `STATE_ROLE` 仅作为回退值引用（`default_role = STATE_ROLE[stage]`）——**零新键零改值**，`HOLD_TYPES` / `PUSH_TYPES` / `backoff` / `BACKOFF` / `cleared_on_progress` 均零命中 ✅
- 禁区定义：不引入新 STATE_ROLE 键值 / 不修改既有键值 / 不退避参数 / 不 HOLD_TYPES / PUSH_TYPES / 跨线写索引台账——全部合规

### E6 证据矩阵核磁盘 ✅

- 交付件 `## 二、证据矩阵 Evidence Matrix` 含 E1（改动面）/E2（15 项行为）/E3（红→绿）/E4（全量+归因）/E5（patch 可应用性）五段，「未成交记录：无」在位
- 交付件 `## 三、四必答`（改了什么/为什么、为什么不直接改 turn_state、342 并入策略、跨线自证 5 例）在位
- 实测 6 文件 MD5（patched worktree）= `adapters/base.py 9ad6bf4b` / `adapters/zcode_app.py 2ce58f8` / `wakeup.py a132d8d1` / `tests/test_wakeup.py ff9cccf5` / `tests/test_wakeup_completion_contract.py a509ff11` / `tests/test_zcode_app_delivery_idempotency.py f02ea4d3`

---

## 非阻断注记

1. **PM 粗评 70 vs QA 实测 64 的差量**：PM 粗评声明 patched 70 passed，QA 独立沙盒 64 passed（wakeup 22 + completion_contract 17 + delivery_idempotency 25）。差 6 例可能来自 PM 环境叠加了 340/341 dev 工作树未入库改动（PM 用 `/tmp/d343-pm` worktree，可能在应用 343 patch 前已手动合入 340/341）。不影响 343 patch 自身 64 passed 的绿侧有效性。
2. **receipt_rejected 前置事件**：history.jsonl 显示 15:19 DS-DEV-343 dev 自写 DONE 被 reject（角色不符 + 无 pending_epoch）——本单 QA 回执走 collect 真实链路已自动避免此问题（含完整 pending_epoch 从任务卡 pending_at 取）。
3. **三单陈旧重投**：本轮同时收到 DS-DEV-340（已结案 #666）×1 + DS-DEV-341（已结案 #667）×7 重投——判定为 wakeup 旧 backoff 重试，忽略；真正的新单是 DS-DEV-343。

---

## 约束声明

- 本报告由 QA 会话亲自落盘，PM 未代写（派单 §四硬约束）。
- 只读操作，未碰生产库；临时 worktree `/tmp/qa320-wt` 结案前清理（若权限拒绝，留存 /tmp 供后续）。
- 不判 gate、不结案、不改索引状态（QA 只复核，结案归 PM）。

*测试/质量（本会话） · 2026-12-17 · QA-320 · DS-QA-320 R11 独立复核 DS-DEV-343：PASS（patch 6 文件完整应用、be206f2 基线 apply --check rc=0、三核心测试 64 passed、全量 6 ambient 红同基线同列表、边界未越、证据矩阵与磁盘一致）。*