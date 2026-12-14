# 派单：DS-QA-299 · 独立复核 DS-DEV-325（基线失败对齐：权威文件写权契约）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-299（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（代码类 · 基线既有失败对齐 + 契约锁定，仅改测试不改实现）
**上游**：DS-DEV-325（#650，PM-1363 派单；交付 2026-12-14 07:22）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md` + `流转/DS-DEV-325.patch`（2866 B · MD5 `ad728173ef5b90ddad8d673e008dd2fc`）+ 取证件 `data/dsdev325/`（含 `run_r_counter.py` 探针 + 5 件日志）
- **PM 粗评结论**：PASS（`流转/粗评-DS-DEV-325-基线失败对齐权威文件写权契约-PM.md`，PM 亲跑受理检查通过）
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**，结论必须附你自己重跑的命令与输出

## 二、判据（取源派单 §三-A / §三-B 原文）

### 正向门槛
- **E1** 台账拒写：夹具 `05-台账.md` → `guard_write` 抛 `SafeWriteError` + violations 留痕（records=1）。
- **E2** 索引放行：夹具 `00-任务闭环索引.md` → `guard_write` 返回路径、不抛 `SafeWriteError`。
- **E3** 流水放行：夹具 `01-任务变更流水.md` → `guard_write` 返回路径、不抛 `SafeWriteError`。
- **E4** 用途边界断言：新增 `test_authority_whitelist_boundary`，白名单成员边界（索引/流水放行、台账拒写）锁定；实现现状（仅按文件名放行、内容未校验）显式标注「实现待加固」。
- **E5** 基线失败消除：`test_state_map` 修复前 Ran 16 failures=1（`SafeWriteError not raised`）→ 修复后 Ran 17 OK；root discover 修复前该项恒败 → 现 Ran 50 OK 零失败。
- **E6** 回归：`tests.test_adapters`(41) + `tests.test_writeback` + `tests.test_min_loop_contract` = Ran 61 OK；`test_done_guard` = Ran 12 OK；合计 73 全绿；核心六文件 + `proto` + `orchestrator.py` + `safeio.py` `git diff` 实测 0 行。
- **E7** patch 可套用：`git apply --check` + `git apply` rc=0，MD5 与交付件声明一致，仅命中 `test_state_map.py`（+26/−4）。

### 反例门槛
- **R1** 台账拒写 + violations 留痕：探针 op=r1_probe，沙箱 violations → 抛 `SafeWriteError` + records=1。
- **R2** `DONE_*` 拒写：对 `DONE_DS-DEV-052.md` 调 `guard_write` → 抛 `SafeWriteError`（代写禁令不变）。
- **R3** 内容校验边界：对索引/流水写非 status_word/flow_water 内容 → 断言按契约锁定成员边界并显式标注「实现待加固」，不静默放行；加固归另立单。
- **R4** 元验证：临时把 `test_authority_files_forbidden` 改回三文件一律拒写 → 该用例 FAILED（证明新断言非恒真/恒假），随后恢复修复版复跑 OK。
- **R5** 仓库外绝对路径：夹具路径指向 `/tmp/outside_repo_probe.json` → 抛 `SafeWriteError`（`relative_to` 检查对非白名单路径仍生效）。

## 三、必须独立实证（不采信自述）

1. 在**你自己的干净 worktree**（基线 `3d2a99e`）`git apply --check` + `git apply` 本 patch，重跑 `test_state_map`（预期 Ran 17 OK）、回归三件套 + `test_done_guard`（预期合计 73 OK）、root discover（预期 Ran 50 OK）。
2. **基线既有失败复证**：在**无 patch** 基线 worktree 复跑 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`，核同败（`SafeWriteError not raised`），证明该失败系基线既有、非本单引入。
3. **E1/E2/E3 独立实证**：用沙箱 V1_ROOT + 夹具，分别对台账/索引/流水调 `guard_write`，核台账抛错留痕、索引/流水返回路径不抛错。
4. **E4 契约锁定独立实证**：核 `test_authority_whitelist_boundary` 断言白名单成员边界（两文件放行、台账拒写），且实现现状标注「实现待加固」非静默放行。
5. **R4 元验证独立实证**：临时把断言改回旧三文件一律拒写形态，核该用例 FAILED（证明新断言有效、非恒真），随后恢复修复版复跑 OK。
6. **仅改测试不改实现核**：`git diff` 核 `safeio.py` 一字未改；核心六文件 + `proto` + `orchestrator.py` 零改动；patch 内不得含 commit/push、不得触台账/真实索引/真实流水。

## 四、约束

- 只读复核，**禁改交付代码**、禁 commit/push（结案批次由 PM 统一做）。
- 禁替开发补交付件；禁代写 DONE 回执；`复核报告-*.md` 是你唯一合法产出。
- 复核报告 mtime 必须晚于本复核单与交付件（R11.1）。

## 五、产出

- 复核报告：`流转/复核报告-DS-QA-299-独立复核-DS-DEV-325-测试质量.md`，首屏含「产出会话：测试/质量」+ 复核对象 + 本复核单 + PASS/FAIL 结论
- 回执：`sessions/qa/DONE_DS-DEV-325.md`（front-matter：`task_id: DS-DEV-325` / `stage: test` / `role: qa`），由**执行方会话自己**落盘
- 结案评审（test-review/close）须对照本报告结论
