# 复核报告 · SL-QA-131 · SL-AR-037 O-3 G5 核查 + O-4 审计链/更正方式裁定独立复核 · 测试/质量

> **单号**：SL-QA-131（#5035，状态「执行中」）　**主体**：SL-AR-037（#5034，待复核）　**复核人**：测试/质量（真独立会话，非 PM/守门人/架构）
> **复核对象（两份）**：① `交付-SL-AR-037-O3G5核查O4审计链裁定-架构.md`（474 行；原文 202 行 + 末尾 R7 更正节，触发=补充指令 AR-114）② 该 R7 节对 601 行归属的结论
> **派单 mtime**：2026-12-22 13:23:31（范围已扩 6→9 条，R11.1 声明：旧结论作废）
> **交付 mtime**：2026-12-22 14:30:09（474 行）　**补充指令 mtime**：2026-12-22 14:51（含守门人 R7 自纠 AR-119）
> **本报告 mtime**：2026-12-22 14:5x（晚于派单/交付/R7 节，满足 R11.1）
> **取证**：`python3 -I` + `file:data/fusiontrader.db?mode=ro`（生产库零写）+ `/tmp/o4_shadow_qa.db` 影子库（只读抽行重建，仅 3 因子 607 行，执行 R7 SQL 验写后可达性）

## 独立性声明（R11 必填）

本报告全部数字由复核方独立产出，**不采信架构自述、守门人 §零 数字与 PM 对账**：E1–E4 直接 `mode=ro` 复跑；601 行属性、三硬编码行、孪生行等值、术语/代码行号均自读自验；P-1 写后可达性**自建 /tmp 影子库**（只读 URI 抽 607 行重建同 schema + 唯一索引，执行 R7 SQL 后跑 C1–C13），未 `cp` 生产库、未在生产库执行任何写。全程未改码、未改索引、未判 gate、未消耗 R3（未跑 `--official`）。

## 一、九条判据逐项独立取证

| # | 判据 | 独立实测 | 判定 |
|---|---|---|---|
| **O-3** G5 已实现 | `src/factors/validation.py::_cross_section_turnover` **:271** 在位；**:394-411** `gate5=_tc["turnover_ok"]`→`gates_all=[...,gate5,...]`；`git log -S "_cross_section_turnover"` **仅 `d703e49`**（初始提交） | 实证一致：G5 自始实现并计入 `passed` | **PASS** |
| **O-3'** 落库不可审计 | `cross_section.py::_persist` INSERT 写 `ic_decay=None`、`turnover_value=None`、`net=None`、`ic_recent/ic_6m/decay_note=None`（`:255-259`）；只读查 `CALIBRATED_CROSS_SECTIONAL` **650 行 turnover/net/ic_decay 非空=0/0/0**；对照 `SINGLE_STOCK_TIMESERIES` **92/92** 有值 | 一致：权威截面路径丢弃 G5/G6 指标，gates 仅布尔不可独立复核 | **PASS** |
| **O-3''** 术语表过期 | `纲领/00-术语表.md:57` 原文「实测截面路径只判 5 项，**G5 未实现**」——与代码（已实现）矛盾 | 一致：过期口径需 R7 更正 | **PASS** |
| **O-4** 更正方式裁定 | SQL 仅 `UPDATE ... SET is_latest=0 WHERE id IN(1335,1336,1337) AND is_latest=1` + `INSERT ... SELECT ... WHERE id IN(1335,1336,1337) AND is_latest=0`；**不含任何 `gates`/`decay_note`/`passed`/指标列的 UPDATE**；新增 3 行 `AUDIT_CORRECTION_PENDING`（gates 7 项 `"pending"`、passed NULL、source=audit_correction） | 一致：方案 A「原行只改状态列 + 新增审计行」落地，未改结论列、未消耗 R3 | **PASS** |
| **F1**（P1 代码缺陷） | `_persist` 无差别丢 G5/G6 指标 → 650 截面行 gates 不可审计 | 一致；归口 DS-DEV-353 O-1（系统线 PM 立项），不在本单 | **PASS（登记）** |
| **F2**（描述层） | `cross_section.py:190` docstring 把「跨因子相关性」叫 **G5**（`DS-DEV-004 (C-6/G5 因子相关性·中性化)`）；而 `validation.py:91` G5=换手率(net≥0)、`:409` 相关性=**G7** | 一致：语义编号漂移属实 | **PASS（登记）** |
| **F3**（数据质量） | `evaluation_method` 有 **1104 行**写长描述文本（"single-stock time-series correlation..."） | 一致：按 method 统计会漏读 1104 行 | **PASS（登记）** |
| **P-1** 写后校验实库可达性 | 见 §二：E1–E4 + 影子库 C1–C13 | 硬判据全部可达；**C10 一处期望值不可达（见 C-1）** | **PASS_WITH_CAVEAT** |
| **P-2** 601 归属 + DSCR | 601 行明确唯一移交 **DS-DEV-353（#682）O-1**（多处）；未在本单裁代码；DSCR 消费被承认（`admission.py:101-105` / `:120,:129 is_admission_basis=False`）；守门人 AR-119 自纠「601 非硬编码、DSCR 污染性质为『未准入滚动行入诊断』非伪造」 | 归属清晰、不越界、未遗漏（守门人已自纠并认同） | **PASS** |
| **P-3** 零结论列改动边界 | SQL 全文核对：无 `gates`/`decay_note`/`passed`/指标列 UPDATE；UPDATE 范围仅 3 id（非 604 全关）；无 `--official`/R3 消耗痕迹（仅声明未跑） | 一致：边界守住 | **PASS** |

