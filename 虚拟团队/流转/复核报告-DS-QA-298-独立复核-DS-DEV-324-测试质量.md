# 复核报告：DS-QA-298 · 独立复核 DS-DEV-324（写回模块测试质量清理）

【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-324 ｜ 对应复核单：`虚拟团队/流转/复核单-DS-QA-298-独立复核-DS-DEV-324-测试质量.md` ｜ 本报告 mtime：2026-12-14 10:12 CST

**结论：PASS**（E1–E6 正向门槛全部独立实证通过；R1–R5 反例门槛全部独立实证通过；PM 粗评结论可采信）

---

## 〇、复核执行摘要

| 项 | 内容 |
|---|---|
| 复核单 | `复核单-DS-QA-298-独立复核-DS-DEV-324-测试质量.md`（R11 代码类 · 测试质量清理） |
| 上游交付 | `交付-DS-DEV-324-写回模块测试质量清理-开发.md` + `DS-DEV-324.patch`（MD5 `ffef468d1f7fe629f59e34dc2edd00e9`） |
| 上游粗评 | `粗评-DS-DEV-324-写回模块测试质量清理-PM.md`，结论 PASS |
| 基线 | `3d2a99e`（PM-1361 DS-DEV-318 结案补记），QA 自建 worktree `/tmp/qa298-review` |
| 复核方工作区 | `/tmp/qa298-review`（`git worktree add --detach 3d2a99e`，非开发 worktree `/tmp/dsdev324-wt`，非 PM worktree `/tmp/pm324-check`） |
| 取证目录 | `/tmp/qa298-evidence/`（脚本 + 输出，不进 git、不进 `data/`） |
| 结论 | **PASS** |

**独立性声明**：以下所有命令均为 QA 本会话在自有 worktree 中重跑，未采信开发/PM 自述；交付件证据矩阵中的 `data/dsdev324/` 取证件仅作为对照参考，不作为本报告的判定依据。

---

## 一、纲领与开工自检

按会话启动模板读毕：`纲领/00-术语表.md`、`纲领/01-状态与流程定义.md`、`纲领/05-公共条款.md`、`agents/tester.md`（角色定义文件名为 `tester.md`，非 `测试质量.md`）。

纲领版本核验（`纲领/08` §五，防读到旧版）：

```
$ cd 虚拟团队/纲领 && sha256sum *.md
ab562d3e...  00-术语表.md
9435ce37...  01-状态与流程定义.md
...
b7a63ecd...  VERSION.md
```
9 份指纹与 `VERSION.md` 登记一致 ✅。

开工自检 `python3 scripts/doc_maintenance_check.py`（只读）结果：
- 【1 索引漂移】⚠️ 根目录活跃文件登记 2275 / 实际 2294（差 +19）
- 【2 归档积压】ℹ️ 规模事实，非本周新增
- 【3 台账新鲜度】✅ 末回合 2026-12-14
- 【4 备份与 git 同步】⚠️ 最近备份 2026-12-11；本地工作区 124 处未提交改动
- 【5 纲领版本】✅ 一致

**判定**：两项 ⚠️ 均为复核开始前已存在的仓库状态（124 处未提交改动含 PM-1363 已提交的 40+ 个 `orchestrator/v1/tasks/done/*.json` 修改），**非本单引入，非阻断**，纳入状态回报但不影响本单判据。

---

## 二、流程与单号合规（R11 前置门）

| 检查项 | 结果 | 依据 |
|---|---|---|
| 单号归属 | ✅ 合规 | `DS-QA-298` 属测试质量段，QA 可承接（公共条款 §八） |
| 流程顺序 | ✅ 合规 | 派单(①)→执行(②)→受理检查(③)→粗评(④ PASS)→独立复核(⑤)；粗评在复核之前，符合 `纲领/01` §三 统一顺序 |
| 索引状态 | ✅ 一致 | #649 `DS-DEV-324` 状态列=「待复核」，与复核单已派发状态一致 |
| 复核单 mtime 时序 | ✅ 合规 | 复核单 `09:38` > 交付件 `07:26` / patch `07:24` / 粗评 `09:36`（R11.1） |
| 复核报告 mtime 时序 | ✅ 合规 | 本报告 mtime 晚于复核单与交付件（R11.1） |
| 三读一核 | ✅ 一致 | 索引行 #649 / 交付件 / patch 三源一致 |

