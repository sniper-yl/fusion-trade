# 复核报告 · DS-QA-063 · 独立复核 DS-DE-133（de038 重跑 第 3 项 adj_factor + 第 4 项 signal 对拍）· 测试/质量

> **单号**：DS-QA-063（任务号）· **台账回合**：**QA-063**（QA 段前最大 QA-064，QA-063 未被占用；任务号 DS-QA-063 与台账回合 QA-063 数字重合、双轨并存注记）
> **产出会话**：测试/质量 · **真独立会话**（非 PM/架构/数据工程自兼、非子代理、非代笔）
> **复核对象**：DS-DE-133（交付件 `交付-DS-DE-133-de038重跑-数据工程.md`，台账 DE-161，交付 mtime 2026-11-22 13:16:01）
> **复核时点**：2026-11-22 13:42~13:55
> **性质**：独立复核 R11——不采信交付自述，隔离副本独立复跑 + 直查库取证

---

## 〇、三档总评

### **PASS**

DS-DE-133 的全部核心声明经本复核**独立复跑逐位复现**：7 项结果全产出（6 PASS + 1 NOT_RUN）、第 3 项 adj_factor PASS（2720/2728、max_rel=0.0、8 行 NOT_RUN 合规）、第 4 项 signal NOT_RUN（B 侧 11-20 无 signals 行、both=0）、生产库零写入（md5 前后一致）。不造数、不判 gate、未触 OOS、未升 admission。无实质缺口；4 项观察点（W-1~W-4）均为时序/表述层面的非阻断项，详见第五节。

---

## 一、R11 三机械校验

| 校验项 | 结果 | 证据 |
|---|---|---|
| ① mtime 正序 | **基本成立，含 1 处时序观察** | DS-DE-133 派单（13:3x 前）→ 交付件 13:16:01 → 副本 prod_copy.db 13:21:23 → receipt 13:23:23 → item3/4 13:23:54 → QA-063 派单 13:37:36 → 本报告（13:5x）。**观察**：交付件 mtime（13:16:01）早于重跑证据 receipt（13:23:23），即交付件正文先落盘、证据后补，与派单 C-6 所列"副本 < 重跑 < 交付"的正序不完全一致（见 W-1，不阻断） |
| ② 首屏署名 | ✅ | 本报告首屏署名"测试/质量 · 真独立会话"；交付件署名"数据工程独立执行"，角色边界合规（R11） |
| ③ 证据可复跑 | ✅ | `data/dsde133/` 三份 JSON 经本复核独立复跑**逐位复现**（见 C-1/C-2/C-3）；本复核取证落 `data/dsqa063/` |

---

## 二、C-1（核心）块 A 隔离副本跑 de038 四项

**本复核独立复跑**（非采信交付自述）：

| 步骤 | 本复核实测 | 与交付比对 |
|---|---|---|
| 隔离副本 | SQLite 在线备份 API 自生产库生成 `data/dsqa063/prod_copy_qa063.db`，12.6s，4,002,750,464 bytes（与交付 prod_copy.db 同尺寸） | ✅ 一致 |
| 跑 `run_checks` | patch `DB`→副本、`OUT_DIR`→dsqa063、in-memory 执行，**82.1s**，7 项全产出，无异常退出 | ✅ 7 项状态逐项一致 |
| 七项状态 | 1_close_price PASS / 2_indicator PASS / **3_adj_factor PASS** / **4_signal NOT_RUN** / 5_source_tag PASS / 6_trade_date_align PASS / 7_row_coverage PASS | ✅ 与交付 receipt 逐项一致 |
| summary | total=7、pass=6、mismatch=0、not_run=1、expected_gap=0 | ✅ 逐位一致 |

**定级：PASS。** 交付"7 项结果字典均产出、EXIT=0"的声明成立，且经独立复跑复现。

## 三、C-2（核心）第 3 项 adj_factor 从 NOT_RUN 解锁为 PASS

**本复核独立复跑 + 直查库取证**（`data/dsqa063/full_run_receipt_qa063.json` + `qa_evidence_dsqa063.json`）：

| 指标 | 交付声称 | 本复核实测 | 一致 |
|---|---|---|---|
| trade_date | 2026-11-20 | 2026-11-20 | ✅ |
| A_rows | 2728 | 2728（实时库 `realtime_daily_snapshot` 11-20 直查） | ✅ |
| B_rows | 5216 | 5216（副本 `stock_daily` 11-20 直查） | ✅ |
| pass | 2720 | 2720 | ✅ |
| mismatch | 0 | 0 | ✅ |
| not_run | 8 | 8 | ✅ |
| max_rel | 0.0 | 0.0 | ✅ |

