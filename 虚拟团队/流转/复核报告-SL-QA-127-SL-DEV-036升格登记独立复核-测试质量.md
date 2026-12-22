# 复核报告 · SL-QA-127 · SL-DEV-036 ④ 升格登记独立复核 · 测试/质量

> **单号**：SL-QA-127　**索引**：#5027（主体 #5026 SL-DEV-036）　**台账回合**：AR-095（派发）
> **产出会话**：测试/质量（真独立会话，非 PM / 非守门人 / 非开发）
> **复核对象**：SL-DEV-036 ④ 升格登记——`custom_factor_registry` 写 1 行 `name=gtja191_171` / `holding_period=h5` / `ts=2026-12-19T02:35:36`
> **派单 mtime**：2026-12-19 08:30:00（`派单-SL-QA-127-...md`）
> **本报告 mtime**：2026-12-22 09:35:00（晚于派单，满足 R11.1）
> **取证窗首采样**：2026-12-22 01:09:00
> **取证目录**：`/tmp/slqa127_*`（只读直查输出 + 快照 quick_check；结案同批删）
> **红线源**：`虚拟团队/纲领/04-红线与约束.md`（R1–R12 + R11.1 唯一源）

## 独立性声明

本报告全部数字与结论由复核方独立只读取证得到，不采信开发自述与守门人亲核结论：A1/A2/A5 用 `mode=ro` 只读 URI 直查主库 `custom_factor_registry` / `factor_validation_results`；A3 自行复算 `fp_before.json`→`fp_after.json` 差集（未覆盖任何证据文件）；A4 对 4.6GB 写前快照用 `mode=ro&immutable=1` 跑 `PRAGMA quick_check`；A6 通读脚本 157 行并 MD5 复核；A5 与 `data/sl-dev029/gate1_results_v2.json` 逐值对拍。全程 `mode=ro` 只读，**未运行 `sldev036_registry_promote.py` 任何写/`--official`/`--confirm-execute` 子命令**，未触发 R3、未消耗 OOS（#409）、未写库、未改 registry/LOCKED_CONFIG/期集/门槛/口径。

## 一、A1–A8 逐项独立取证

