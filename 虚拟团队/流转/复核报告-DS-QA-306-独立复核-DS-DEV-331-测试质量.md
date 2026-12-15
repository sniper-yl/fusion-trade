# 复核报告｜DS-QA-306（独立复核 DS-DEV-331）

- 复核单号：DS-QA-306
- 被复核单号：DS-DEV-331（#656，drift hold 僵尸化根因修复）
- 复核人角色：测试/质量（QA，独立 R11）
- 复核时间：2026-12-15 12:36:02 +0800
- 复核对象：`虚拟团队/流转/交付-DS-DEV-331-drift-hold僵尸化根因修复-开发.md`（mtime 2026-12-15 11:47:20 +0800，size 7074）
- 关联派单：`虚拟团队/流转/派单-DRIFT-HOLD-僵尸化-修复单-开发.md`（mtime 2026-12-15 09:58:33 +0800）
- 关联复核单：`虚拟团队/流转/复核单-DS-QA-306-独立复核-DS-DEV-331-测试质量.md`（mtime 2026-12-15 12:04:51 +0800，2798B）
- 证据目录：`data/dsdev331/`（E0–E3 四件，mtime 11:44–11:46）
- 独立 worktree：`/tmp/opencode/dsqa306_wt`（`git worktree add --detach` 于 `125f7e3`，`git apply 虚拟团队/流转/DS-DEV-331.patch`）

> 本报告为 R11 独立复核的**唯一产出**。未采信开发/PM 自述作为结论；结论仅基于本次独立命令输出与文件实查。
> 未执行 git commit/push；未判 gate；未写结案评审；未推进索引状态（索引 #656 仍维持派单时状态，不由本报告改动）。
> 开工前已按 §〇 启动模板读 AGENTS/术语表/状态流程/公共条款/红线/测试质量角色/派单/交付/复核单/台账末尾/索引#656；纲领 sha256 与 `纲领/VERSION.md` 指纹清单逐行比对一致（2026-12-13，v2026-12-13.3）。
> `python3 scripts/doc_maintenance_check.py`（只读）：✅ 流转索引/台账新鲜度/纲领版本；⚠️ 备份与 git 同步（最近备份 2026-12-14，近；本地工作区 186 处未提交改动属本会话正常状态，非本单污染）；ℹ️ 归档积压 2336 份（存量规模）。

## 1. 复核范围

按复核单 §三 六项逐项复跑/核查：①独立 worktree 全量套件 ②本单套件 + E0 反证 ③修复逻辑 ④E3 生产僵尸 ⑤E2 文案更正 ⑥封包完整性。

## 2. 证据矩阵（独立复跑）

| 编号 | 判据 | 独立命令 | 实际结果 | 与交付一致 | 判定 |
|---|---|---|---|---|---|
| E0 | 修复行移除后回归测试必须失败 | wt: `sed -i '337s/.*/        pass/' orchestrator/v1/orchestrator.py` + `python3 -m unittest tests.test_drift_hold_zombie_DSDEV331 -v` | `Ran 6 tests in 0.139s` / `FAILED (failures=4)`：`test_hold_moved_to_resolved_after_advance`、`test_stage_role_clears_hold`、`test_done_card_resolves_preexisting_hold`、`test_hold_written_round1_resolved_round2`；E2（`test_no_hold_no_residue`）/E4（`test_drift_hold_persists_when_three_check_fails`）不受影响 | ✅ 与交付 E0 描述的"4 个失败 = E1/E3/E5/E6"完全对应 | PASS |
| E1 | 本单回归套件（修复在位） | wt: `python3 -m unittest tests.test_drift_hold_zombie_DSDEV331 -v` | 6 tests 全部 `ok` | ✅ `Ran 6 tests, OK` | PASS |
| E2 | 全量套件无新增失败 | wt: `python3 -m unittest discover -s tests`（干净基线 125f7e3 + patch） | `Ran 204 tests in 14.893s` / **`OK`（零失败）** | ⚠️ 见 §3-5 | PASS（代码）/ CAVEAT（文案） |
| E3 | 生产僵尸三读只读复跑 | 主仓：`three_read.check` on `tasks/done/DS-DE-272.json`、`DS-DEV-318.json` | `DS-DE-272 ok=True reasons=[] warnings=[]`；`DS-DEV-318 ok=True reasons=[] warnings=[]`；零写入 | ✅ 与交付 E3 一致 | PASS |
| E4 | patch 封包完整性 | wt: `git diff HEAD -- orchestrator/v1/orchestrator.py` vs patch hunk 1；新测试文件 241 行 | patch hunk 1（`@@ -332,6 +332,10 @@`）与工作区 diff **逐行一致**；patch 共 2 文件 / 2 个 hunk / 245 插入 | ✅ | PASS |

证据文件 MD5 与交付矩阵逐项比对（全部一致）：

