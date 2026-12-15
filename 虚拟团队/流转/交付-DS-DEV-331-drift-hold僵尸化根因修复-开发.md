# 交付-DS-DEV-331-drift-hold僵尸化根因修复-开发.md

> DS-DEV-331 · drift hold 僵尸化根因修复 · 开发单
> 基准：`125f7e3`（PM-1375） · 索引：#656（派单 PM-1380 / 台账 DM-001）
> 交付角色：开发 · 交付时间：2026-12-15

---

## Evidence Matrix

| 编号 | 判据 | 命令 | 输出摘要 | 产物路径 | size | MD5 |
|---|---|---|---|---|---|---|
| E0 | 回归验证：修复行移除后测试必须失败 | `sed '337s/.*/pass/'` + `python3 -m unittest tests.test_drift_hold_zombie_DSDEV331 -v` | Ran 6 tests, FAILED(failures=4)：E1/E3/E5/E6 全挂，E2（幂等）/E4（drift 保留）不受影响 | `data/dsdev331/E0_regression_fix_removed_FAILS.txt` | 4684B | `50ec50868bc56b3e89e586134589cceb` |
| E1 | 本单回归套件（修复在位） | `python3 -m unittest tests.test_drift_hold_zombie_DSDEV331 -v` | Ran 6 tests, OK | `data/dsdev331/E1_dsdev331_suite_6tests.txt` | 2075B | `440a595756d66eef053945abf4054470` |
| E2 | 全量套件无新增失败（派单 §三-B N1）**【PM-1383 / QA-306 C1 更正】** | 干净基线 worktree：`git worktree add --detach /tmp/dsdev331_clean 125f7e3` → `git apply DS-DEV-331.patch` → `cd orchestrator/v1 && python3 -m unittest discover -s tests` | **干净基线 worktree（125f7e3 + patch）Ran 204 tests in 14.893s, OK 零失败；共享工作区 4 失败系 DS-DEV-330 staged 污染（orca_cli 注册）的遗留后果，与本单无关**（PM-1383 口径原文）。204 = 198 基线 + 本单 6 新测试。<br>**计时来源区分**：`14.893s` 为 **PM-1383 亲跑值**；本行产物文件是**开发在同基线（125f7e3 + patch）复跑**，记录 `Ran 204 tests in 11.926s` / `OK`——两次均为 204 tests、零失败，仅墙钟耗时不同，不混用。 | `data/dsdev331/E2_full_suite_clean_baseline.txt` | 1689B | `47055c98142cca86c92bb8b91fe8a3f0`（内容未变，MD5 沿用） |
| E2b | 原共享工作区全量（**污染对照**，非本单失败口径） | `cd orchestrator/v1 && python3 -m unittest discover -s tests`（在**共享工作区**执行，当时 DS-DEV-330 未合入改动 `orca_cli.py` + `agents.yaml` 处于 staged 区） | Ran 204 tests, FAILED(failures=4)：test_real_config_file_loads / test_e7_real_config_file / test_e8_platform_names_only_in_zcode_modules / test_unknown_type_still_placeholder —— **4 失败系 DS-DEV-330 staged 污染所致，与本单（331）无关**；这 4 个守卫测试已在 DS-DEV-330 返工中按 PM-1382 授权更新断言并回绿 | `data/dsdev331/E2_full_suite.txt` | 14226B | `aba477315b6fac527d67edf919ac2f67` |
| E3 | 生产僵尸三读只读验证（派单 §三-A 第 3 项，📝 暂不清理） | `three_read.check(tasks/done/DS-DE-272.json)` / `(DS-DEV-318.json)` | 两单 ok=True reasons=[] warnings=0 → 修复生效后下次 advance 即被清 | `data/dsdev331/E3_zombie_three_read_ok.txt` | 89B | `e2284c36dd71aac1b7d5217b2c9e0cc3` |
| E4 | 交付补丁（代码 + 新测试文件） | `git diff -- orchestrator/v1/orchestrator.py` + `git diff --no-index /dev/null tests/test_...py` | orchestrator.py 仅 +4 行（2 注释 + 1 调用 + 1 空行）；测试文件全文 6 测试 | `虚拟团队/流转/DS-DEV-331.patch` | 13238B | `82210794bc53ea8d80b92a8021e9d13f` |

---

## §一 修复内容

**Bug 根因**（派单 §一/§二）：`cmd_advance()` 中三读通过（`res["ok"]=True`）后，若任务不在
STAGE_ROLES（check/dev/test）也不在闸门态（pm-review/test-review），代码直落循环尾部——
既不触发 `move_task`（内部 `resolve_hold`，且仅在 cur≠tgt 时调用），也不触发 `write_hold`
（不同 kind 才清旧 hold）。上一轮残留的 drift hold 因此永久滞留 `state/hold/`，形成僵尸
hold：每轮 advance 重复扫描、重复投递唤醒，hold 清单永不清零。

