# 粗评｜DS-DEV-331（drift hold 僵尸化根因修复）· PM

> 粗评人：PM（本会话） · 粗评时间：2026-12-15 · 索引：#656 · 台账：PM-1383
> 结论：**PASS_WITH_CAVEAT**（CAVEAT：E2 证据文案失真，须更正后随 R11 复核）

## 一、受理检查（③）

| 项 | 结果 |
|---|---|
| 交付件 | `流转/交付-DS-DEV-331-drift-hold僵尸化根因修复-开发.md`（mtime 2026-12-15 11:47:20，size 7074B）✅ |
| patch | `流转/DS-DEV-331.patch`（mtime 11:46:17，13314B；orchestrator.py +4 行 + 新测试文件 241 行）✅ |
| 三必答 | Evidence Matrix / 修复内容 / 验收门槛 齐全 ✅ |
| 证据目录 | `data/dsdev331/` E0–E3 四件（mtime 11:44–11:46）✅ |

## 二、PM 亲自验证（不采信自述）

| 验证项 | 命令 | 结果 |
|---|---|---|
| 修复代码位 | 读 `orchestrator.py` cmd_advance 三读后 | `if res["ok"] ... resolve_hold(tid)` 在位，幂等注释在位 ✅ |
| 本单回归套件 | `python3 -m unittest tests.test_drift_hold_zombie_DSDEV331 -v`（PM 亲跑） | Ran 6 tests, OK ✅ |
| **干净基线全量** | `git worktree add --detach /tmp/opencode/dsdev331_wt 125f7e3` + `git apply DS-DEV-331.patch` + `python3 -m unittest discover -s tests`（PM 亲跑） | **Ran 204 tests, OK（零失败）** ✅ —— 本单零新增回归得证 |
| E3 生产僵尸 | 读 `data/dsdev331/E3_zombie_three_read_ok.txt` | DS-DE-272 / DS-DEV-318 两单 ok=True reasons=[] warnings=0 ✅ |
| E0 反证逻辑 | 交付件 E0 行 | 修复行移除后 E1/E3/E5/E6 全挂、E2/E4 不受扰（failures=4）✅ 反证成立 |

## 三、CAVEAT（须更正，不阻断放行）

**E2 文案失真**：交付件 E2 行称「Ran 204 tests, FAILED(failures=4)＝DS-DEV-330 基线口径」。事实核查：
- 干净基线 `125f7e3` 全量为**零失败**（PM 亲跑验证）；
- 开发 E2 跑出的 4 个失败（test_e8 / test_unknown_type / test_e7 / test_real_config_file_loads）系**共享工作区被 DS-DEV-330 未合入改动污染**（orca_cli.py + agents.yaml 在 staged 区），非 331 patch 引入，也非「基线失败」；
- 结论方向（331 零新增失败）经 PM 干净 worktree 验证**成立**，但证据文案把污染说成基线，与 DS-DEV-330 B3 同型失真；
- **更正要求**：E2 行改为「干净基线 worktree（125f7e3 + patch）Ran 204 tests, OK 零失败；共享工作区 4 失败系 DS-DEV-330 staged 污染、与本单无关」。开发更正后随 R11 复核批次提交即可，不需重新交付代码。

## 四、放行

粗评 PASS_WITH_CAVEAT → 按流程链派 R11 独立复核（DS-QA-306，五要素提示词随派）。R11 由测试/质量角色在独立 worktree 复核（其将独立复跑干净基线验证，PM 粗评不替代 R11）。