| 证据 | 实测 MD5 | size | 交付矩阵登记 |
|---|---|---|---|
| `E0_regression_fix_removed_FAILS.txt` | `50ec50868bc56b3e89e586134589cceb` | 4684B | ✅ |
| `E1_dsdev331_suite_6tests.txt` | `440a595756d66eef053945abf4054470` | 2075B | ✅ |
| `E2_full_suite.txt` | `aba477315b6fac527d67edf919ac2f67` | 14226B | ✅ |
| `E3_zombie_three_read_ok.txt` | `e2284c36dd71aac1b7d5217b2c9e0cc3` | 89B | ✅ |
| `DS-DEV-331.patch` | `82210794bc53ea8d80b92a8021e9d13f` | 13314B | ✅（交付 E4） |

## 3. 逐项核查

### 3.1 ① 独立 worktree 全量套件（N1：零新增失败）

干净基线 worktree（`125f7e3` + patch）亲跑：

```
Ran 204 tests in 14.893s
OK
```

**结论：N1 满足。** 本单 6 个新测试加入后基线 198 → 204，零新增失败。与 PM 粗评的干净基线结论一致；共享工作区观察到的 4 个失败（`test_real_config_file_loads` / `test_e7_real_config_file` / `test_e8_platform_names_only_in_zcode_modules` / `test_unknown_type_still_placeholder`）在干净 worktree 中不复现，确认为 DS-DEV-330 staged 污染（`orca_cli.py` + `agents.yaml` 注册）的遗留后果，与本单无关。

### 3.2 ② 本单套件 + E0 反证

6 tests 全部 `ok`（`TestE1`/`TestE2`/`TestE3`/`TestE4`/`TestE5`/`TestE6`）。E0 反证：把 `cmd_advance` 中的 `resolve_hold(tid)` 替换为 `pass` 后，`Ran 6 tests, FAILED (failures=4)`，失败集合**恰好**是依赖"三读通过→清理 hold"路径的 E1/E3/E5/E6；E2（无 hold 场景，验证幂等残留）与 E4（三读失败→hold 保留，走另一分支）不受影响。

**结论：反证成立**——6 个新测试确实钉住了修复行，不是空转测试。

### 3.3 ③ 修复逻辑正确性

`cmd_advance` 三读通过分支新增：

```python
# three_check 通过 → 清除上一轮的残留 hold（僵尸化根因修复 DS-DEV-331）
# 若后续 move_task/write_hold 也会调用 resolve_hold，此处调用是幂等的（无 hold 文件时 no-op）
resolve_hold(tid)
```

核查：

- `resolve_hold`（L178–182）为**守卫式 rename**：`if p.exists():` 才执行 `HOLD/_resolved/` 目录创建 + `p.rename(...)` + `log_event(..., "hold_resolved")`；无 hold 文件时纯 no-op，不抛异常、不写空文件。
- `move_task`（L107+）在 pm-review→test 路径已调用 `resolve_hold(task_id)` 两次（2026-12-10 上一轮修复，`DRFT-HOLD-02` 漏洞的修补点）。因此 `cmd_advance` 的第三次调用是**幂等叠加**，不是重复逻辑、不会重复 log_event（无文件则无 rename 无 log）。
- 根因定位准确：done 卡片（`cur == tgt`，无状态前进）不触发 `move_task` → `resolve_hold` 永不执行 → `state/hold/<tid>.md` 永久滞留 → 僵尸化。新调用补上的正是这条路径。
- 无冲突：`write_hold` 路径只写不解析，与 `resolve_hold` 无竞业；`cmd_advance` 的调用发生在 hold 写入之后（同轮先写后清），时序正确。

**结论：修复逻辑正确、幂等、无冲突/无重复，根因定位准确。**

### 3.4 ④ E3 生产僵尸只读复跑

```
DS-DE-272  ok=True  reasons=[]  warnings=[]
DS-DEV-318 ok=True  reasons=[]  warnings=[]
```

`three_read.check` 为纯读操作（索引 + 台账 + 交付件三源比对），不修改 `state/hold/`、不推进状态。与交付件及 📝 注记"生产僵尸不清理"一致——本单不触碰现存 hold 文件，只堵住新增。

**结论：复现通过，只读无副作用。**

### 3.5 ⑤ E2 文案更正核验（**本项为 CAVEAT**）

交付件 E2 行原文（mtime 2026-12-15 11:47:20，**未更新**）：

> | E2 | 全量套件无新增失败（派单 §三-B N1） | `python3 -m unittest discover -s tests` | Ran 204 tests, FAILED(failures=4)＝DS-DEV-330 基线口径（…orca_cli 注册预期后果）；204 = 198 基线 + 本单 6 新测试 | … |

**事实判定：未更正。** 检索交付件周边所有 mtime > 11:47:21 且含 `331`/`E2`/`更正` 的文件——**零命中**；交付件 mtime 仍为 11:47:20，即 PM 粗评指出的失真仍在正文中。

