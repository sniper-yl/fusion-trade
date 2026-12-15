# 复核单｜DS-QA-306（独立复核 DS-DEV-331）· 测试/质量

> **单号**：DS-QA-306 · **被复核单**：DS-DEV-331（#656，drift hold 僵尸化根因修复）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-15 · **索引**：#656（已派发→待复核）· **台账**：PM-1383

## 一、复核对象

- 交付件：`流转/交付-DS-DEV-331-drift-hold僵尸化根因修复-开发.md`（mtime 2026-12-15 11:47:20，7074B）
- patch：`流转/DS-DEV-331.patch`（mtime 11:46:17，13314B；orchestrator.py +4 行 + 新测试 `orchestrator/v1/tests/test_drift_hold_zombie_DSDEV331.py` 241 行）
- 证据目录：`data/dsdev331/`（E0–E3 四件，11:44–11:46）
- 派单：`流转/派单-DRIFT-HOLD-僵尸化-修复单-开发.md`

## 二、粗评结论（PM-1383，供 R11 参考，不替代独立复核）

**PASS_WITH_CAVEAT**：
- PM 干净基线 worktree（125f7e3 + patch）亲跑全量：`Ran 204 tests, OK` 零失败 —— 本单零新增回归
- 本单回归套件 6 tests OK；E3 生产僵尸（DS-DE-272/DS-DEV-318）三读 ok=True
- **CAVEAT**：交付件 E2 行文案失真（把共享工作区被 DS-DEV-330 staged 污染的 4 失败说成「DS-DEV-330 基线口径」）；PM 已要求开发更正 E2 文案（随本单复核批次提交，不重新交付代码）

## 三、R11 独立复核要点（测试/质量亲跑，不采信 PM 粗评与开发自述）

1. **独立 worktree 复跑**：`git worktree add --detach <wt> 125f7e3` + `git apply 流转/DS-DEV-331.patch`，跑 `python3 -m unittest discover -s tests`（orchestrator/v1 下）——独立确认零新增失败（PM 已跑 OK，R11 须亲跑取证）
2. **本单回归套件**：`python3 -m unittest tests.test_drift_hold_zombie_DSDEV331 -v` —— 6 tests 应全 OK；E0 反证（移除修复行后 E1/E3/E5/E6 须挂）
3. **修复逻辑正确性**：`cmd_advance` 三读通过分支后 `resolve_hold(tid)` 幂等性（无 hold 文件时 no-op）；与 move_task/write_hold 路径的 resolve_hold 是否冲突/重复
4. **E3 生产僵尸复验**：`three_read.check` 对 `orchestrator/v1/tasks/done/DS-DE-272.json`、`DS-DEV-318.json` 只读复跑
5. **E2 文案更正核验**：开发更正后的交付件 E2 行是否已改（干净基线 204 OK 零失败口径）
6. **封包完整性**：patch 是否含全部代码改动（对比 `git diff HEAD` 代码文件）；证据文件 MD5 与交付件矩阵一致

## 四、结论口径

- PASS / PASS_WITH_CAVEAT / FAIL（存在阻断项）三选一；FAIL 按纲领 01 §三⑤ 回边（待复核→执行中 + 备注 R11 FAIL 打回）
- 报告落 `流转/复核报告-DS-QA-306-独立复核-DS-DEV-331-测试质量.md`；台账自取回合号；不判 gate、不结案、不改索引状态