---

## 三、E1–E6 正向门槛（QA 独立重跑）

### E1 · O1 自反断言修复（`test_writeback.py`）

**交付件改动**：E2 断言 `assertEqual(lines[:4], lines[:4])` → `assertEqual(lines[:-1], self.flow0_text.splitlines())`（对照写前基线）；E6 断言 `md5(sl_idx) vs md5(sl_idx)` → `md5(sl_idx) vs sl_idx0`。

**QA 独立实证**（`/tmp/qa298-evidence/o1_r1_assertion.py`，Ran 3 tests OK）：

```
test_r1a_fixed_assertion_detects_tamper ... ok   # 修复断言检出篡改 → FAIL（有校验力）
test_r1b_selfref_ignores_tamper      ... ok   # 旧自反断言同篡改仍绿（恒真漏检）
test_e6_sl_rejection_untouched       ... ok   # E6 区块拒绝后索引文件逐字节不变
```

场景：沙箱流水（表头 + 1 历史行）→ `writeback_close` 追加 1 行 → 人为把历史行日期 `2026-12-12` 篡改为 `2026-99-99` → 分别用修复断言与旧自反断言复跑。

**判定：通过。** 修复后断言具备校验力（R1a FAIL），旧自反断言恒真漏检（R1b 绿）——修复必要且有效，与交付件声明一致。

### E2 · O2 幂等扫描（`writeback.py::_flow_last_done`）

**交付件改动**：末行判断 → 全行扫描 + 格级判据（`cells[1]` 含 tid 且 `cells[2].endswith(CLOSE_WORD)`）。

**QA 独立实证**（`/tmp/qa298-evidence/o2_idempotency.py`，Ran 3 tests OK）：

```
test_r2_trailing_other_task_close_row ... ok   # 末行他单结案行 → 不重复追加，md5 不变
test_r2b_old_impl_would_append        ... ok   # 旧末行判据在此夹具下误判未结案（修复必要性）
test_r3_rollback_row_not_misjudged    ... ok   # 回退行不误判，索引状态格仍写回结案
```

R2 夹具：本单 close 一行 → 追加他单结案行 `DS-DEV-319 / #998 | 待复核 → 结案` → 重复 close 本单。结果 `_flow_last_done=True`、`flow_appended=False`、流水 md5 不变、本单「→ 结案」行 count=1。

R3 夹具：本单 close 一行 → 追加同单回退行 `结案 → 执行中` → 索引改回执行中 → 再次 close。结果 `index_changed=True`、`flow_appended=False`、流水 md5 不变、状态格写回 `**结案**`。

**判定：通过。** O2 契约「每单流水至多一行「→ 结案」行」已固化；全行扫描判据不被末行他单行压制，回退行不误判。

> ⚠️ **复核过程记录（非阻断）**：初版 QA 实证脚本中 R2/R3 两处断言因快照时序错误（`md5_before` 取在夹具写入之前）FAIL，属 QA 自身测试逻辑缺陷，非交付件问题；修正快照时序后全绿。已如实记录，不掩盖。

### E3 · O5 流水日期口径（`writeback.py::_flow_row`）

**交付件改动**：`datetime.now(timezone.utc).strftime('%Y-%m-%d')` → `datetime.now().astimezone().strftime('%Y-%m-%d')`（仅日期列；`now_iso()` 等 ISO 时间戳仍 UTC）。

**QA 独立实证**（`/tmp/qa298-evidence/o5_date_locale.py`，Ran 5 tests OK）：