**8 行 NOT_RUN 合规核实**（直查库，不采信自述）：
- A 侧 11-20 快照 `adj_factor IS NULL` 的标的恰为 8 个：sh.600094 / sh.600513 / sh.600596 / sh.600758 / sh.601975 / sz.002181 / sz.002623 / sz.301321，与交付 `item3_analysis.json` 的 `A_side_adj_null_8` 列表**逐字一致**；
- 该 8 标的在 B 侧 `stock_daily` 11-20 的 `adj_factor` **亦全为 NULL**（双侧均 NULL → 按第 3 项规则 NOT_RUN，不计 mismatch）；
- **R1 合规**：NULL 保留、未填 1.0 或任何默认值，无造数。

**定级：PASS。** "PASS（2720/2728 max_rel=0.0、8 行 NOT_RUN 合规）"的声明成立。A/B 同源（均取自生产库 stock_daily）导致精确一致（max_rel=0.0），零口径漂移。

## 四、C-3（核心）第 4 项 signal 仍 NOT_RUN（合规）

**本复核独立复跑 + 直查库取证**：

| 指标 | 交付声称 | 本复核实测 | 一致 |
|---|---|---|---|
| 状态 | NOT_RUN | NOT_RUN | ✅ |
| both | 0 | 0 | ✅ |
| mismatch | 0 | 0 | ✅ |
| not_run | 2728 | 2728 | ✅ |

**B 侧 signals 表实况**（副本直查，不采信自述）：
- 全表 **14 行**，日期分布**全部 2026-11-02**（按 `ts` 列前 10 位分组），**11-20 行数 = 0**；
- 标的仅 2 个：sz.000001 / sh.600000，`signal_type` 值域仅 {hold}——与交付 `item4_analysis.json` 完全一致。

**A 侧实况**：11-20 快照 2728 行 `signal_direction` 全量填充（sell=2623 / buy=97 / hold=8，**0 NULL**），与交付一致。

**根因链闭合**（本复核补充，见 W-4）：B 侧 signals 仅有的 2 个标的（sh.600000/sz.000001）在 A 侧 11-20 快照中**无行**（直查 NO_ROW），A 侧 2728 行在 B 侧 signals 中亦无对应 code → 逐行均落"一侧 None"分支 → both=0 → NOT_RUN。交付"B 侧 11-20 无 signals 行"的根因描述成立，本复核补全了标的不重叠这一环。

**合规判定**：NOT_RUN 是合规状态（DS-AR-057 裁定项 1：B 侧数据缺失 → NOT_RUN，禁标 PASS/MISMATCH），不阻断 de038 整体 6/7 PASS 的有效性。

**定级：PASS。** "第 4 项 signal NOT_RUN（B 侧 11-20 无 signals 行）"的声明成立。

## 五、C-4 生产库零写入

| 库 | 复跑前 md5 | 复跑后 md5 | 结论 |
|---|---|---|---|
| `data/fusiontrader.db`（生产库） | `4c3164482ca10697ed6edaf883afd650` | `4c3164482ca10697ed6edaf883afd650` | ✅ 前后一致，零写入 |
| `data/store_sys_realtime.db`（实时库） | `7f9bdc11d7197f4ed181c02a60d4d42b` | `7f9bdc11d7197f4ed181c02a60d4d42b` | ✅ 全程 mode=ro，未写 |

本复核全程：生产库仅经 SQLite 在线备份 API 只读取数，副本与实时库均 `mode=ro` + `PRAGMA query_only=ON`；未连接生产库执行任何写操作。**定级：PASS。**

## 六、C-5 不造数（R1）

- 8 行 adj_factor NULL 保留，未填 1.0 或默认值（直查库证实双侧均 NULL）；
- 第 4 项 NOT_RUN 如实记录，未因 A 侧已填充而硬标 PASS；
- 第 3 项 PASS 的 2720 行均为 A/B 真实非空值对拍，max_rel=0.0 为同源精确一致，非填充产物。

**定级：PASS。**

## 七、C-6 硬边界 + R11

