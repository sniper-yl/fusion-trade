# 复核报告：DS-QA-375 · R11 独立复核 DS-DEV-734（token 降本（一）上下文瘦身 attempt 4 返工）

> **产出会话**：测试/质量（独立会话，首次）
> **复核对象**：DS-DEV-734（#755，系统线）attempt 4 返工交付（outbox `DS-DEV-734.4`，已 seal；PM 粗评通过 PM-1776）
> **对应复核单**：`派单-DS-QA-375-R11独立复核-DS-DEV-734-attempt4-测试质量.md`
> **单号**：DS-QA-375（#766，系统线）｜**票次**：第 1 次（`outbox/DS-QA-375.1/`）
> **基线**：`master@17173240`（worktree `.worktrees/DS-DEV-734` detached `17173240`）｜**沙箱**：`/tmp/qa_734_apply`、`/tmp/qa_734_replay.sh`｜**解释器**：`.venv/bin/python` 3.14.10
> **本报告 mtime**：2026-12-30 18:06（写入时刻）

## 结论：PASS_WITH_CAVEAT（放行）

attempt 4 返工范围（`scripts/form_precheck.py` + `test_form_precheck.py`）按 §十六 新口径三档实测通过；其余 6 件与 attempt 2 交付一致；C1–C7 与 R1–R5 逐条独立核验通过；红线 R1–R12 + R11.1 逐条无触碰。登记 2 项非阻断观察（开发原 E1 证据在主仓路径执行 `rc=2`，已由 PM-1776 在 worktree 重实跑替换，QA 另行独立重跑确认；R5 无独立自动化测试，由 QA 人工核对 `tester.md` 红线字面与指针在位）；不阻断本单放行。所有命令均在本机亲跑落盘，未采信开发/PM 自述。

## 一、独立实测摘要

1. **基线/worktree 一致**：worktree HEAD=`17173240bbb40ae3b53a203cb61864a59224386b`；7 件文件状态为 6 A + 1 M，与派单文件清单一致；`git archive 17173240` 临时树 `git apply --check` rc=0（E1）。
2. **form_precheck 三档实测**（E2，worktree 内亲跑）：
   - 正向（精确标题 + 解释器 3.14.10 + 三必答 + patch 新增 + 路径内）5/5 PASS rc=0；
   - 档1 自动补正：`### Evidence Matrix` → `## Evidence Matrix` 就地改写并打印改前/改后，该项 PASS rc=0；缺 `解释器` 行补写（产物列「待受理人补」占位）rc=0；版本 3.11.0 → 3.14.10 改写 rc=0；
   - 档2 提示不阻断：三必答缺字段、patch 无新增文件、路径越界均 rc=0 并输出「提示受理人补正」清单，交付件未被改写；
   - 档3 红线：证据数字与 patch 不被自动改写；
   - 对真实交付件副本运行 5/5 PASS rc=0，副本与原件 `diff` 为空（未改写）。
3. **context_budget_check**（E3）：`--lines` 列出 7 份启动词行数/字节；`--ratio 0.33 --baseline 7421` 实测 PASS；非法 `model_tier=turbo`、缺 `model_tier`、缺「执行所需上下文」节均 rc=1。
   **token_usage_report**（E6）：有效 before/after 降幅 0.30 PASS；阶段混算 rc=2 FAIL；usage 缺失 rc=2 FAIL（不按 0 计入）；3 脚本 `--help` 均 rc=0。
4. **tester.md 瘦身**（E4）：29 行 / 2021B（≤35 行且 ≤2473B）；红线 R1–R12 + R11.1 与 C1–C8 字样在位；职责/硬规矩/每回合产出与纲领指针保留；diff 仅 1 文件。
5. **pytest**（E2）：3 个新增测试文件 `28 passed`，无 skip/xfail。
6. **边界**（E5）：主仓无 `form_precheck.py`/`context_budget_check.py`/`token_usage_report.py`（改动全在 worktree）；未动 `data/`；未动 `虚拟团队/纲领/VERSION.md`；未 commit/push。

## 二、C1–C7 / R1–R5 对照

| 项 | 结论 | 依据 |
|---|---|---|
| C1 form_precheck 三档 | ✅ 通过 | 档1 自动补正就地改写并打印改前/改后；档2 提示不阻断 rc=0；档3 证据数字/patch 不代改；复用 `interpreter_version_check.py` 判定 |
| C2 context_budget_check | ✅ 通过 | 缺/非法 model_tier、缺上下文节 rc=1；合法派单 PASS；`--lines` 7 份；`--ratio 0.33 --baseline 7421` PASS |
| C3 token_usage_report | ✅ 通过 | 能解析真实 oneshot 日志；`--gate 0.30 --compare` 降幅 0.30 PASS；混合/缺失输入测试覆盖 |
| C4 tester.md 瘦身 | ✅ 通过 | 29 行 / 2021B，保留红线 R1–R12+R11.1、C1–C8 与纲领指针 |
| C5 复用既有工具 | ✅ 通过 | 复用 `interpreter_version_check.py`、`fingerprint_check.py`，未重写判定 |
| C6 自测与形式件 | ✅ 通过 | 3 测试文件 28 passed，无 skip/xfail；交付件形式件 5/5 PASS；零写库 |
| C7 三处口径一致 | ✅ 通过 | `纲领/05` §十二、`纲领/06` §4「受理补正项」、`scripts/dispatch_template.md` 指针三处到位（第 3 处按 2/3 口径随 DS-DEV-728 结案后补写） |
| R1 标题自动补正 | ✅ 通过 | `###`/带后缀 → 精确 `## Evidence Matrix`，就地改写 |
| R2 缺解释器/版本不符补正 | ✅ 通过 | 缺行补写、版本不符改写为实测 3.14.10，该项 PASS |
| R3 提示不阻断 | ✅ 通过 | 三必答缺/patch 无新增/路径越界 rc=0，输出受理人清单，不改交付件 |
| R4 证据数字红线 | ✅ 通过 | 证据数字与 patch 一律不自动改写 |
| R5 瘦身删红线 | ✅ 通过（人工核对） | `tester.md` 保留 R1–R12+R11.1 字面与 `纲领/` 指针；无独立自动化反例测试，见 CAVEAT 2 |