```
test_r4a_old_implementation_utc_date   ... ok   # 旧表达式 → 2026-12-13（UTC 错位）
test_r4b_new_implementation_local_date ... ok   # 新实现   → 2026-12-14（本地，正确）
test_r4c_iso_timestamp_still_utc       ... ok   # now_iso() = 2026-12-13T16:30:00Z（仍 UTC）
test_r4d_real_local_date_matches_system... ok   # 流水日期列 = 系统 date +%F = 2026-12-14
test_r4e_existing_rows_byte_unchanged  ... ok   # 幂等 close 不改动流水，历史行逐字节保留
```

冻结时刻 `2026-12-13T16:30:00Z`（Asia/Shanghai 本地 = 2026-12-14 00:30），跨日暴露 UTC/本地差异。

> ⚠️ **复核过程记录（非阻断）**：R4a 初版试图通过 `mock.patch.object(writeback.dt, ...)` 复现旧实现，但 `writeback` 模块直接 `from datetime import datetime, timezone`（无 `dt` 属性）且新旧差异在调用处（有无 `.astimezone()`），patch 无法复现；改为直接求值旧表达式 `FROZEN_UTC.strftime('%Y-%m-%d')`。已如实记录。

**判定：通过。** 日期列本地化正确，ISO 时间戳仍 UTC，未污染既有行。

### E4 · 317-C1 k5 时序判据

**交付件改动**：`os.utime(done, None)` → `os.utime(done, (pending_at + 1, pending_at + 1))`，仅测试侧。

**QA 独立实证**：

```
# 连跑 10 次（patched worktree）
1 1 1 1 1 1 1 1 1 1        # 10/10 OK
# E5 四套件（patched）
Ran 73 tests in 1.432s     OK
```

**判定：通过。** k5 连跑稳定，无 flaky。

### E5 · 回归 + 核心零改动

**QA 独立实证**（基线对照，排除「本来就这样」）：

| 套件 | 基线 `3d2a99e`（未打 patch） | patch 后 | 结论 |
|---|---|---|---|
| 四套件回归 | `Ran 73 tests in 1.054s OK` | `Ran 73 tests in 1.432s OK` | 无回归 ✅ |
| k5 ×10 | 10/10 OK | 10/10 OK | 无退化 ✅ |

核心零改动（`git diff --stat` 对 6 核心文件 + `orchestrator.py` + `proto/`）：**空（0 字节）** ✅。

### E6 · patch 可套用

**QA 独立实证**（在**全新** worktree 上重做，排除开发 worktree 残留影响）：

```
$ git worktree add --detach /tmp/qa298-review 3d2a99e
$ git apply --check DS-DEV-324.patch    # rc=0
$ git apply DS-DEV-324.patch            # rc=0
$ git diff --stat
 orchestrator/v1/tests/test_min_loop_contract.py |  8 +++++++-
 orchestrator/v1/tests/test_writeback.py         |  9 ++++++---
 orchestrator/v1/writeback.py                    | 19 ++++++++++++++-----
 3 files changed, 27 insertions(+), 9 deletions(-)
```
与交付件声明的 diff stat **完全一致** ✅；patch MD5 `ffef468d1f7fe629f59e34dc2edd00e9` 与交付件声明一致 ✅。

---

## 四、R1–R5 反例门槛（QA 独立实证）

### R1 · 自反断言无效性

| 变体 | 造法 | QA 实证结果 |
|---|---|---|
| A | 篡改流水前部 + 修复断言 | **FAIL**（检出篡改，断言有校验力） |
| B | 同篡改 + 断言退回自反式 | **绿**（恒真漏检，旧断言无效） |

输出见 `out_o1_r1_assertion.txt`（R1a/R1b）。**修复必要性成立。**

### R2 · 末行他单结案行夹具 + 重复 close

```
_flow_last_done=True；flow_appended=False；流水 md5 不变；本单「→ 结案」行 count=1
```
输出见 `out_o2_idempotency.txt`（R2）。**幂等成立。**

### R3 · 同单回退行夹具

```
回退行 cells[2] = "结案 → 执行中"（不以「结案」结尾）→ _flow_last_done 不误判
index_changed=True（索引状态格再次写回结案）；flow_appended=False；流水 md5 不变；count=1
```
输出见 `out_o2_idempotency.txt`（R3）。**回退行不误判、索引状态格正常写回。**