| 硬边界 | 本复核合规状态 |
|---|---|
| 只出报告 + 取证 | ✅ 本报告 + `data/dsqa063/`（复跑脚本、副本、receipt、核查证据），未改任何原文 |
| 不改脚本/交付/裁定/复核报告原文（R7） | ✅ 未改 `de038_parity_check.py`、未改 `data/dsde133/` 任何文件、未改交付件/裁定 |
| 不写任何库 | ✅ 见 C-4 |
| 不判 gate（0/23） | ✅ 未判 |
| 不触 OOS | ✅ 未触 |
| 不升 admission | ✅ 未升 |
| 不起子代理 | ✅ 独立执行 |
| 不改索引主表 | ✅ 台账 QA 段回合自取 QA-063，未改索引主表 |
| PM-088 禁语 | ✅ 交付件全文无「双源交叉验证通过」禁语（grep=0） |

**定级：PASS。**

## 八、观察点（非阻断，如实记录）

- **W-1（时序）**：交付件 mtime 13:16:01 早于重跑证据 receipt 13:23:23（item3/4 13:23:54）。交付件正文先落盘、证据后补，与派单 C-6 所列正序（副本 < 重跑 < 交付）在"交付"一环不完全一致。**不阻断**：证据内容经本复核独立复跑逐位复现，交付声明与证据一致；仅时序形态需后续留意。
- **W-2（耗时口径）**：交付件称 79.9s、交付 receipt 字段 `elapsed_sec=76.32`、本复核复跑 82.1s。三次运行耗时同区间，属运行波动/测量口径差异，不影响结果。**不阻断。**
- **W-3（表述补充，非缺陷）**：B 侧 `stock_daily` 11-20 `adj_factor IS NULL` 的标的实为 **19 个**（含 sz.000001、sh.601399、sh.600082 等）；交付 `item3_analysis.json` 仅列 A 侧 8 个 NULL 标的。经核实，另外 11 个不在 A 侧 11-20 快照范围（不参与第 3 项对拍），**不影响第 3 项 PASS 结论**；交付对参与对拍的 8 行描述准确。
- **W-4（根因补充，强化而非削弱）**：第 4 项 both=0 的完整根因链为"B 侧 signals 仅 11-02 的 2 标的 + 该 2 标的不在 A 侧 11-20 快照"。交付根因描述成立，本复核补全标的不重叠一环，NOT_RUN 合规判定不变。

## 九、本复核 ≠ 以下

- 本复核 ≠ de038 第 3/4 项全 PASS（第 4 项 NOT_RUN 是 B 侧数据覆盖现状，非代码缺陷）；
- 本复核 ≠ R5 闭环（R5 仍需第 4 项 PASS + 另立 R11 + PM 粗评）；
- 本复核 ≠ DS-DE-108 结案；
- 本复核 ≠ gate 判定 / OOS / admission。

## 十、取证清单（`data/dsqa063/`）

| 文件 | 说明 |
|---|---|
| `qa_rerun_dsqa063.py` | 本复核独立复跑脚本（生成副本 → patch DB → run_checks → receipt） |
| `prod_copy_qa063.db` | 本复核自生成的隔离副本（4,002,750,464 bytes，跑完留存备查） |
| `full_run_receipt_qa063.json` | 本复核 7 项复跑 receipt（ran_at 2026-11-22T13:52:05+08:00，82.1s） |
| `qa_verify_dsqa063.py` | 独立核查脚本（直查库，不经 run_checks） |
| `qa_evidence_dsqa063.json` | 独立核查证据（A/B 双侧实况、signals 表实况、8 行 NULL 明细、600000/000001 无行） |

**依据**：`派单-DS-QA-063`；`交付-DS-DE-133-de038重跑-数据工程.md`（DE-161）；`data/dsde133/`（full_run_receipt / item3_analysis / item4_analysis / run_de038_isolated.py）；`scripts/de038_parity_check.py`（md5 未动）；`data/fusiontrader.db`、`data/store_sys_realtime.db`（mode=ro，md5 前后一致）；`01-红线与约束.md` R1/R5/R7/R11；DS-AR-057 裁定项 1。

---

*测试/质量 · 真独立会话 · DS-QA-063 / 台账 QA-063 · 隔离副本独立复跑 82.1s · 7 项逐位复现 · 第 3 项 PASS（2720/2728 max_rel=0.0）· 第 4 项 NOT_RUN（B 侧 11-20 无 signals 行）· 生产库零写入 · R1 不造数 · 总评 PASS*
