# 复核报告 · SL-QA-129 · SL-AR-035 OOS 守卫描述层微修独立复核（D-3/D-4）· 测试/质量

> **单号**：SL-QA-129　**索引**：#5030（SL-AR-035 主体 #5029）　**台账**：AR-101（派发）
> **产出会话**：测试/质量（真独立会话，非 PM / 非守门人 / 非架构）
> **复核对象**：`data/sl-ar006/run_sl_ar006_oos_full_r.py` 的 D-3 / D-4a / D-4b 三项描述层微修（945→973 行，sha256 `3342128676…`→`47cae077…`）
> **派单 mtime**：2026-12-22 09:53:18；**交付件 mtime**：2026-12-22 10:32:06
> **本报告 mtime**：2026-12-22 11:0x（晚于派单与交付，满足 R11.1）
> **取证窗首采样**：2026-12-22 10:57:37
> **取证产物**：`/tmp/slqa129_diff.txt`、`/tmp/slqa129_harness_rerun.log`、`/tmp/slar035/before.py`（结案同批删）
> **红线源**：`虚拟团队/纲领/04-红线与约束.md`

## 独立性声明

全部数字与结论由复核方独立只读取证，不采信架构自述与守门人派单结论：独立 `diff -u before.py current.py`（与交付 `diff.patch` 正文逐字一致、`+31/−3` 逐数核实）；逐 hunk 直读核对性质；对锁死区（`LOCKED_CONFIG` 字典、`LOCKED_CONFIG_SHA256` 行、`AR067_ANCHOR` 字典、四条常量赋值行）做 before/after 逐行相等比对；复跑只读 `harness.py`（改前副本 `/tmp/slar035/before.py`，sha 已核）得到 **10 PASS / 0 FAIL**，独立复现「同输入输出等值 / 仅新增留痕键」；核 R3 未消耗由既有 OFFICIAL 产物仍含旧串 + 库/产物 mtime 佐证。**未跑 `--official`、未跑 `--confirm-execute`、未写库、未改脚本、未改锁死区/门槛/期集/口径。**

## 一、A1–A8 逐项独立取证

| # | 要点 | 独立取证（命令/直读） | 实测 | 判定 |
|---|---|---|---|---|
| **A1** | D-3 声明字串更正 | 直读 `:126-128` gate_eval_scope；对 `LOCKED_CONFIG` `:71-73` 与 h20 产物因子名 | 声明=`（gtja191_171@h5、alpha101_040@h20、gtja191_144@h20）`；LOCKED_CONFIG factors=`gtja191_171/h5、alpha101_040/h20、gtja191_144/h20`；`oos_scorecard_full_r_OFFICIAL.json` h20 因子名=`['alpha101_040','gtja191_144']`、h5=`gtja191_171`——**三源一致**；`grep -c gtja191_040`=**0**（040 仅存 :73 判据 / :123-124 注释 / :127 新声明） | **PASS** |
| **A2** | D-4a 越通道留痕 | 直读 n 演化分支 `:598-609` + 健康度新键 `:686-697` | 登记位 `n_exceeds_channel=[]`（:581）+ `append(item)`（:607）**精确落在 `key=="n"` 的 `if not match`（n 越 ±10）分支**；ic/rankic/p 分支（else :610+）与 `rebuilt_missing` 分支均不 append；`ok=False`/`pollution.append` 原行未动；新增 `_n_exceeds_universe_channel`/`_n_exceeds_note` 两键（不改既有键）——**不改 fail 判定/阈值/分类** | **PASS** |
| **A3** | D-4b 注释修正 | 直读 `:662-664` + `grep DERIVED_REL_TOL=` | 注释=`DERIVED_REL_TOL=10.0`，与 `:567` 常量 `DERIVED_REL_TOL = 10.0` 一致；`REL_TOL=2.0` 残留计数=**0** | **PASS** |
| **A4** | 锁死区零动 | before/after 逐行比对 LOCKED_CONFIG 字典、SHA256 行、AR067_ANCHOR 字典 | `LOCKED_CONFIG` 24 行 **EQUAL**；`LOCKED_CONFIG_SHA256="4e6e6c936e210795…831095a7"` 行 **EQUAL**；`AR067_ANCHOR` 11 行 **EQUAL** | **PASS** |
| **A5** | 常量/阈值零动 | before/after 四条件赋值行比对 | `N_TOL_UNIVERSE=10`（×2）、`POLLUTION_REL_TOL=0.5`、`DERIVED_REL_TOL=10.0` 四条赋值行**逐字相同**（diff 中 `=10.0` 仅命中新增注释行，非赋值） | **PASS** |
| **A6** | 判据逻辑零动 | 逐 hunk 直读 + 独立复跑只读 harness（before vs after 同输入） | 7 hunk 全为 声明串/注释/新增留痕键，唯一代码插入为 `n_exceeds_channel.append`（纯追加、不改 ok/status）；harness 复跑：真实输入 `status MATCH/MATCH`、`fields` 10 条全等、`source` 全等、原 5 个 health 键值全等、递归 diff 仅 2 条新增键；构造 n+11 越通道 `MISMATCH/MISMATCH` fail-closed 不变、除新增键外无差异 → **10 PASS / 0 FAIL** | **PASS** |
| **A7** | 不消耗 R3 | 既有 OFFICIAL 产物旧串 + mtime | `oos_scorecard_full_r_OFFICIAL.json`（sha `b8872a2c7321…`）与 `manifest_OFFICIAL.json` 内 gate_eval_scope **仍为旧串 `gtja191_040/144@h20`**（未复跑）→ 声明更正只对未来运行生效、既有产物未改写；`data/fusiontrader.db` mtime `2026-12-21 22:43:33`、OFFICIAL 产物 `2026-12-19 00:23`、TRIAL `2026-11-28` 均早于本单动作（10:29） | **PASS** |
| **A8** | 时序/独立性 | mtime 链 + 会话性质 | 本报告 mtime 2026-12-22 11:0x 晚于派单 09:53:18 与交付 10:32:06；本会话为测试/质量真独立会话；全程只读、临时件仅 /tmp | **PASS** |

