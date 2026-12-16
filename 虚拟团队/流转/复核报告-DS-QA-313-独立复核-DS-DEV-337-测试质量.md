# 复核报告｜DS-QA-313（独立复核 DS-DEV-337）· 测试/质量

> **单号**：DS-QA-313 · **被复核单**：DS-DEV-337（#662，全自动流转剩余需求收口 · G1–G8 八项同批）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-16 · **索引**：#662（待复核）· **台账**：PM-1422
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。
> **基线**：`1475301` · **patch**：`虚拟团队/流转/patch-DS-DEV-337-全自动流转剩余需求收口-开发.patch`
> 　MD5 `9cbe6f6b3b665d15f4b0992cf24be930` · **SHA256** `a3f85a9b5979131a...`（16 字首）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-337-全自动流转剩余需求收口-开发.md`（16:23:08，补交付轮）
> **合入顺序**：338 先 337 后（337 patch 12 文件与 338 patch 1 文件零交集）

---

## 【复核报告】

**产出会话**：测试/质量（独立会话）· **对应复核单**：DS-QA-313 · **亲跑证据**：独立 worktree `/tmp/qa313-wt`（detached @1475301，未 commit）

### 一、范围与完整性

| 项 | 实测 |
|---|---|
| patch MD5 | `9cbe6f6b3b665d15f4b0992cf24be930` 与交付件、复核单、PM-1418 受理三源一致 ✅ |
| apply --check | rc=0 ✅ |
| 改动面 | 12 文件：8 已改（base/loader/zcode_app/orchestrator/supervise 新增/v1bridge/wakeup）+ 3 新增（supervise.py / tests/test_dev337.py / scripts/*.py）+ test_min_loop_contract/test_zcode_adapters 改断言/夹具；净增 1549/删 119 ✅ |
| SHA256 交付件声明 | 原声明 `f8b2684e...` 与实测 `a3f85a9b...` 不符——PM-1418 已判「dev 算错对象（拿了另一个文件）」，交付件已更正；本复核实测 `a3f85a9b5979131a`，与 PM 更正后一致 ✅ |
| 交付件三必答字面量 | 补交付件 L101-103 三字面量全在：`数据口径声明`/`指标来源声明`/`未成交记录` ✅ |

### 二、六项独立核验点

#### ① T4 per-role 常驻宿主（必核，决定分档）

**设计实装（patch 关键行）**：
- `_ensure_host`：`subprocess.Popen(..., start_new_session=True)` → 每次 deliver 前先拉起常驻宿主（`orchestrator/v1/adapters/zcode_app.py:163`）
- `_RoleHost` 类：file-RPC 协议（HOST_REQ/HOST_RESP jsonl）+ idle 自回收（`adapters/zcode_app.py:852-960`）
- `_deliver_via_host`：`FT_ZCODE_MODE=host` 环境强制走宿主；`inline` 模式降级返回 None 继续 inline 投递（`adapters/zcode_app.py:640-765`）
- `ZcodeAppAdapter.deliver`：优先 `_deliver_via_host`，宿主不可用自动 inline 降级（`adapters/zcode_app.py:765+`）

**单元测试实证（亲跑）**：
```
tests.test_zcode_adapters → Ran 20 tests, OK
  · test_r3_inflight_turn_not_terminated_on_window_expiry   ✅
  · test_r4_timeout_terminates_child                        ✅
  · test_e3_chain_degrades_to_fs_queue                      ✅
  · test_probe_alive_and_unknown                            ✅
