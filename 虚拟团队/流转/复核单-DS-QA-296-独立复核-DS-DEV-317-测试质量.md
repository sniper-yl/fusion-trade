# 派单：DS-QA-296 · 独立复核 DS-DEV-317（自流转适配层 M3：wakeup.py 唤醒器）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-296（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（代码类 · 新增模块 + 骨架接线）
**上游**：DS-DEV-317（#645，PM-1359 派单；交付 2026-12-14 00:56）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-317-自流转适配层M3唤醒器-开发.md` + `流转/DS-DEV-317.patch`（MD5 `cd2e67f3bdeeb66619da95958b8888ea`，37337 B）+ `data/dsdev317/`（夹具、wakeup/escalations 前后副本、board 输出、命令日志、MANIFEST）
- **PM 粗评结论**：PASS_WITH_CAVEAT（`流转/粗评-DS-DEV-317-自流转适配层M3唤醒器-PM.md`），C1–C3 非阻断项待你独立核
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**，结论必须附你自己重跑的命令与输出

## 二、判据（取源派单 §三-A / §三-B 原文）

### 正向门槛
- **E1** hold 扫描 + 角色解析：4 类 hold（await_done@dev / await_sign@pm-review / await_done@test / drift）角色分别 dev/pm/qa/跳过；损坏 hold 跳过且不中断其他。
- **E2** 投递成功：假适配器链 [A(ok), B] → A 被调一次、B 零次；`wakeup.jsonl` 恰 +1 行，字段（单号/阶段/角色/通道/时间）齐全。
- **E3** 链式降级：A `retryable=False` → 立即调 B；全失败 → 记 failure、不抛异常、rc=0。
- **E4** 退避：注入时钟，窗口内零投递、跨窗口重投，`n` 递增。
- **E5** 升级 + board：达 `max_wakes` → `escalations.jsonl` +1 行、原因 `max_wakes`；`probe=needs_attention` → 原因 `needs_attention`；board 输出含 `esc=N`（无升级单不显示）。
- **E6** drift 不推送：零投递、零升级，仅 `skipped/drift` 审计记录。
- **E7** 回归：21 新用例 + 41 adapters 用例 + 显式套件；核心六文件 + `adapters/` + `proto/` 零改动；`orchestrator.py` 仅 `cmd_board`（≤10 行）；平台专名/绝对路径 grep 零命中。

### 反例门槛
- **R1** 损坏 hold（缺单号/非法类型/空文件）→ 跳过 + 留痕；其他照常；rc=0。
- **R2** 链全失败（含抛异常被基类转结果）→ 无异常上抛、无状态变更、rc=0、failure 落盘。
- **R3** 无写 `tasks/`、`state/hold/`、`DONE_*` 代码路径 → `test_done_guard` 复跑证明 DONE 代写被 `safeio` 拒绝。
- **R4** 同窗口重复运行 → 只投递 1 次（幂等）。
- **R5** `agents.yaml` 缺失/损坏/env 未注入 → 降级 `fs_queue` + 告警，rc=0，不崩。

## 三、必须独立实证（不采信自述）

1. 在**你自己的干净 worktree**（基线 `c0b5b8d`）`git apply --check` + `git apply` 本 patch，重跑 `tests.test_wakeup`（预期 21 OK）、`tests.test_adapters`（预期 41 OK）。
2. **E5 独立实证**：自行 seed 一条 `escalations.jsonl` 记录后跑 `board`，核目标卡片显示 `esc=N`、无升级卡片不显示；并核升级记录字段（task_id/stage/role/reason/wakes）。
3. **C1 偶发干扰**：PM 在显式套件中曾见 `test_min_loop_contract.TestMinLoop.test_k5_dispatched_must_move` 偶发失败（1/3 次，后续 10 次未复现；单跑 5/5 过、与 test_wakeup 组合 3/3 过）。请你独立连跑显式套件 ≥5 次，判断是否复现、是否本单引入（须在无 patch 基线同套件复证）。
4. **基线既有失败**：`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 须在无 patch 基线复证同败，才可判「基线既有、非本单引入」。
5. **零越权核**：patch 内不得含核心六文件/`adapters/`/`proto/`/纲领/台账/真实索引/真实流水/策略线表改动；不得含 commit/push。
6. 逐条核 PM 登记的 C1–C3（C1 偶发干扰、C2 `upgrade_after_min`/`digest_sec` 已加载未消费、C3 告警重复），确认是否非阻断。

## 四、约束

- 只读复核，**禁改交付代码**、禁 commit/push（结案批次由 PM 统一做）。
- 禁替开发补交付件；禁代写 DONE 回执；`复核报告-*.md` 是你唯一合法产出。
- 复核报告 mtime 必须晚于本复核单与交付件（R11.1）。

## 五、产出

- 复核报告：`流转/复核报告-DS-QA-296-独立复核-DS-DEV-317-测试质量.md`，首屏含「产出会话：测试/质量」+ 复核对象 + 本复核单 + PASS/FAIL 结论
- 回执：`sessions/qa/DONE_DS-DEV-317.md`（front-matter：`task_id: DS-DEV-317` / `stage: test` / `role: qa`），由**执行方会话自己**落盘
- 结案评审（test-review/close）须对照本报告结论