**失真性质（与 QA-305 的 B3 证据失真须区分）**：

- 本案 `data/dsdev331/E2_full_suite.txt` 是**真实捕获**——文件内 4 个失败名（`test_real_config_file_loads` / `test_e7_real_config_file` / `test_e8_platform_names_only_in_zcode_modules` / `test_unknown_type_still_placeholder`）与交付行列举一致，MD5 与交付矩阵一致，非伪造/非重建。
- 失真是**文案标签**：该行把"共享污染工作区"的结果标为"N1 全量套件无新增失败"的证据，而干净基线的真实结果是 `Ran 204 tests, OK`（零失败）。证据文件本身可信，是交付件对它的定性写错了。
- 因此这不构成代码层面的阻断（N1 已由干净基线独立证实为真），但违反交付真实性——同一份交付件里，E2 行与 E1/E0 证据互相矛盾（E0/E1 用干净 worktree 产出，E2 行却引污染工作区）。

按派单 §三 与粗评要求，更正后文案应为：

> 干净基线 worktree（`125f7e3` + patch）`Ran 204 tests in 14.893s, OK`（零失败）；共享工作区观察到的 4 个失败系 DS-DEV-330 staged 污染（orca_cli 注册）的遗留后果，与本单无关，已在独立 worktree 中排除。

### 3.6 ⑥ 封包完整性

- patch 含 2 个文件、2 个 hunk、245 行插入：`orchestrator/v1/orchestrator.py`（+4，hunk `@@ -332,6 +332,10 @@`）+ `orchestrator/v1/tests/test_drift_hold_zombie_DSDEV331.py`（+241，`@@ -0,0 +1,241 @@`）。
- `git diff HEAD -- orchestrator/v1/orchestrator.py` 与 patch 第一个 hunk **逐行一致**；无遗漏的代码改动。
- 新测试文件 241 行，末尾以 `if __name__ == "__main__":\n    unittest.main()` 收束（含合法换行），非空壳。
- patch MD5 `82210794bc53ea8d80b92a8021e9d13f` 与交付 E4 登记一致。

**结论：封包完整，无漏合。**

## 4. 验收门槛与红线

| 门槛 | 结果 |
|---|---|
| 派单 §三-A N1（零新增失败） | ✅ 干净基线 204 tests, OK |
| 派单 §三-A N2（三读一致 → hold 清洁） | ✅ E0/E1/E5/E6 四测试钉住；E3 生产僵尸 ok=True |
| 派单 §三-A N3（`_resolved/` 恰好 1 条） | ✅ 单轮 advance 产生 1 条 `_resolved/<tid>_resolved_<ts>.md`（E1/E6 覆盖） |
| 派单 §三-B N2（无冲突/无重复） | ✅ `resolve_hold` 守卫式 no-op；`move_task` 已有两处调用，第三次幂等 |
| 派单 §三-C 红线 | 未触及数据写入/回测/策略链；R1/R10 不适用 |
| R11（独立复核） | PASS（流程）— 本报告由测试/质量独立产出，在独立 worktree 亲跑，未采信开发/PM 自述 |
| R11.1（首屏三要素） | PASS — 首屏含复核单号/被复核单号/复核人角色 |
| R12（交付真值） | **CAVEAT** — E2 行文案失真未更正（§3.5） |

## 5. 复核结论

- **复核结论：PASS_WITH_CAVEAT（R11 有条件通过）**
- 放行条件（不阻塞本次结案，随本单批次更正即可）：
  - **C1**：交付件 E2 行按 §3.5 更正为干净基线口径（`Ran 204 tests, OK` 零失败），并注明共享工作区 4 失败系 DS-DEV-330 staged 污染、与本单无关。开发更正后随 R11 复核批次提交，不需重新交付代码。
- 代码层面全部通过：修复逻辑正确且幂等（§3.3）、6 个新测试钉住修复行（§3.2）、全量零新增失败（§3.1）、生产僵尸只读复跑一致（§3.4）、封包完整无漏合（§3.6）。
- 📝 项维持：生产僵尸 `state/hold/DS-DE-272.md`、`state/hold/DS-DEV-318.md` 本单不清理（按交付件 §五 第 3 条，PM/用户确认后常规 advance 或点名执行一次即可，无需手工删文件）。

## 6. 台账自取

台账尾回合：**PM-1383**（2026-12-15，DS-DEV-331 交付受理 + 粗评 PASS_WITH_CAVEAT → 派 R11 DS-QA-306）；最近 QA 轮为 **QA-305**（#655，DS-DEV-330，FAIL）。本单 QA 回合号待 PM 取号（按流水顺延应为 QA-306）。

---

*测试/质量（本会话） · 2026-12-15 · QA-306 · DS-DEV-331 R11 独立复核 PASS_WITH_CAVEAT（C1：交付件 E2 行文案未更正）；报告已落盘，待用户点名/PM 裁决。*
