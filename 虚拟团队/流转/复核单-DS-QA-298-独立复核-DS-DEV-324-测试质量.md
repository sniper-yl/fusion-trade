# 派单：DS-QA-298 · 独立复核 DS-DEV-324（写回模块测试质量清理）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-298（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（代码类 · 测试质量清理：断言修复 + 幂等 + 日期口径 + 时序判据）
**上游**：DS-DEV-324（#649，PM-1363 派单；交付 2026-12-14 07:26）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-324-写回模块测试质量清理-开发.md` + `流转/DS-DEV-324.patch`（5445 B · MD5 `ffef468d1f7fe629f59e34dc2edd00e9`）+ 取证件 `data/dsdev324/`（13 项，含 R1 变体 A/B、R1_R5 汇总、E4 连跑、E5 before/after/final、diff_stat）
- **PM 粗评结论**：PASS（`流转/粗评-DS-DEV-324-写回模块测试质量清理-PM.md`，PM 亲跑受理检查通过）
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**，结论必须附你自己重跑的命令与输出

## 二、判据（取源派单 §三-A / §三-B 原文）

### 正向门槛
- **E1** O1 自反断言修复：`test_writeback.py` E2 断言 `assertEqual(lines[:4], lines[:4])` → 对照写前基线；E6 断言 `md5(sl_idx) vs md5(sl_idx)` → 对照写前 `sl_idx0`；R1 变体 A（篡改流水前部 + 修复断言 → FAIL）证明断言有校验力。
- **E2** O2 幂等扫描：`writeback.py::_flow_last_done` 改为扫描本单全部流水行，契约「每单流水至多一行「→ 结案」行」；R2（末行他单结案行夹具 + 重复 close → 不重复追加、md5 不变）、R3（回退行 `结案 → 执行中` 不误判、索引状态格仍正常写回）。
- **E3** O5 流水日期口径：`_flow_row` 日期列 `datetime.now(timezone.utc)` → `datetime.now().astimezone()`（本地化）；R4（TZ=Asia/Shanghai + 冻结 UTC 时刻对照）证实旧版 UTC 错位、新版本地正确，仅日期列、ISO 时间戳仍 UTC。
- **E4** 317-C1 k5 时序判据：`test_min_loop_contract.py` k5 用例 `os.utime(done, None)` → 显式 `(pending_at + 1, pending_at + 1)`，仅测试侧；`v1bridge.py:101` 生产判据一字未动；k5 连跑 10 次全 OK、R5 端到端变体（`int(pending_at)` 同秒截断 → FAIL）。
- **E5** 回归：`tests.test_writeback` + `tests.test_min_loop_contract` + `tests.test_adapters` + `test_done_guard` 全绿（PM 亲跑 Ran 73 OK）；核心六文件 + `orchestrator.py` + `v1bridge.py` + `proto/` `git diff` 为空。
- **E6** patch 可套用：`git apply --check` + `git apply` rc=0，MD5 与交付件声明一致，仅命中声明三文件。

### 反例门槛
- **R1** 自反断言无效性：变体 B（断言退回自反式 + 同篡改）→ 恒真漏检绿，证明旧断言无效、修复必要。
- **R2** 末行他单结案行夹具 + 重复 close → `_flow_last_done=True`、`flow_appended=False`、流水 md5 不变，不重复追加。
- **R3** 同单回退行（`结案 → 执行中`）夹具 → 回退行不误判、不重复追加结案行、索引状态格仍正常写回结案。
- **R4** TZ=Asia/Shanghai + 冻结 UTC 时刻对照 → 旧版日期列 UTC 错位、新版本地正确，其余四列不变。
- **R5** mtime 时序：`v1bridge.validate` mtime 截断到整秒 vs `pending_at+1`；k5 变体 mtime=`int(pending_at)` 同秒截断 → 拒收（时序倒挂），+1 → 放行。

## 三、必须独立实证（不采信自述）

1. 在**你自己的干净 worktree**（基线 `3d2a99e`）`git apply --check` + `git apply` 本 patch，重跑四套件（`tests.test_writeback tests.test_min_loop_contract tests.test_adapters test_done_guard`，预期 Ran 73 OK）+ k5 用例连跑 10 次（预期全 OK）。
2. **O1 断言校验力独立实证**：在你的 worktree 里构造「篡改流水前部」场景，分别用修复断言与自反断言复跑，核修复断言 FAIL、自反断言绿（证明修复有效、旧断言无效）。
3. **O2 幂等独立实证**：构造末行他单结案行夹具 + 重复 close，核 `_flow_last_done` 返回、流水不重复追加（md5 不变）、本单「→结案」行 count=1。
4. **O5 日期口径独立实证**：TZ=Asia/Shanghai + 冻结 UTC 时刻，核新流水行日期列=本地今天、既有行逐字节不变、ISO 时间戳仍 UTC。
5. **317-C1 生产判据零触碰核**：`git diff` 核 `v1bridge.py` 一字未改；核 k5 改动仅在测试侧、`os.utime` 显式 `pending_at+1`。
6. **核心零改动核**：patch 内不得含核心六文件（safeio/state_map/v1bridge/three_read/heartbeat/sign_gate）/ `orchestrator.py` / `proto/` 改动；不得含 commit/push。
7. **范围外事项核**：K2 用例（`test_min_loop_contract.py:149`）同构 `os.utime(done, None)` 未改——派单 §二 明确只改 k5，核属派单范围界定非遗漏。

## 四、约束

- 只读复核，**禁改交付代码**、禁 commit/push（结案批次由 PM 统一做）。
- 禁替开发补交付件；禁代写 DONE 回执；`复核报告-*.md` 是你唯一合法产出。
- 复核报告 mtime 必须晚于本复核单与交付件（R11.1）。

## 五、产出

- 复核报告：`流转/复核报告-DS-QA-298-独立复核-DS-DEV-324-测试质量.md`，首屏含「产出会话：测试/质量」+ 复核对象 + 本复核单 + PASS/FAIL 结论
- 回执：`sessions/qa/DONE_DS-DEV-324.md`（front-matter：`task_id: DS-DEV-324` / `stage: test` / `role: qa`），由**执行方会话自己**落盘
- 结案评审（test-review/close）须对照本报告结论
