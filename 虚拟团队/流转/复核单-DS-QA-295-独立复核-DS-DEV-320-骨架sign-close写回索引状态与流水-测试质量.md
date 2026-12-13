# 派单：DS-QA-295 · 独立复核 DS-DEV-320（骨架 sign close 写回索引状态与流水）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-295（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（代码类 · 新增模块 + 骨架接线）
**上游**：DS-DEV-320（#648，PM-1356 派单；交付 2026-12-14 00:03）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-320-骨架sign-close写回索引状态与流水-开发.md` + `流转/DS-DEV-320.patch`（MD5 `8ebe74bf1ef39dc0255150c2a5159970`）+ `data/dsdev320/`（10 件取证日志 + `run_evidence_320.py`）
- **PM 粗评结论**：PASS_WITH_CAVEAT（`流转/粗评-DS-DEV-320-骨架sign-close写回索引状态与流水-PM.md`），C1–C5 非阻断项待你独立核
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**，结论必须附你自己重跑的命令与输出

## 二、判据（取源派单 §三-A / §三-B 原文）

### 正向门槛
- **E1** close 后索引状态写回：夹具索引中本单行状态格 = `**结案**`；该行其余列逐字节不变；其他行逐字节不变。
- **E2** close 后流水追加：流水末尾恰好多 1 行，五列齐全，单号/状态变化正确。
- **E3** 幂等：对已结案单重复执行写回 → 状态不变、流水不重复追加。
- **E4** 原子性：临时文件 + `os.replace`；中途失败目标原样、无 `.tmp` 残留。
- **E5** 台账零写入：`虚拟团队/05-台账.md` mtime/MD5 前后一致；代码路径无台账写入。
- **E6** SL 行拒绝：SL-* 行 → 拒绝留痕，策略线表逐字节不变。
- **E7** 回归：11 新用例 + 136 显式套件 + `selfcheck`/`board` 全绿；核心六文件 + `proto/` 零改动；平台专名/绝对路径 grep 零命中。

### 反例门槛
- **R1** 索引找不到该单行 → 非零报错 + 零改动，卡片不得静默 done。
- **R2** 重复写回已结案单 → 幂等、字节不变。
- **R3** 写目标误指 `虚拟团队/05-台账.md` → 拒绝 + `state/violations.jsonl` 留痕 + 台账零改动。
- **R4** 写目标为策略线行（SL-*）→ 拒绝 + 留痕 + 策略线表零改动。
- **R5** 模拟 `os.replace` 抛错 → 目标原样、tmp 清理、非零退出并留痕。

## 三、必须独立实证（不采信自述）

1. 在**你自己的干净 worktree**（基线 `7947cea`）`git apply --check` + `git apply` 本 patch，然后重跑 `python3 -m unittest -v tests.test_writeback`（预期 11 OK）与 136 项显式套件（预期 OK）。
2. root discover 的 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 须在**基线 worktree（无 patch）复证同败**，才可判「基线既有、非本单引入」。
3. 真实索引兼容性：核 `00-任务闭环索引.md` 无 CRLF、#648 行格位与 `_splice_status` 切分一致；`three_read.AUTHORITY["flow"]` 为目录。
4. 逐条核 PM 登记的 C1–C5：
   - C1 R3 实现用 `writeback._guard` 而非派单文本点名的 `safeio.guard_write`，行为是否等价（拒绝 + 留痕 + 零改动）；
   - C2 索引/流水非跨文件事务，失败面是否被 rc=1 + hold 兜住；
   - C3 测试是否向真实 `orchestrator/v1/state/violations.jsonl` 追加留痕（记录改动行数即可，不必阻断）；
   - C4 PM 曾出现 1 次无法复现的套件失败，你在独立环境连跑 ≥3 次显式套件确认是否复现；
   - C5 `_locate_row` 子串匹配在现网编号下有无实际误命中风险。
5. 零越权核：patch 内不得含纲领/台账/真实索引/真实流水/策略线表改动；不得含 commit/push。

## 四、约束

- 只读复核，**禁改交付代码**、禁 commit/push（结案批次由 PM 统一做）。
- 禁替开发补交付件；禁代写 DONE 回执；`复核报告-*.md` 是你唯一合法产出。
- 复核报告 mtime 必须晚于本复核单与交付件（R11.1）。

## 五、产出

- 复核报告：`流转/复核报告-DS-QA-295-独立复核-DS-DEV-320-骨架sign-close写回索引状态与流水-测试质量.md`，首屏含「产出会话：测试/质量」+ 复核对象 + 本复核单 + PASS/FAIL 结论
- 回执：`sessions/qa/DONE_DS-DEV-320.md`（front-matter：`task_id: DS-DEV-320` / `stage: test` / `role: qa`），由**执行方会话自己**落盘
- 结案评审（test-review/close）须对照本报告结论
