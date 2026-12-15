# 粗评｜DS-DEV-330（全自动流转架构 P1~P3 收尾 · 返工轮）· PM

> 粗评人：PM（本会话） · 粗评时间：2026-12-15 · 索引：#655 · 台账：PM-1384
> 触发：QA-305 判 FAIL（PM-1382 回边执行中）
> 结论：**PASS**（QA-305 三项阻断 B1/B2/B3 全部归零；CAVEAT C1/C2/C4 已处置或另单）

## 一、受理检查（③）

| 项 | 结果 |
|---|---|
| 交付件 | `流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 2026-12-15 13:10:53，24036B；原 6280B）✅ |
| patch | `流转/DS-DEV-330.patch`（mtime 12:32:40，48530B；38 路径/38 hunk，原 31125B）✅ |
| 证据目录 | `data/dsdev330/` E1/E2/E3/E4/E5/E5b/E8 七件 + manifest（12:35–13:09）✅ |
| 三必答 | 影响面声明（§一）+ Evidence Matrix（§二）+ 子任务完成情况（§三）齐全 ✅ |
| 偏差登记 | §五 D-1~D-5 全登记 ✅ |

## 二、PM 独立验证（不采信自述）

PM 自建两个干净 worktree（`125f7e3`），用 repo venv（pytest 9.2.0，QA-305 同口径）复跑：

| 验证项 | 命令 | 结果 |
|---|---|---|
| **基线全量**（QA-305 口径复现） | `PYTHONPATH=<wt>/orchestrator/v1 .venv/bin/python -m pytest <wt>/orchestrator/v1/tests -q` | **207 passed, 6 subtests** ✅ —— 与 QA-305 报告的基线数字**完全一致**，QA 基线数字得证 |
| **patch 后全量** | 同上，`<wt>/ds330_patched` | **207 passed, 6 subtests** ✅ —— **B1 回归归零** |
| 4 个守卫测试逐项 | `test_real_config_file_loads` / `test_e7_real_config_file` / `test_e8_platform_names_only_in_zcode_modules` / `test_unknown_type_still_placeholder` | 4/4 OK ✅ |
| B2 封包 | `git apply --numstat` 查 patch 路径 | 含 `scripts/advance_cron.sh` + 两份 `P1-2-hold_wakeup*.md` ✅ B2 归零 |
| B3 证据 | `sha256sum -c data/dsdev330/dsdev330_manifest.sha256` | 全成功 ✅；E5 尾部 `207 passed, 6 subtests passed in 13.00s` 与 PM 独立复跑一致 ✅ |
| E3 orca_cli 矩阵 | 读 E3 | 13/13 passed ✅ |
| E2 loader selfcheck | 读 E2 | `LOADER_SELFCHECK_OK True` ✅ |
| E4 wakeup --once | 读 E4 | EXIT=0 ✅ |

## 三、B1/B2/B3 逐项判定

| QA 阻断项 | QA 判据 | PM 验证 | 判定 |
|---|---|---|---|
| **B1** | 4 个守卫测试失败（基线 207+6 → patch 后 203+4） | PM 独立复跑：基线 207+6 = patch 后 207+6；4 个守卫测试逐项 OK | **归零** ✅ |
| **B2** | patch 缺 `advance_cron.sh`、两份 P1-2 md、`data/dsdev330/` | patch 38 路径含 advance_cron.sh + 两份 P1-2 md；`data/` 按 AGENTS.md 硬规矩 2 永不进 git，改用 manifest sha256（E8）+ 复现步骤（§6） | **归零** ✅ |
| **B3** | E1「198 tests, 4 failures, 194 pass」不可复现；E5 仅 65 行无总计 | 新 E1/E5 在 clean worktree 产出，含 totals，与 PM 独立复跑一致；且交付件 §六 明确区分两条口径：`orchestrator/v1/tests`（207+6）≠ 仓库根 `tests/`（578 条）——**后者才是 QA-305 E1 的 597 collected 来源**，QA 自己混用了目录口径 | **归零** ✅ |

## 四、CAVEAT 处置

| QA CAVEAT | 处置 |
|---|---|
| **C1** done_inbox 口径矛盾（派单写 31 / 交付写 SL-DE-900 不在清单） | §三-P3 已更正：D-2 登记「原表述撤回」，按 Fowler CI 口径归零 |
| **C2** probe 三态/四态口径混乱 | §3-P1-1 已补枚举 `PROBE_STATUSES = ("alive","needs_attention","dead","unknown")` + orca_cli 映射（E5b 覆盖） |
| **C3** 死代码 `collect_done()` + prompt 仍要求写 DONE_*.md | P2 清理：`zcode_bridge.py` +9/−35，DONE 代写段移除、`collect_done()` 留注释标记 |
| **C4** 外部 `hold_wakeup.py` + crontab 未下线 | §1.3 / §九 明确：**删除与 crontab 第 9 行下线不在本单执行**，前置为 advance_cron.sh 连续 7 天无告警 + PM 确认；已立 P1-2 删除手册，另单待 PM 派单 |

## 五、放行

粗评 **PASS** → 按流程链重新派 R11 独立复核（**DS-QA-307**，五要素提示词随派）。R11 由测试/质量角色在独立 worktree 复核（PM 粗评不替代 R11）。

## 附：QA-305 口径澄清（B3 根因）

QA-305 B3 用仓库根 `tests/` 的 pytest（597 collected）判「交付证据失真」，而交付 E1 的口径是 `orchestrator/v1/tests`。PM 独立复跑确认：
- `orchestrator/v1/tests`（pytest，venv）：基线 207 passed, 6 subtests = patch 后 207 passed, 6 subtests
- 仓库根 `tests/`（pytest）：578 条，含大量非 orchestrator 测试，与 330 改动无关

交付件 §六 的口径区分正确，PM 独立复跑印证。QA-305 的 B3 结论因**目录口径混用**而失真——但 B1 的回归判据（`orchestrator/v1/tests` 的 4 个守卫测试）本身是准的，PM 仍采纳 B1 并按 PM-1382 裁决修复。