### R4 · TZ=Asia/Shanghai + 冻结 UTC 时刻对照

| 实现 | 日期列 | 判定 |
|---|---|---|
| 旧 `datetime.now(timezone.utc)` | `2026-12-13` | UTC 错位（缺陷在案） |
| 新 `datetime.now().astimezone()` | `2026-12-14` | 本地正确 ✅ |
| `now_iso()` | `2026-12-13T16:30:00Z` | 仍 UTC ✅ |
| 系统 `date +%F` | `2026-12-14` | 与流水日期列一致 ✅ |

输出见 `out_o5_date_locale.txt`（R4a–e）。**口径修复正确。**

### R5 · mtime 时序判据端到端

**QA 独立实证**（`/tmp/qa298-evidence/r5_mtime_e2e.py`，Ran 2 tests OK）：

```
[R5] mtime=1797213795 < pending_epoch=1797213795.0175588 → 拒收：['mtime 早于 PENDING 投递时刻（时序倒挂）→ 拒收']
[R5] mtime=1797213795 >= pending_epoch=1797213794.9818077 → 放行
```

场景：`check` 态单 advance 投 PENDING（`pending_at[check]` 由 `orchestrator.ensure_pending` 从盘上重读登记，亚秒）→ 落盘 DONE → `os.utime(done, (mtime, mtime))` → advance 二次校验收回。

- 同秒截断 `mtime = int(pending_at)` → 拒收，`state` 停在 `check`，拒收原因含「时序倒挂」
- `mtime = int(pending_at) + 1` → 放行，推进到 `pm-review`，`pm_step=accept`

**前置核**：`STAGE_ROLES = ("check", "dev", "test")`（`orchestrator.py:56`），`check` 确属有 DONE 的阶段，`pending_at["check"]` 由 advance 真实登记——k5 用例取 `self.card("DS-DEV-901")["pending_at"]["check"]` 合法，非虚构键。

**生产判据零触碰核**：`git diff -- v1bridge.py` 为空；`v1bridge.py:101` `done.stat().st_mtime < pending_epoch` 一字未动 ✅。

**判定：通过。** 判据能暴露时序倒挂，`+1` 非侥幸通过。

---

## 五、范围外事项核（派单 §三-B 第 7 项）

| 项 | QA 核实 | 判定 |
|---|---|---|
| K2 同构 `os.utime(done, None)`（`test_min_loop_contract.py:149`）未改 | 实测该行仍为 `os.utime(done, None)`；全文件仅两处 `os.utime(done, ...`：`:149` K2（未改）、`:191` k5（已改 `pending_at+1`） | ✅ 属派单范围界定（§二 明确只改 k5），非遗漏 |
| R4 未在真实跨日时刻守机实测 | 交付件已如实登记；QA 以 TZ+冻结时刻模拟覆盖，证据充分 | 非阻断 |
| 真实索引/流水/台账仅只读基线对照 | 测试全走 tempfile 夹具；`test_e5_ledger_untouched` 核真实台账 md5 不变 | 符合测试质量清理单性质 |

---

## 六、红线与约束逐条核对

| 编号 | 释义 | 核对结果 |
|---|---|---|
| R1 | 禁造数 | ✅ 未触碰。未动任何数据清洗/填充/复权逻辑，未写库；`data/` 仅新增取证目录 `/tmp/qa298-evidence/`（不进 git） |
| R2 | 滑点显式 | N/A（无回测改动） |
| R3 | 迭代轮数受控 | N/A |
| R4 | 盘后实时共用 `indicators/` | N/A（未动 `indicators/`） |
| R5 | 双管线口径一致性 | ✅ 未触碰；`_flow_row` 仅日期列口径变更，`now_iso()` 仍 UTC，无口径分歧 |
| R6 | 自定义因子上限 | N/A |
| R7 | 更正注记优先 | 已按 AGENTS.md §四 优先级处理 |
| R8 | 计划字段开仓前写入 | N/A |
| R9 | 未成交计入 IS | N/A |
| R10 | 模拟盘按正式标准 | N/A |
| R11 | 独立复核只能由测试/质量产出 | ✅ 本报告为测试/质量产出；`复核报告-` 前缀未被其他角色使用 |
| R11.1 | 首屏三要素 + mtime 时序 | ✅ 首屏含「产出会话：测试/质量」+ 复核对象 + 复核单；本报告 mtime 晚于复核单与交付件 |
| R12 | 策略线禁用 DS 前缀 | ✅ 本单 `DS-QA-298` / `DS-DEV-324` 均属系统线 |
| C1–C8 | 约束条款 | ✅ 未触碰；patch 不含 commit/push、不含 `data/` 写入、不含核心文件改动 |