**修复**（`orchestrator/v1/orchestrator.py` L335–L337，基准 `125f7e3` 之后 +4 行）：

```python
# three_check 通过 → 清除上一轮的残留 hold（僵尸化根因修复 DS-DEV-331）
# 若后续 move_task/write_hold 也会调用 resolve_hold，此处调用是幂等的（无 hold 文件时 no-op）
resolve_hold(tid)
```

- 位置：drift 分支（`if not res["ok"]: ... continue`）之后、索引对齐之前——执行到此即
  等价于 `res["ok"] == True`（分支已 continue），与派单 §二给的 `if res["ok"]: resolve_hold(tid)` 语义一致。
- 幂等性：`resolve_hold` 对不存在的 hold 文件是 no-op；后续 `move_task` 内部的
  `resolve_hold` 调用不受影响（L128 原逻辑保持不变）。
- 不新增状态、不改 hold 写入语义：三读不通过时 drift hold 照常写（E4 验证留存）。

## §二 测试覆盖（`orchestrator/v1/tests/test_drift_hold_zombie_DSDEV331.py`，6 测试）

| 用例 | 场景 | 断言 | 对应派单 |
|---|---|---|---|
| E1 | 三读通过 + 预置 drift hold（inbox+暂缓：唯一不触发 move_task/write_hold/sign 的组合） | rc=0；hold/ 清空；_resolved 有记录 | §三-B N2 |
| E2 | 三读通过 + 无 hold（dev 卡首轮投 PENDING） | rc=0；_resolved 无残留 | §三-B N1（幂等） |
| E3 | 三读通过 + STAGE_ROLES（dev）卡 + 预置 drift hold | rc=0；修复行先清 hold 再进阶段处理 | §三-B N2 |
| E4 | 三读不通过 + 预置 drift hold | rc=3；hold 留存（drift 机制正常，不误清） | 反例保护 |
| E5 | done 终态卡（cur==tgt 永不触发 move_task，派单 §一点名场景）+ 预置 drift hold | rc=0；hold 被清除；_resolved 恰 1 条 | §三-A done 场景 |
| E6 | 派单 §三-D 双轮循环：第一轮三读不一致（cmd_advance 自写 drift hold）→ 第二轮台账对齐 | rc 3→0；hold 从 hold/ 移入 _resolved/；恰 1 条无重复 | §三-D + §三-B N3 |

沙箱：`DriftHoldZombieSandbox` 临时目录 + safeio/orchestrator/v1bridge 五处路径注入；
夹具含索引模板（备注列支持免复核关键词）、台账回合模板、任务卡 JSON（index/ledger/flow override）。

## §三 验收门槛对照

- **§三-A 正向门槛**：
  - [x] `orchestrator.py` 三读通过路径增加 `resolve_hold(tid)`（L337，E4 patch 为证）
  - [x] done 状态卡片触发测试（E5；E6 覆盖完整 hold 写入→清理循环）
  - [x] 现存僵尸（DS-DE-272、DS-DEV-318）修复生效验证：三读只读 ok=True（E3）。
        📝 **按派单标注暂不清理待确认**——两份生产 hold 文件未动，待 PM/用户确认后
        由下次常规 advance 自然清除（或 PM 点名执行一次 advance）。
- **§三-B 反例门槛（3/3）**：N1 全量 204 tests 在**干净基线 worktree（125f7e3 + patch）Ran 204 tests in 14.893s, OK 零失败**（PM-1383 亲跑口径；开发同基线复跑 `Ran 204 tests in 11.926s` / `OK`，见 E2 行计时来源区分），与基线口径一致、零新增失败；**共享工作区那 4 个失败系 DS-DEV-330 staged 污染（orca_cli 注册）的遗留后果，与本单无关**（E2 / E2b，PM-1383 + QA-306 C1 更正）；
  N2 三读一致时清理（E1/E3/E5/E6）；N3 `_resolved/` 恰 1 条实例（E5/E6 断言）。