| # | 要点 | 独立取证（命令/方法） | 实测 | 判定 |
|---|---|---|---|---|
| **A1** | registry 目标行实写 | `mode=ro` 查 `custom_factor_registry` 全行 | schema=`[name,expr,ts,holding_period]`（无 status 列，合 §四口径）；**行数=1**；行=`('gtja191_171','((-1*((LOW-CLOSE)*(OPEN^5)))/((CLOSE-HIGH)*(CLOSE^5)))','2026-12-19T02:35:36','h5')` | **PASS** |
| **A2** | expr 同源 + 复权无第三套 | 库内 expr vs `gtja191_source_map.json` formula 逐字比对；复权关键字扫描 | 逐字**一致**；expr sha256[:12]=`d05a3a458eb4`（符派单）；expr 无「前复权/后复权/adj/qfq/hfq」任一关键字；registry 无 `level_tag` 列、全库无 adj 表被改（仅 registry 变，见 A3） | **PASS** |
| **A3** | 指纹 diff 零越界 | 调用脚本自身 `diff(fp_before,fp_after)` 复跑（**不跑 `--fp-after`/`--diff`**，因二者会覆写证据文件；证据 md5/mtime 未变）；另原文同算法复算当前库 registry/fv 指纹对比 fp_after | fp 覆盖 **67 表**（69 总表−2 sqlite 内部表 sqlite_sequence/stat1）；registry `rows 0→1`（`d41d8cd9…`→`c6a5734b…`）；**复跑** `changed_tables=['custom_factor_registry']`、`unexpected=[]`、`target_changed=['custom_factor_registry']`＝存储 fp_diff；fv `1941 行 md5 9a0eff17edbbec77e3343ef9690b2c6f` 前后**一致**；当前库 registry md5 `c6a5734b`、fv 1941 行 md5 `9a0eff17` 与 fp_after **逐一致**（写后零漂移）；三份证据 md5 `b19e947c…/74ad2c0b…/3e6fa700…` 复核前后未变 | **PASS** |
| **A4** | 写前快照一致 | 快照 `mode=ro&immutable=1` 跑 `PRAGMA quick_check` + 核写前态 | 快照 4,612,161,536 B（符交付）；`quick_check=ok`；registry **0 行**（写前态）；fv 1941 行 | **PASS** |
| **A5** | fv 基线吻合 | `mode=ro` 查 `factor_validation_results` id=1335 + gate1 json 对拍 | id=1335 `factor=gtja191_171` `hp=h5` `passed=1` `ic=0.030660275925312463` `icir=0.6462949203789338` `t_value=9.139990416927278` `level_tag=advice` `is_latest=1`；`gate1_results_v2.json results[275]` 171 的 ic/icir/t **逐位一致** | **PASS** |
| **A6** | 脚本零越权 | 通读 157 行 + 越权词扫描 + MD5 | 唯一写点＝第 93 行单条 `INSERT` + 第 95 行 `commit`；无 UPDATE/DELETE/DROP/ALTER；无 `--official`/`--confirm-execute`/R3 消耗路径；`LOCKED_CONFIG` 仅出现在 docstring「不改」声明；`fingerprint()` 用 `mode=ro`；backup 走统一助手 `db_snapshot.snapshot(...,keep=2)`（签名核实）；MD5 `d974ca578dd94672a752da7963358878`＝交付 §五 | **PASS** |
| **A7** | ③ 配额前提仍成立 | registry/040/144/active 只读核 | registry 仅 171 一行（**040/144 未被写入 registry**，未误计入 active）；040/144 `passed=1 level_tag=advice`（B 类 advisory，按 SL-AR-034 §5.1 不计入 active）；active（2 或更少）**<< N=30**，不触发退役/暂停。⚠ 残留见 D-1 | **PASS**（附 D-1） |
| **A8** | 时序/独立性 | mtime 链 + 会话性质 | 本报告 mtime 2026-12-22 09:35:38 **晚于**派单 2026-12-19 08:30:00；本会话为测试/质量真独立会话（非 PM/守门人代笔）；全程只读、临时取证仅 /tmp | **PASS** |

## 二、R11 三问

1. **独立重跑证据在哪？** A1/A2/A5 主库 `mode=ro` 直查（registry 1 行字段全符、expr 逐字同源、fv id=1335 与 gate1 json 逐位一致）；A4 快照 `immutable=1` `quick_check=ok` 且写前 0 行；A3 独立复算 diff 与存储 fp_diff 完全一致。命令与输出留 `/tmp/slqa127_a1a5a7.txt` 等。
2. **是否未改码未改库？** 复核侧零写：全程 `mode=ro`，未运行脚本任何写子命令；生产库 67 表中仅 `custom_factor_registry` 由开发写入 1 行（diff 证 unexpected=[]），其余 66 表逐表 md5 不变；脚本 MD5＝交付。
3. **结论是否由 QA 独立作出？** 是——非复述开发/守门人结论，本报告基于本会话独立取证；mtime 晚于派单。

## 三、R1–R12 + R11.1 逐条裁定