---

## 七、功能与测试

- **用例通过率**：100%（四套件 73/73；QA 独立实证 13/13）
- **全量测试**：已跑。`tests.test_writeback` + `tests.test_min_loop_contract` + `tests.test_adapters` + `test_done_guard` → Ran 73 OK（基线同）
- **功能缺陷**：无。O1/O2/O5/317-C1 四类修复均经反例证实有效，无新增缺陷，无回退
- **数据抽查**：N/A（本单不涉数据落库）
- **指标抽查**：N/A（本单不涉指标计算）
- **口径校验抽查**：N/A（本单为写回模块，非数据口径）

---

## 八、复核过程记录（QA 自身失误，如实披露）

以下为 QA 实证脚本自身缺陷，**非交付件问题**，已修正并重跑全绿：

1. **O2 脚本 R2**：`md5_before` 快照取在「追加他单结案行」之前，md5 差值实为夹具写入所致 → 修正为追加后快照。
2. **O2 脚本 R3**：断言 `_flow_last_done(...) is False` 误设——回退行追加后本单早先的结案行仍使函数返回 True（该单确实结过案，符合契约）；改为逐格核对回退行 `cells[2]` 不以「结案」结尾，并校验不重复追加。
3. **O2 脚本 R3**：`flow_md5_before` 快照取在追加回退行之前 → 修正为追加后快照。
4. **O5 脚本 R4a/R4b/R4c**：`mock.patch.object(writeback.dt, ...)` 抛 `AttributeError`——`writeback` 直接 `from datetime import datetime, timezone`，无 `dt` 属性；且新旧差异在调用处（有无 `.astimezone()`），patch 无法复现旧实现 → R4a 改为直接求值旧表达式，R4b/R4c 改用最小替身类绑 `writeback.datetime`。
5. **O5 脚本 R4e**：`before` 快照取在 `writeback_close` 之前 → 修正为追加结案行后快照（校验幂等 close 不再改动）。
6. **R5 脚本**：`pending_at` 在 advance 前读取为 `None`（`pending_at` 由 `ensure_pending` advance 时从盘重读登记）→ 改为 advance 后读取。

以上六处均为 QA 自检发现并修正，修正后全绿；保留此记录供 PM/监督复核 QA 自身工作质量。

---

## 九、结论

**PASS。**

- E1–E6 正向门槛全部独立实证通过（四套件 73 OK、基线对照无回归、k5 10/10 稳定、patch 可套用且 MD5 与声明一致、核心零改动）。
- R1–R5 反例门槛全部独立实证通过（旧自反断言恒真漏检、末行他单行不压制幂等、回退行不误判、UTC 跨日错位、mtime 同秒截断拒收/+1 放行）。
- O1/O2/O5/317-C1 四类修复均经反例证实有效，无新增功能缺陷，无红线触碰。
- 范围外事项（K2 同构未改、R4 未守机实测、真实数据未演练）已核实属派单范围界定，非本单遗漏，非阻断。

**下一步**：结案评审（预取 PM-1364）→ 入库。

> 注：本结论为测试/质量独立复核结论，**不等于** PM 粗评、不等于入库签字、不等于已入库。入库由 PM 按 `纲领/05-公共条款.md` §二 统一执行。

---

*测试/质量 · 2026-12-14 · DS-QA-298 · PASS*