## 二、R11 三问

1. **独立重跑证据在哪？** 独立 `diff -u before.py current.py`（正文=交付 patch，`+31/−3`）；锁死区/常量 before/after 逐行相等；只读 `harness.py` 复跑 10 PASS/0 FAIL（真实输入与构造越通道两样本）；R3 由 OFFICIAL 产物旧串 + mtime 证未复跑。见 `/tmp/slqa129_diff.txt`、`/tmp/slqa129_harness_rerun.log`。
2. **是否未改码未改库？** 复核侧零写（未改脚本、未写库、未跑 official）；架构改动仅描述层：`+31/−3` 全为声明字串/注释/新增留痕键，锁死区与门槛逐行未动；`data/fusiontrader.db` 与既有产物 mtime 均早于本单动作。
3. **结论是否由 QA 独立作出？** 是——非复述架构结论，基于本会话独立 diff + harness 复跑 + 直读；报告 mtime 晚于派单/交付。

## 三、R1–R12 + R11.1 逐条裁定

| 红线 | 裁定 | 证据 |
|---|---|---|
| R1 数据不得造数 | **PASS（不涉造数）** | 描述层微修，未生成/填充任何数据 |
| R2 滑点显式建模 | N/A | 不涉回测成交 |
| R3 不得跳步/不得复用 OOS | **PASS** | 未跑 `--official`；OFFICIAL 产物仍为旧串、mtime 12-19 未变 → R3 一次性判定未复消耗 |
| R4 指标不双管线 | N/A | 未触 indicators/ |
| R5 口径对齐校验 | N/A | — |
| R6 预注册/试验次数 | **PASS** | 未新增试验、未改 Bonferroni 分母 |
| R7 未提交=未交付/无实测不采信自述 | **PASS** | 本复核以独立实测出证；复权口径无第三套（本单不涉复权）；`data/` 不受 git 跟踪（`.gitignore:4`），改动以 sha256+diff.patch+before.py 锁死取证、逐值核实一致 |
| R8 计划字段开仓前 | N/A | — |
| R9 IS 分解不含未成交 | N/A | — |
| R10 模拟盘标准 | N/A | — |
| R11 角色不得越权代写复核报告 | **PASS** | 本报告由测试/质量真独立会话产出，非架构/守门人代写；报告 mtime 晚于复核单 |
| R11.1 批量索引逐行同步 | **PASS** | 不改 #5029/#5030 索引（守门人维护）；报告落盘即交付 |
| R12 策略线禁 DS 前缀 | **PASS** | 本单 SL- 前缀 |

**重点（派单 §四）**：R7 复权无第三套（不涉）；R11 独立复核成立；R11.1 时序满足；R3 未消耗（OFFICIAL 产物旧串 + mtime 实证）。

## 四、D 项登记

- **D-1（交付 §三行6 hunk 计数笔误）**：交付称「6 处 hunk」，实测 **7 个 hunk**（D-3 声明、docstring 标题、docstring ⑤段、`n_exceeds_channel=[]`、append、D-4b 注释、health 新键）；7 处经逐条核对**全在描述/留痕层**，不影响结论，仅计数需更正。
- **D-2（架构观察项 O-1~O-4，复核确认、交守门人）**：O-1 `N_TOL_UNIVERSE=10` 重复声明两处（值同、行为零影响）；O-2 越通道仍未并入 `fields`（本单仅 `comparison_health` 留痕，`pollution` 逐期表不落产物）；O-3 既有 OFFICIAL 产物仍带 D-3 旧串（声明只对未来生效，复跑会重写已结案 #5026/#5027 产物且 R3 已行使 → 本单未复跑，是否补注记交守门人拍板）；O-4 台账预取 AR-100 被占用、架构顺延 AR-102。均属观察/流程项，不影响本单 A1–A8 判定。
- **D-3（复核方自查）**：全程只读；临时件仅 `/tmp/slqa129_*`、`/tmp/slar035/before.py`（结案同批删）；未改 `虚拟团队/流转/` 除本报告外任何文件；未跑 official、未写库、未判 gate、未代签、未 git add/commit。

## 五、结论：**PASS**

A1–A8 全 PASS，R11 三问闭环，锁死区零动，R1–R12 + R11.1 无 FAIL（不涉项 N/A）。三项微修经独立 diff + 直读 + 只读 harness 复跑（10 PASS/0 FAIL）确认：D-3 声明三源一致、D-4a 越通道留痕精确限定且不改判定、D-4b 注释与常量一致；`LOCKED_CONFIG_SHA256`/`AR067_ANCHOR`/`N_TOL_UNIVERSE`/`DERIVED_REL_TOL`/`compare_to_anchor` 判据逐行未动；R3 未复消耗、既有产物零改写。

**建议**：守门人可走 gate → 结案 #5029。D-1 计数笔误在结案文档顺带更正；D-2（O-1~O-4）按观察项随结案留痕或另立描述层微修。

*测试/质量（真独立会话） · 2026-12-22 · SL-QA-129 · SL-AR-035 D-3/D-4 描述层微修独立复核*