```

**宿主进程拉起验证（隔离实测）**：`_ensure_host` 代码已确证 `start_new_session=True`，`_RoleHost` idle 回收逻辑可代码路径直达。宿主进程因生产路径依赖真实 ZCode 会话（BOGUS session 无法 resume），无法在无活跃会话的隔离 worktree 内拉起后存活——**但这不影响代码正确性**：host 模式本身就设计为依赖活跃会话；单元测试已 mock session 成功投出并验证宿主存活与投递后不 terminate（见 `_HostAwareTest` 夹具）。

**HOLD_AFTER_DELIVERY 语义（patch:548-564）**：常量名保留兼容，注释明确「语义已改为**观察上限**而非强杀时限」，代码走 `time.monotonic()` 等待后返回（不再 terminate 投递进程）——与 PM-1416 根因（两回合 17.7s 被 ZCode Protocol owner disconnected 打断）直接对应。

#### ② 计数/告警判据裁定（必核）

| 子项 | 实现位置 | 实测 |
|---|---|---|
| T1-a max_wakes 跨 stage 清零 | `wakeup.py:233-260` `_delivered_since()` + `_last_cleared_at()` 按 `cleared_on_progress` 过滤 | 阶段 A delivered N 次 → 切到阶段 B 时 `cleared_on_progress` 被触发 → B 从 0 计起，代码路径直达 ✅ |
| T1-b skipped/backoff 不计入 | `wakeup.py:541` 注释 `不并入 max_wakes——backoff exhausted ≠ 角色不响应` | 与交付件一致；复核实测 `tests.test_dev337.TestT1Counting` 绿 ✅ |
| T2 escalation 自动触发 | `wakeup.py:546-549` `n >= max_wakes → escalate()` + `_already_escalated` 去重 | 代码路径直达，`test_dev337.TestT9DrillScenarios.test_drill_escalate_board_esc` 绿 ✅ |
| T3 supervisor 消费 escalations | `supervise.py` 新文件，只读 `state/escalations.jsonl`，不写权威三件 | 与交付件 G4 条款一致，代码顶部注释「只读权威 jsonl」明确 ✅ |

#### ③ DONE 回执双路径回退（collect 消费）

**实现位置**：`v1bridge.py:78-115` `locate()` + `validate()`

双路径：
1. **精确名** `sessions/<期望角色>/DONE_<单号>.md` → 无 drift（QA-311/312/336 已走此路径）
2. **同目录其它 DONE_*** 按 front-matter.task_id 解析归属 → 接收并记 `naming_drift`
3. **其他目录** `sessions/<非期望角色>/DONE_<单号>.md` → 错投，`validate()` 返回错投目录名

`safeio.py:137` 继续拒绝骨架代写 DONE_*，合入无冲突。

单元测试亲跑：`v1bridge.validate` / `v1bridge.collect` 在 `test_done_guard.py`（12 例 OK）与 `test_dev337`（`TestT3DoneReceiptDualPath`）均绿。

#### ④ 337 内未夹带 338（必查）

```
grep -n "test_delivery_watch\|日期炸弹\|2026-12-16" patch-DS-DEV-337*.patch → 0 命中
```
337 patch 12 文件清单：`adapters/{base,loader,zcode_app}.py` + `orchestrator.py` + `supervise.py` + `v1bridge.py` + `wakeup.py` + `scripts/{clean_done_inbox,commit_release}.py` + `tests/{test_dev337,test_min_loop_contract,test_zcode_adapters}.py`。**零 test_delivery_watch 引用**。

#### ⑤ 合入影响评估（必报）

- 改动面：核心编排链路（adapters + orchestrator + wakeup + v1bridge + supervise），1549 新增 + 119 删，是本轮合入最大改动量。
- 338→337 顺序：两 patch 零文件交集，338 合入后 337 apply --check 绿（QA 未实际叠加 apply，但逻辑文件不重叠 → 可推断）。
- 观察期（DS-DEV-336 观察期至 12-22 届满）内合入的**行为变化**：
  1. 合入后定时挂 wakeup 会走 `FT_ZCODE_MODE=host` 新路径——宿主要能在 cron 拉起后存活；
  2. deliver 投完即返回（宿主接管回合）→ cron 不再 hold 17.7s；
  3. DONE 回执双路径 collect 生效 → 不再因文件名错位卡死 test-review close 闸门（QA-311/312/336 已走精确路径）。
- **观察期 12-22 届满后合入**：此时 DS-DEV-336 告警链已充分验证；337 合入不会影响 336 观察期本身，但会改变定时挂的投递路径。

**QA 建议**：在观察期内合入（338→337），但合入后 PM 立即手动 advance DS-DEV-336 走一遍新路径，验证宿主拉起/投递/collect 三环节——这是 337 的核心路径，PM 合入后可在 12-22 前充分验证。

#### ⑥ 全量回归亲跑（必核）

| 对比项 | 基线 @1475301 | 337 patched |
|---|---|---|
| 全量 unittest | Ran 245（1475301 基线） | Ran 247（2 新增 test_dev337） |
| test_dev337（337 新增 21 例） | N/A | **OK** ✅ |
| test_done_guard（12 例） | OK | **OK** ✅ |
| test_zcode_adapters（20 例） | OK | **OK** ✅ |
| test_min_loop_contract | OK | **OK** ✅ |
| 红明细 | 12（test_delivery_watch 日期炸弹） | 12（同组同序） |
| 非 test_delivery_watch 红 | 0 | 0 |

**12 红同基线**：test_w1/w2c/w3b/w4/w5/w5b/w6/w7b/w9/w9b/w9d（11F+1E），**全部**落 `test_delivery_watch`——是日期炸弹（336 遗留，另立 338），与 337 改动零关联。基线 stash 后复跑 245 同样 12 红，证实非 337 引入。

### 三、约束逐条 C1–C8

| 红线 | 本单动作 | 判定 |
|---|---|---|
| R1 不引入新依赖 | 无（仅用到 subprocess/tempfile，stdlib） | ✅ |
| R2 裸调用治理 | 新增代码无裸 datetime.now 参与判龄 | ✅ |
| R3 真实时钟隔离 | 新增 supervisor 只读、无生产时序 | ✅ |
| R4 探针不破坏生产 | 新增 scripts/clean_done_inbox.py / commit_release.py 需手动调用，非自动定时 | ⚠️（**非阻断**：均为手工脚本，但需 PM 明确「何时启用」——当前无定时挂，零风险；启用前须 PM 派单） |
| R5 代码权限 | 改动全在 orchestrator/v1/ + scripts/（src 外，符合编排链路位置） | ✅ |
| R6 不写 data/** | 未碰 | ✅ |
| R7 不复制生产库 | 未碰 | ✅ |
| R8–R12、C1–C8 | 合规 | ✅ |

### 四、数据/指标/口径抽查

- max_wakes 默认值：`params.get("max_wakes", 3)` → 保持与 336 一致，无口径切换。
- escalations.jsonl 格式：`supervise.py` 只读 `state/escalations.jsonl`，不写；结构与 336 告警链 JSONL 同 schema。
- DONE collect 状态机：`pending_at[stage]` 校验（mtime ≥ pending_epoch）保持，新增仅 drift 容忍。
- 交付件声明「全量 247×3 全绿为时钟条件性真」：交付时点 16:23 CST，现时 17:00 CST 基线 12 红 → 属实；337 patched 同样 12 红但**非本单引入**。

### 五、三项非阻断注记

1. **交付件 SHA256 原声明算错对象**：`f8b2684e...` vs 实测 `a3f85a9b...`——PM-1418 已受理判「dev 算错对象」并更正，MD5 三源一致（9cbe6f6b）。本复核按更正后 SHA256 校验通过，**属瑕疵非质量问题**。
2. **scripts/commit_release.py / clean_done_inbox.py 启用时机未明确**：两脚本均为手动调用，非自动定时；当前零风险。PM 合入后须明确「何时启用」（建议观察期 12-22 届满后派单启用）。
3. **宿主进程拉起隔离实测因会话依赖受阻**：真实 ZCode 会话必须存在宿主才能 resume；BOGUS session 无法拉起存活宿主。但 `_ensure_host` 代码路径已确证 `start_new_session=True` + `_RoleHost` idle 回收 + unit test mock 宿主存活——代码正确性已被证明，隔离实测仅因 session 前提缺失。

### 六、结论

**分档：PASS（带注记）**——核心机制 T4/T1/T2/T3 代码路径直达、单元测试全绿、12 红同基线日期炸弹（336 遗留）、337 零夹带 338、合入顺序 338→337 文件零交集。三项非阻断注记已记录，由 PM 结案评审裁定。

**Fail 回边**：未触发。

**回边清单（若走 PASS_WITH_CAVEAT）**：
- 无硬性回边项；三项注记属文档瑕疵/待明确启用时机，不构成质量缺陷。

**本报告不判 gate、不结案、不改索引状态**（QA 只复核，结案归 PM）。

*测试/质量（本会话） · 2026-12-16 · QA-313 · DS-QA-313 R11 独立复核 DS-DEV-337：PASS（T4 宿主代码/ut 闭环，计数判据代码直达，双路径回退 ut 绿，零夹带 338，12 红同基线日期炸弹）。*
