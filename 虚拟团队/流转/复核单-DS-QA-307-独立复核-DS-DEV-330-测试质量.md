# 复核单｜DS-QA-307（独立复核 DS-DEV-330 返工轮）· 测试/质量

> **单号**：DS-QA-307 · **被复核单**：DS-DEV-330（#655，全自动流转架构 P1~P3 收尾 · **返工轮**）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-15 · **索引**：#655（执行中→待复核）· **台账**：PM-1384
> **前置**：QA-305 判 FAIL（PM-1382 回边执行中；B1 裁决见台账 PM-1382 §五）

## 一、复核对象

- 交付件：`流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 2026-12-15 13:10:53，24036B；**返工轮**）
- patch：`流转/DS-DEV-330.patch`（mtime 12:32:40，48530B；38 路径/38 hunk）
- 证据目录：`data/dsdev330/`（E1/E2/E3/E4/E5/E5b/E8 + dsdev330_manifest.sha256，12:35–13:09）
- 派单：`流转/派单-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 2026-12-14 17:28:15）
- 关联复核：`流转/复核报告-DS-QA-305-独立复核-DS-DEV-330-测试质量.md`（FAIL，§7 放行前置）

## 二、粗评结论（PM-1384，供 R11 参考，不替代独立复核）

**PASS**：QA-305 三项阻断全部归零——
- B1：PM 独立复跑（repo venv pytest 9.2.0，QA-305 同口径）基线 `orchestrator/v1/tests` **207 passed, 6 subtests** = patch 后 **207 passed, 6 subtests**；4 个守卫测试逐项 OK（QA-305 基线数字得证）
- B2：patch 含 `scripts/advance_cron.sh` + 两份 `P1-2-hold_wakeup*.md`；`data/` 按 AGENTS.md 硬规矩 2 以 manifest sha256 + 复现步骤替代
- B3：新 E1/E5 在 clean worktree 产出含 totals，与 PM 独立复跑一致；manifest sha256 全通过
- C1/C2/C3 已处置；C4（hold_wakeup 删除 + crontab 第 9 行下线）另单待 PM 派单

## 三、R11 独立复核要点（测试/质量亲跑，不采信 PM 粗评与开发自述）

1. **独立 worktree 复跑（B1 核心）**：`git worktree add --detach <wt> 125f7e3` + `git apply 流转/DS-DEV-330.patch`，**必须用 repo venv**（`.venv/bin/python -m pytest`，pytest 9.2.0，系统 python 无 pytest）：
   - 基线 `orchestrator/v1/tests` → 确认 **207 passed, 6 subtests**
   - patch 后 `orchestrator/v1/tests` → 确认 **207 passed, 6 subtests**（零新增失败）
   - 4 个守卫测试逐项：`tests.test_adapters.TestLoader.test_real_config_file_loads`、`tests.test_zcode_adapters.TestLoaderWiring.test_e7_real_config_file`、`test_e8_platform_names_only_in_zcode_modules`、`test_unknown_type_still_placeholder` → 须全 OK
   - ⚠️ **PM 口径澄清（须 QA 独立验证）**：QA-305 E1 的「597 collected」是**仓库根 `tests/`** 的 pytest 计数，而 B1/B3 的 207+6 是 `orchestrator/v1/tests` 的计数——两条不同目录。QA-305 B3 用前者判「交付证据失真」，但交付 E1 的口径是后者。QA 须自行确认两条口径的归属，并在报告中写明自己的计数口径
2. **B2 封包完整性**：`git apply --numstat` 核对 patch 路径须含 `scripts/advance_cron.sh`、两份 `P1-2-hold_wakeup*.md`；`data/dsdev330/` 按 AGENTS.md 硬规矩 2 永不进 git，核对 `dsdev330_manifest.sha256` 的 `sha256sum -c` 全通过
3. **B1 立法边界硬核查**（PM-1382 裁决的硬边界，越界即 FAIL）：
   - 4 处守卫断言更新须严格限于白名单扩展（`zcode_*` + `orca_cli`）
   - **不得删测试、不得放宽其他断言**；其余 PLATFORM_WORDS（trae/workbuddy/mira/dsh）零命中强度不降
   - 对照交付件 §1.2 逐文件立法依据 + §1.4 禁止触碰清单（零越界实测）
4. **P1-1/P1-2/P1-3/P2/P3 逐项**：orca_cli adapter 193 行 + agents.yaml +3 行 + wakeup.py +2 行 + zcode_bridge.py +9/−35 + advance_cron.sh +45 行；E3 orca_cli 矩阵 13/13；E2 LOADER_SELFCHECK_OK；E4 wakeup --once EXIT=0
5. **C1/C2/C3 更正核验**：D-2「原表述撤回」登记；`PROBE_STATUSES` 枚举 + orca_cli 映射；`collect_done()` 保留注释标记
6. **CAVEAT C4**：确认 `hold_wakeup.py` 删除与 crontab 第 9 行下线**不在本单执行**（前置：advance_cron.sh 连续 7 天无告警 + PM 确认），并在报告中登记为另单待办

## 四、结论口径

- PASS / PASS_WITH_CAVEAT / FAIL（存在阻断项）三选一；FAIL 按纲领 01 §三⑤ 回边
- 报告落 `流转/复核报告-DS-QA-307-独立复核-DS-DEV-330-测试质量.md`；台账自取回合号；不判 gate、不结案、不改索引状态