## 二、P-1 独立复跑（E1–E5 + 影子库 C1–C13）

**E1–E5（`mode=ro` 直查，生产库零写）**：
- E1 三因子 `is_latest=1`：171=203 / 040=202 / 144=202，**合计 607** ✓
- E2 排除 1335/1336/1337：171=202 / 040=201 / 144=201，**合计 604** ✓
- E3 `CALIBRATED_CROSS_SECTIONAL`（排除 3 id）：**601** ✓（E3b 含 3 id=604）
- E4 `is_latest=1 AND passed=1`（三因子/全库）：**3 / 3**（改前；C5/C6 期望改后 0）
- E5 SL-QA-131 复核报告：本报告即首份（此前不存在）

**601 行属性（R-3/R-4 独立核）**：601 行 `gates` 非空=0、`passed` 非空=0、`ic` 非空=0、`icir`/`window_end` 非空=601/601、`corr_ok` 全 NULL；source=`b3_pointintime` 597 + `rolling_icir` 4。孪生行 1335/1346、1336/1344、1337/1345 的 ic/rankic/icir/t_value/ic_win_rate/n_samples/cross_section_periods/window_end **逐字段全等** → 关停硬编码信号不损失 G1–G3 数值。

**影子库 C1–C13（执行 R7 SQL，生产库零写）**：607 行 → **610 行**；`UPDATE` 3 行、`INSERT` 3 行。

| 校验 | 实测 | 判 |
|---|---|---|
| C1 原三行结论列不变 | 与写前快照逐字段一致 | PASS |
| C2 is_latest | 0/0/0 | PASS |
| C3 AUDIT 行 | 恰好 3 | PASS |
| C4 gates 7 项 pending 无 true | 成立 | PASS |
| C5/C6 passed=1（三因子/全库） | 0 / 0 | PASS |
| C7 CALIBRATED | **601** | PASS |
| C8 逐因子 CALIBRATED | 171=201/040=200/144=200（=601） | PASS |
| C9 n=icir_nn | 171=201/201, 040=200/200, 144=200/200 | PASS |
| **C10** icir+window_end>0 | **171=202/040=201/144=201**（交付件标 171=203 → 见 C-1） | **PASS（硬判据>0）** |
| C11 as_of≤2026-09-30 | 171=199/040=200/144=200（均>0） | PASS |
| C12 唯一索引 integrity/4 列 | ok / 4 | PASS |
| C13 quick_check | ok | PASS |

## 三、R11 三问