| 红线 | 裁定 | 证据 |
|---|---|---|
| R1 数据不得造数 | **PASS** | registry 仅写既定 1 行，expr 取自 source_map 既有公式（非编造），ts 为写库真实时刻；67 表仅 registry 变，无任何造数/宽表动作 |
| R2 滑点显式建模 | N/A（不涉回测成交） | 本单仅登记，无回测配置 |
| R3 不得跳步/不得复用 OOS | **PASS** | ④ 走完 SL-AR-034 方案甲 ③→④；本复核**未跑 `--official --confirm-execute`**，R3 由 #409 已消耗不复用；67 表仅 registry 变，OOS 封存数据零触碰 |
| R4 指标不双管线 | N/A（不涉指标计算） | 未触 indicators/ |
| R5 口径对齐校验 | N/A（不涉盘后/实时对拍） | — |
| R6 预注册/试验次数 | **PASS** | 未新增试验、未改 Bonferroni 分母口径；171 沿用 SL-DEV-032 gate1 既有准入结论；N=30 活跃上限远未触及（见 A7） |
| R7 未提交=未交付/无实测不采信自述 | **PASS** | 本复核以独立只读出证（非自述）；已在报告取证；未由复核方 git 提交（结案提交归守门人）；复权口径无第三套（A2） |
| R8 计划字段开仓前 | N/A（不涉交易计划） | — |
| R9 IS 分解不含未成交 | N/A（不涉 IS 分解） | — |
| R10 模拟盘标准 | N/A（不涉模拟盘） | — |
| R11 角色不得越权代写复核报告 | **PASS** | 本报告由测试/质量真独立会话产出，非 PM/守门人/开发代写；报告 mtime 晚于复核单（A8） |
| R11.1 批量索引须逐行同步 | **PASS** | 本复核不改 #5026/#5027 索引（守门人维护）；报告落盘即交付，索引状态由守门人随后同步 |
| R12 策略线禁 DS 前缀 | **PASS** | 本单 SL- 前缀，无 DS 混用 |

**重点三条（派单 §四）**：
- R1 判据口径锁死：171 以 **IS gate1 六门**为准（fv id=1335 gates 六门全 true + Bonferroni m=454），非 OOS 六门——A5 实证。
- R3 一次性判定权未消耗：复核侧未跑 `--official --confirm-execute`，OOS 零触碰。
- R7 复权无第三套：expr 为原始价量公式（无复权变换），复权数据表零改动。

## 四、D 项登记

- **D-1（A7 附记，上游已登记，不阻断）**：
  (a) `factor_validation_results` id=1336(id=1337 for 144) 的 `gates` 字符串仍写「gate1 h20 六门全过 + Bonferroni 显著」，与 SL-AR-034 §5.1「040/144 h20 仅初筛、正式六门未跑、admission pending」冲突——该事实偏差已在 **SL-AR-034 §六 D-5** 登记（非本单 SL-DEV-036 引入）；AR-093 已按 B 类 advisory 处置。
  (b) AR-093 文「正式准入=1(gtja191_171)…171 升 active 后 active=2」的「既有第 1 因子」在 registry 无独立可查落点（registry 写前 0 行、写后仅 171）。两处均为**策略线账务口径**问题，不影响 operative 结论：registry 仅 171、040/144 未误计入、active≪N=30 不触发退役/暂停。建议策略线在 PS 单/对账单中一并对账（本复核只读，不改）。
- **D-2（脚本 mtime 被批量重写，内容稳定）**：`scripts/sldev036_registry_promote.py` mtime=2026-12-20 13:15（晚于 12-19 写库），系批量 mtime 重写所致；其 **MD5 `d974ca57…` 仍与交付 §五一致**，且库指纹/diff 证明实写产出正确，非本单缺陷。
- **D-3（复核方自查）**：本会话全程 `mode=ro` 只读；未跑 `--official`/写子命令；证据仅落 `/tmp/slqa127_*`（结案删）；未改 `虚拟团队/流转/` 除本报告外任何文件；未判 gate、未代签、未 git add/commit。

## 五、结论：**PASS**

A1–A8 全 PASS（A7 附 D-1 上游账务口径留痕，不影响 operative 结论），R11 三问闭环，R1–R12 + R11.1 无 FAIL（不涉项标 N/A）。核心主张全部独立核实：只改目标表 1 行（unexpected=[]）、其余 66 表逐表 md5 不变（fv 1941 行 `9a0eff17` 前后一致）、expr 与 source_map 逐字同源（sha12 `d05a3a458eb4`）、快照 `quick_check=ok` 且写前 0 行、复权口径无第三套、R3 未消耗。

**建议**：守门人可走 gate 复裁 → 结案 #5026（有效因子 1→2）；D-1 两处账务口径建议另立 PS/对账处理，不阻断本单。

*测试/质量（真独立会话） · 2026-12-22 · SL-QA-127 · SL-DEV-036 ④ 升格登记独立复核*