## 三、红线 R1–R12 + R11.1 逐条

| 红线 | 结论 | 说明 |
|---|---|---|
| R1 | ✅ 通过（不适用） | 无造数、无写库 |
| R2 | ✅ 通过（不适用） | 无生产库复制/修改 |
| R3 | ✅ 通过 | 改动仅 7 件授权文件，未越界 |
| R4 | ✅ 通过（不适用） | 无指标双写 |
| R5 | ✅ 通过（不适用） | 无复权口径动作 |
| R6 | ✅ 通过 | 未 commit/push，未 `git add .` |
| R7 | ✅ 通过 | patch 干净基线 APPLY_OK；未动 `data/` |
| R8 | ✅ 通过（不适用） | 无开仓/成交回填 |
| R9 | ✅ 通过（不适用） | 无 IS 分析 |
| R10 | ✅ 通过（不适用） | 无模拟盘/实盘数据生产 |
| R11 | ✅ 通过 | 本复核报告由测试/质量独立会话产出，未代写交付件或他人报告 |
| R11.1 | ✅ 通过（不适用） | 未批量改索引/台账 |
| R12 | ✅ 通过 | 系统线 DS-QA-375 复核 DS-DEV-734，未写策略线产物 |

## 四、非阻断观察（CAVEAT）

1. **原 E1 证据路径错误（已缓解）**：`_queue/outbox/DS-DEV-734.4/evidence/E1_form_precheck.txt` 原件 6 组均 `rc=2`（在主仓根执行 `scripts/form_precheck.py`，脚本仅在 worktree）。PM-1776 已在 worktree 重实跑并以 `_evidence/PM-1776-734-受理复核/E1-PM重实跑.txt` 替换，原件备份留痕。QA 本报告 E2 为独立重跑，结论与 PM 重跑一致。建议后续派单验收命令显式写「worktree 内执行」。
2. **返工指令编号与落盘目录差 1**：`§十六` 写「落 outbox `DS-DEV-734.3/`」，实际交付/受理为 `DS-DEV-734.4/`（PM-1776 派单与 manifest 均指向 `.4`）。属编号登记差异，无实质影响。
3. **R5 无自动化反例测试**：3 个测试文件覆盖 C1–C6 与 R1–R4，未发现针对「删除红线/删整段必读顺序」的自动化用例；R5 由 QA 人工核对 `tester.md` 通过（红线字面与指针均在位），C6 判据（测试全绿+形式件）不受影响。

## 五、三必答声明

- **数据口径声明**：本复核未读写任何生产库/数据表，未改变数据口径；仅只读检查 worktree 文件与 `/tmp` 沙箱。
- **指标来源声明**：本复核未生成或修改任何交易指标；C3 仅解析既有 `state/oneshot/` 日志验证 token 统计工具。
- **未成交·未执行记录声明**：本复核不涉及下单/成交/执行链路，无未成交或未执行记录产生。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | `3.14.10` | `虚拟团队/流转/_queue/outbox/DS-QA-375.1/evidence/E1_patch_apply.txt` | 1798625096 | 1823 | b82b076fca2aba4e37dee8f604beadc4 |
| E1 | `git apply --check`（`git archive 17173240` 沙箱）+ 7 件指纹 | APPLY_OK rc=0；7 件 6A+1M 与派单一致 | `虚拟团队/流转/_queue/outbox/DS-QA-375.1/evidence/E1_patch_apply.txt` | 1798625096 | 1823 | b82b076fca2aba4e37dee8f604beadc4 |
| E2 | `pytest` 3 测试 + `form_precheck.py` 全档重放 | 28 passed；正向 5/5 PASS；档1/2/3 实测符合 | `虚拟团队/流转/_queue/outbox/DS-QA-375.1/evidence/E2_form_precheck.txt` | 1798625104 | 5179 | d2ee5624cdbba6bfa95452ebabdff053 |
| E3 | `context_budget_check.py --lines/--ratio` + 反例 | 7 份启动词；ratio PASS；非法/缺失 rc=1 | `虚拟团队/流转/_queue/outbox/DS-QA-375.1/evidence/E3_context_budget.txt` | 1798625105 | 856 | cf47ae841312aeacbad615c48386f7d7 |
| E4 | `wc -lc tester.md` + 红线字样 + diff | 29 行/2021B；R1–R12+R11.1 在位 | `虚拟团队/流转/_queue/outbox/DS-QA-375.1/evidence/E4_tester_slim.txt` | 1798625105 | 9981 | d87edd020b438ee4f8c83fc34281d39d |
| E5 | 主仓边界/data/VERSION/skip 检查 | 主仓无 3 脚本；未动 data/VERSION；无 skip/xfail | `虚拟团队/流转/_queue/outbox/DS-QA-375.1/evidence/E5_boundary.txt` | 1798625105 | 1293 | d36c611772c6dd650c8ee0448ec0bfb7 |
| E6 | 3 脚本 `--help` + token_usage compare + C7 三处 | help rc=0；compare PASS/混算 FAIL/缺值 FAIL；C7 三处到位 | `虚拟团队/流转/_queue/outbox/DS-QA-375.1/evidence/E6_help_c7.txt` | 1798625186 | 3334 | d2f50a02b087c34522f40fe8162e8e89 |