1. **独立重跑证据在哪？** E1–E4 `mode=ro` 直查 + 601 行属性 + 孪生等值 + 影子库 C1–C13（`/tmp/o4_shadow_qa.db`）+ 代码行号直读 + `git log -S`。命令与输出见 §二及取证目录。
2. **是否未改码未改库？** 架构全程只读（本复核验证其 SQL 未在生产执行：`AUDIT_CORRECTION_PENDING` 行=0、1335/1336/1337 `is_latest` 仍=1）；复核方亦零写，影子库仅 /tmp。
3. **结论是否由 QA 独立作出？** 是——非复述架构/守门人结论；C10 错值即由本复核独立发现（与守门人 AR-119 巧合一致）。

## 四、R1–R12 + R11.1 逐条

| 红线 | 裁定 | 证据 |
|---|---|---|
| R1 造数 | **PASS** | 未造数；601 行核为合法滚动产物非伪造 |
| R2 滑点 | N/A | 不涉 |
| R3 跳步/复用 OOS | **PASS** | 未跑 `--official`、R3 未消耗；SQL 未在生产执行 |
| R4/R5/R6 | N/A/PASS | 不涉指标双管线/口径对齐；未改试验次数 |
| R7 不删历史/无实测不采信 | **PASS** | R7 形态：原文 202 行一字未删、追加节（patch 内容零删除）；本报告全凭实测 |
| R8/R9/R10 | N/A | 不涉交易/IS/模拟盘 |
| R11 独立复核 | **PASS** | 本报告由测试/质量真独立会话出具，mtime 晚于派单 |
| R11.1 时序 | **PASS** | 报告 mtime（14:5x）晚于派单 13:23 与交付 14:30 |
| R12 SL 前缀 | **PASS** | R7 节出现 `DS-DE-299`/`DS-DEV-353` 仅为移交对象引用，已声明非策略线新立，语义可改写 |

## 五、D 项登记（退回级附注，均须 PM 知悉）

- **C-1（C10 期望值不可达，须更正）**：交付件 §三② C10 写「改后 171=203」，**实测改后可达 = 171=202**（040=201/144=201 正确）。因 1335 自身命中 C10 口径（icir/window_end 非空、is_latest=1），改后降级 → −1。C10 硬判据「必须 ≠ 0」仍成立（202>0），**不构成本单 FAIL**；但若 `DS-DE-299` 写后校验机械按 203 断言，会误 FAIL。**裁定：DS-DE-299 的 C10 写后校验按 171=202/040=201/144=201 执行，不采用交付件 203 错值**（与守门人 AR-119 同判）。
- **C-2（601 source 拆分笔误）**：交付 §二④ 记 `b3_pointintime 598 / rolling_icir 3`，实测 **597 / 4**（rolling_icir id=1338/1340/1342/1343）。不影响 601 总计与结论。
- **C-3（id 笔误）**：交付 §二③③ line 272 记 144 的 rolling_icir `id=1339`，实测 **id=1340**（1339 不存在）。
- **C-4（生产库 mtime 非本单写）**：`data/fusiontrader.db` mtime 14:03 由他任务（SL-DE-143 PIT 等）写，非 SL-AR-037（本单 SQL 未执行，AUDIT=0、is_latest 未变可证）；E1–E4 数字不受影响（本次复跑仍 607/604/601/3）。
- **C-5（R7 形态确认）**：原文 202 行未删、追加 R7 节（patch 内容 0 删除），R7 合规。

## 六、结论：**PASS_WITH_CAVEAT**

O-3 / O-3' / O-3'' / O-4 / F1 / F2 / F3 / P-2 / P-3 全 PASS；**P-1 写后校验硬判据全部可达**（影子库 C1–C13 PASS），唯一偏差为 **C10 期望值 171=203 不可达（应 202）**——属可登记更正项、不阻断写库动作安全性，故判 **PASS_WITH_CAVEAT**。退回归口：仅需更正 C-1（DS-DE-299 写后校验按 202 执行）+ C-2/C-3 笔误，无需退架构重做。

**可进入结案链**：守门人 gate → #5034/#5035 结案；`DS-DE-299` 写库单派出时，写后校验以本报告 §二 C1–C13 亲测值（含 C10=202）为准。

*测试/质量（真独立会话） · 2026-12-22 · SL-QA-131 · SL-AR-037 独立复核*