> **补充观察（非本单缺陷，独立记录）**：复跑全量时发现 `test_min_loop_contract.test_k5_dispatched_must_move` 存在**既有偶发失败**（DONE 落盘 mtime 与 PENDING 登记 `pending_at` 的时钟粒度竞态，`v1bridge.validate` 判「mtime 早于 PENDING」→ 拒收 → 停在 check）。
> 实测（40 次单模块复跑）：干净基线 125f7e3 **未打 331 patch** 6/40 失败、125f7e3+331 patch 3/40 失败 —— **该 flake 在 331 patch 之前的基线上同样存在，与本单修复无关**，本单不修、亦不改动该测试。
> 影响面：QA 复跑本单全量时若偶发 1 例 `test_k5_dispatched_must_move` 失败，属该既有 flake，请按「基线可复现」判定，不计入本单新增失败。建议另立单修 `pending_at` 精度（或 DONE mtime 比对改用 `>=` 容差）。
- **§三-C 红线**：R1–R12 无违反——禁 `git add .`（本次零提交，patch+交付件导出待 PM
  入库）；`data/` 不进 git（E0–E3 为证据文件）；生产库零触碰（E3 仅只读卡片 JSON）；
  不碰在办库副本；hold 清理不在本单执行（📝 项）。
- **§三-D E2 循环测试**：E6 覆盖（自写 hold → 三读一致 → resolve_hold 清理）。

## §四 交付物清单（非 PM worktree 交付硬规则同批导出）

| 文件 | 说明 |
|---|---|
| `虚拟团队/流转/DS-DEV-331.patch` | 代码修复 + 新测试文件（git diff 格式，E4） |
| `虚拟团队/流转/交付-DS-DEV-331-drift-hold僵尸化根因修复-开发.md` | 本交付件 |
| `data/dsdev331/E0_regression_fix_removed_FAILS.txt` | 回归验证证据（修复移除 → 4 失败） |
| `data/dsdev331/E1_dsdev331_suite_6tests.txt` | 本单 6 测试全过证据 |
| `data/dsdev331/E2_full_suite_clean_baseline.txt` | **干净基线 worktree 全量证据：开发复跑 `Ran 204 tests in 11.926s` / `OK` 零失败**（本单失败口径，PM-1383 + QA-306 C1 更正；PM-1383 亲跑同基线为 `Ran 204 tests in 14.893s` / OK） |
| `data/dsdev331/E2_full_suite.txt` | 原共享工作区全量输出（4 失败系 DS-DEV-330 staged 污染，保留作污染对照） |
| `data/dsdev331/E3_zombie_three_read_ok.txt` | 生产僵尸三读 ok=True 证据 |

## §五 待办（非本单范围）

1. PM 受理：按 DS-* 归属规则入库（提交 + 索引 #656 状态推进 + 台账回合）。
2. R11 独立复核：由 PM 派测试质量角色（本单有代码改动，不适用免 R11 豁免）。
3. 📝 项处置：生产僵尸 DS-DE-272.md / DS-DEV-318.md 的实际清理（PM/用户确认后，
   常规 advance 或点名执行一次即可，无需手工删文件）。
4. 📝 另立单：`test_min_loop_contract.test_k5_dispatched_must_move` 既有偶发失败
   （DONE mtime vs `pending_at` 时钟粒度竞态，基线 125f7e3 未打本单 patch 亦 6/40 复现），
   建议修 `pending_at` 精度或 DONE mtime 比对容差；不属本单范围。

---

## §六 更正留痕（文案更正，未改代码）

| 轮次 | 提出方 | 更正项 | 落点 | 是否触及代码 |
|---|---|---|---|---|
| PM-1383 | PM 粗评 PASS_WITH_CAVEAT | E2 行原「Ran 204 tests, FAILED(failures=4)＝DS-DEV-330 基线口径」与事实不符 | E2 行拆为 E2（干净基线，本单口径）+ E2b（共享工作区污染对照）；同步改 §三-B N1、§四 清单 | 否 |
| QA-306 C1 | 测试质量独立复核 PASS_WITH_CAVEAT | 交付件 mtime 仍 11:47:20 → 上一轮更正未落盘；要求按 PM 精确措辞更正 | E2 行改用 PM 原文「干净基线 worktree（125f7e3 + patch）Ran 204 tests in 14.893s, OK 零失败；共享工作区 4 失败系 DS-DEV-330 staged 污染（orca_cli 注册）的遗留后果，与本单无关」，并如实区分两处计时（PM 亲跑 14.893s / 开发复跑 11.926s，均 204 tests 零失败）；产物文件内容未变，MD5 沿用 `47055c98142cca86c92bb8b91fe8a3f0` | 否 |

> `DS-DEV-331.patch` 未动：13238B，MD5 `82210794bc53ea8d80b92a8021e9d13f`，
> SHA-256 `46a935809749c09c81235730c035be178e3cf92f8d05ba7220ef34757a0e0dd5`（两轮更正后复核一致）。

文案更正完成 · DEV · 2026-12-15 13:32（随 DS-DEV-331 结案批次提交；不判 gate、不写复核报告、不推进索引状态）
