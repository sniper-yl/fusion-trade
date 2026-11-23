# 复核报告 · DS-QA-047 · 独立复核 DS-DE-115（对账 B 侧逐票因子落库表补建·方案①）（测试/质量）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件/脚本）
> **复核单**：`派单-DS-QA-047-独立复核-DS-DE-115对账B侧因子落库表补建-测试质量.md`
> **复核对象**：`交付-DS-DE-115-DA-CMN-02对账B侧因子落库表补建-数据工程.md`（mtime 2026-11-20 17:32:05）+ `data/dsde115/` 全证据 + `scripts/dsde115_*.py` + `scripts/de038_parity_check.py`（改后 md5 `bc6a564f…`）
> **取证隔离**：`data/dsqa047/`（`qa_verify.py` + `qa_evidence.json`，全程 mode=ro 只读，不写库、不改脚本/交付件、不判 gate、不触 OOS）
> **结论定级**：**PASS_WITH_CAVEAT（建表与改造真实达标 · 3 项 CAVEAT · 仍无真实跨源实测值）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单-DS-DE-115 16:19:06 < 建表 17:18:21 < 因子作业 17:27:39 < de038 批跑 17:28:51 < 交付 17:32:05 < 本报告 20:0x | ✅ |
| 2 | 首屏署名「测试/质量真独立会话」 | 本报告首屏署名 | ✅ |
| 3 | 证据可复跑 | `data/dsqa047/qa_verify.py` + 单测 + dry-run 独立重跑，输出 `qa_evidence.json` | ✅ |

**独立重跑命令**：
```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
$PY data/dsqa047/qa_verify.py                     # 输出 qa_evidence.json（结论 PASS）
$PY scripts/dsde115_test_compare.py               # 单测 12 用例
$PY scripts/dsde115_dryrun_parity.py              # dry-run 双路径
```

---

## 一、常规五项独立复核

### 1. 建表真实性 —— PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 表存在 | `store_sys_realtime.db.post_close_daily_factors` 存在 | ✅ |
| 行数 | **2728 行**（trade_date=2026-11-19 单一期） | ✅ 与 PM 实测一致 |
| 主键 | `(code, trade_date)` | ✅ UPSERT 幂等 |
| 字段齐 | 9 字段全齐：code/trade_date/factor_json/price_caliber/source_tag/hist_rows/as_of/ingested_at/note | ✅ 与契约逐字段一致 |
| schema md5 | `a5cf9da2712655203e651d9d5ab78063` | ✅ 与交付件一致 |
| price_caliber | **2728/2728 全 `raw`** | ✅ 口径列级固化生效 |
| source_tag | 2728/2728 = `post_close_pipeline_raw` | ✅ 如实标注（非"独立第二数据源"冒称） |
| 因子键数 | 抽样 500 行全部 23 键 | ✅ 与 A 侧同构 |
| **建表时零数据行（R1）** | `create_table_summary_20261120_171821.json` → `row_count_after=0` | ✅ 建表不造数 |

**留痕**：建表前备份 `ce4bdd1d…`、建表后 `c3f65428…`、schema md5 在位。

---

### 2. B 侧写入源 —— PASS

**代码独立核查**（`scripts/dsde115_post_close_factors.py`）：

| 核查项 | 实测 | 判定 |
|---|---|---|
| 生产库只读 | `sqlite3.connect(f"file:{PROD_DB}?mode=ro", uri=True)` | ✅ |
| 唯一入口（R4） | `from src.indicators import compute_all`，全脚本无手写指标公式、无 talib | ✅ 零旁路 |
| raw 未复权 | 读 `stock_daily` OHLCV 原始列，不乘 adj_factor | ✅ |
| **防造数硬闸 1** | `if trade_date > max_prod: return 2`（目标日超生产库最新日即拒写） | ✅ 禁旧日期顶替 |
| **防造数硬闸 2** | `if code not in today_rows: skipped_no_row += 1; continue`（当票无 post_close 行跳过不写） | ✅ 禁估算填充 |
| 实跑结果 | pool=2731 / written=2728 / skipped=3 / errors=0 / 39.5s | ✅ 与交付件一致 |

**独立验证**：3 只跳过票在 de038 侧呈现 `B_factor_rows` 缺行 → NOT_RUN（语义正确，不掩盖）。

---

### 3. 口径契约（关键 · DS-DE-112 同型坑）—— PASS

**独立复算（本次核心证据）**：

取 A 侧 11-20 三只票的 `factor_json`，与「生产库 `stock_daily`(≤11-19) + 11-20 当日 bar 拼接 → raw 路径 `compute_all`」重算结果比对：

| 标的 | A 侧因子数 | 共同键 | 精确吻合 | max_rel |
|---|---|---|---|---|
| sh.600004 | 23 | 23 | **23/23** | 0.0 |
| sh.600006 | 23 | 23 | **23/23** | 0.0 |
| sh.600017 | 23 | 23 | **23/23** | 0.0 |

→ **`price_caliber='raw'` 契约成立**，A 侧数值口径确为「raw 未复权 + `compute_all` 唯一入口」。

**hfq 误用敏感性独立实测**（验证交付件"误用 hfq 必现 100% 假 MISMATCH"判断）：

| 标的 | 可比因子 | 超 0.001 阈值 | max_rel | 越界因子 |
|---|---|---|---|---|
| sh.600004 | 11 | 3 | **1.0（100%）** | macd_dea / macd_dif / macd_hist |
| sh.600006 | 11 | 3 | **1.0** | 同上 |
| sh.600017 | 11 | 3 | **1.0** | 同上 |

→ **交付件判断成立且偏差比其自述更严重**：交付件称 macd_dea 偏差 37.6%，本次独立实测为 **rel=1.0（100%，即符号级反转）**。macd 族在零轴附近分母极小导致相对差放大到极限。若 B 侧误用 hfq，第 2 项必现 macd 族 100% 假 MISMATCH → **`price_caliber` 列固化 + 对拍拒收非 raw 行是必要且有效的防御**（代码 `if cal != "raw": continue` 已验证在位）。

**判定**：口径契约成立，防御到位。

---

### 4. de038 第2项改造 —— PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 死代码删除 | `de038_txt.count("cmp_notrun += 1") == 0` | ✅ 原 L195~212 无条件 NOT_RUN 已彻底清除 |
| 对拍核心单一来源 | `def compare_factor_maps(` 模块级函数，`run_checks` 与单测/dry-run 共用 | ✅ 逻辑单一来源 |
| B 侧改读新表 | `"post_close_daily_factors" in de038_txt` | ✅ |
| 拒收非 raw 行 | `if cal != "raw": continue` | ✅ |
| 阈值取严 | `"indicator_rel_parity": 0.001` + 契约原值 `"indicator_rel": 0.005` 保留供追溯 | ✅ 取严未放宽 |
| 其余项零改动 | diff 仅 3 处 hunk（阈值 + 新函数 + 第2项），第 1/3~7 项未触 | ✅ |
| 状态语义 | B 侧无行 → `NOT_RUN`（写明原因，不补默认）；有行 → PASS/MISMATCH | ✅ |
| md5 | 改后 `bc6a564f295e6d9c940dc926789409d0`（与交付件一致）、备份 `4700a9a7…` | ✅ |

---

### 5. 验证矩阵 —— PASS（但见 §二 CAVEAT-1）

| 验证项 | 独立重跑结果 | 判定 |
|---|---|---|
| 单测 12 用例 | **12/12 ALL PASS**（含阈值边界、双侧 NULL、缺 code、A=0、负值、多码） | ✅ |
| dry-run 纯对拍 | `pair_pass=920, pair_mismatch=0, max_rel=0.0` | ✅ 与交付件一致 |
| dry-run 注入 3×1% | `pair_mismatch=3, codes_mismatch=3, max_rel=0.01`，精确命中 3 对 | ✅ 与交付件一致 |
| 改造后 de038 真实报告 | `parity_report_2026-11-20T17-28-51plus08-00.json` 第2项=`NOT_RUN`（B 侧 11-20 无行，诚实） | ✅ 未冒充 PASS |

---

### 6. 零越权 —— PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 生产库 mtime | `2026-11-20 14:17:57`（未变，早于派单 16:19） | ✅ 零写 |
| `src/indicators/` | 最大 mtime `2026-11-13 17:11:30`（作业期未改） | ✅ 零改 |
| 未判 gate / 未触 OOS / 未升 admission | 脚本无相关操作 | ✅ |
| 既有产物 | `data/dsde108/`、`data/de038/` 历史报告未动（R7 只追加） | ✅ |
| 未写复核报告 | 本报告由测试/质量独立产出 | ✅ R11 |

---

## 二、三项关注点独立裁定（派单 §四）

### CAVEAT-1 · 阈值 0.001 vs AR-049 契约 0.005：**合规但需架构知悉 + 存在假 MISMATCH 风险**

**裁定：取严方向合规，不违反"不得放宽"红线；但属对架构契约执行口径的偏离，须架构知悉追认，且存在过严误报风险。**

1. **合规性**：R5 红线要求"阈值不得放宽"，0.001 < 0.005 为收紧，**方向安全**；且契约原值 `indicator_rel: 0.005` 保留在 `THRESH` 中供追溯，未删除、未篡改。
2. **但属契约偏离**：0.005 是架构 AR-049 定的口径，DS-DE-115 单方面收紧到 0.001，实际改变了第2项的执行判据。**"取严"不等于"无需确认"** —— 架构应知悉并确认（交付件已在 precheck §6 上报，符合报告义务）。
3. **实质风险（须明确提示）**：0.001（0.1%）对**零轴附近因子**（macd_dif/macd_hist 尤其）是极严阈值。本次实测显示 macd 族在口径微小差异下相对差可达 100%。真实跨源对拍时（A=neodata 快照价、B=交易所收盘价），收盘价本身可能有 0.01%~0.1% 差异，经 macd 族分母放大后，**很可能触发大量假 MISMATCH**。建议：11-21 真实补跑后，若出现 macd 族集中 MISMATCH，应判为**阈值过严+零轴放大**而非数据错误，届时需架构裁定是否对 macd 族采用绝对差而非相对差，或分层阈值。
4. **建议**：维持 0.001 但**在报告中显式标注其副作用风险**；架构确认时一并裁定"零轴近零因子如何处理"。

### CAVEAT-2 · adj_factor 全 NULL 上报：**充分**

**裁定：上报充分，已满足 R7「无实测证据不采信自述」与如实报告义务。**

- **独立确认属实**：近 10 个交易日（11-09~11-19）`adj_factor` 非空数 **全部为 0**（每票 5216~5218 行 100% NULL），11-20 无数据。与交付件 precheck §2 及 §六上报事项① 完全一致。
- **上报层级充分**：交付件在 ①§二自检2 标 `hard_precondition_flag`「关键发现」；②§六上报事项① 明确归 DS-DE-117 回填链、明确非本单范围。**双重标注，非藏在附注里**。
- **补充风险提示（复核新增）**：该缺口不仅卡 de038 第3项（复权对账），**也意味着 B 侧任何 hfq 类计算路径物理不可用**。本单走 raw 口径故不受阻，但 `price_caliber='raw'` 的固化目前仅靠作业脚本硬编码字符串 `"raw"`，无数据库级 CHECK 约束。若未来 adj_factor 回填后有人改作业走 hfq，表内既有 raw 行与新 hfq 行会并存，虽 de038 侧有 `cal != "raw"` 过滤兜底，但**更稳妥做法是在 DDL 层加 `CHECK(price_caliber='raw')`**。建议纳入架构确认表契约时一并考虑。

### CAVEAT-3 · 表字段契约转架构确认：**本复核不代裁**

**裁定：按派单 §四要求，本复核不替架构裁定表字段契约。**

- 交付件已明确标注「待架构确认定稿」（precheck §1 note、§六上报事项③），并说明"架构后续调整以 ALTER/追加方式处理"。
- 本复核仅认证**当前实施的字段集与交付件自述一致且可用**（9 字段实测齐备、schema md5 匹配），**不认证该字段集是否为架构最终定稿**。
- 待架构出具确认后，若有调整，需另立单 ALTER 并重跑验证。

---

## 三、复核新增实质发现（重要 · 非交付件瑕疵，属口径认知边界）

### 发现：dry-run 的"PASS 路径"是**同源重算**，不是真实跨源对拍

**事实**：`dsde115_dryrun_parity.py` 的 A 侧由「`stock_daily`(≤11-19) + 11-20 当日 bar 拼接 → `compute_all`」重算得到，B 侧来自「`dsde115_post_close_factors.py` 用同一 `stock_daily` 数据 + 同一 `compute_all` 计算」落库。

→ **A/B 两侧数据源相同、入口相同、算法相同**，必然 `rel=0`。dry-run 验证的是：
- ✅ `compare_factor_maps()` 函数逻辑正确（能统计、能判阈值）
- ✅ 管道能跑通、能抓出人为注入的偏差
- ❌ **不能**证明真实跨源数据（neodata 快照价 vs 交易所 post_close 价）会 PASS

**为什么这不构成造假**：交付件 §一已明确写"对 40 只票用当日独立重算当 A 侧"，未声称是真实跨源；§四表格也如实标注"dry-run 纯对拍 → PASS 路径通"。**表述诚实，无冒充**。

**但必须在报告中点明**：真实跨源差异（收盘价可能差 0.01%~0.1%）在 0.001 阈值下是否全 PASS，**目前完全未知**，须等 11-21 A/B 同日数据齐备后真实补跑才能确定。这与 CAVEAT-1 的假 MISMATCH 风险相互印证。

### 发现：交付件自述的 hfq 偏差幅度偏保守

交付件称「macd_dea 末值偏差高达 37.6%」，本次独立实测为 **rel=1.0（100%）**。方向上交付件判断正确（hfq 不可用），但**低估了偏差规模**。不影响结论（契约成立、防御必要），仅记录事实差异。

---

## 四、结论：PASS_WITH_CAVEAT

### 逐项汇总

| # | 复核项 | 判定 | 依据 |
|---|---|---|---|
| 1 | 建表真实性 | **PASS** | 2728 行 / 9 字段齐 / PK 正确 / schema md5 匹配 / 全 raw / 建表零行 |
| 2 | B 侧写入源 | **PASS** | mode=ro / `compute_all` 唯一入口 / 双硬闸防造数 / 2728-3 如实 |
| 3 | 口径契约 | **PASS** | 独立重算 23/23 精确吻合 max_rel=0；hfq 误用实测 rel=1.0 确证不可用 |
| 4 | de038 第2项改造 | **PASS** | 死代码清零 / 单一来源函数 / 阈值取严 / 拒收非 raw / 其余项零改动 |
| 5 | 验证矩阵 | **PASS** | 单测 12/12 / dry-run 920+3 独立复现 / 真实报告 NOT_RUN 诚实 |
| 6 | 零越权 | **PASS** | 生产库 mtime 未变 / src 未改 / 不判 gate / 不触 OOS |

### CAVEAT 三条

1. **阈值 0.001 取严合规但需架构知悉**：方向安全、契约原值保留、已上报；但 0.001 对零轴近零因子（macd 族）极严，真实跨源对拍很可能触发假 MISMATCH，需架构裁定零轴因子处理方式。
2. **adj_factor 全 NULL 上报充分**：独立确认近 10 日 100% NULL 属实，交付件双重标注到位，归 DS-DE-117 链明确。建议架构定契约时考虑 DDL 层加 `CHECK(price_caliber='raw')` 强化防漂移。
3. **表字段契约待架构确认**：本复核不代裁，仅认证当前实施字段可用。

### 边界（严格按派单 §四）

- **复核放行 ≠ de038 第2项出实测值 ≠ R5 死线闭环 ≠ DS-DE-108 结案**
- 本次第 2 项仍为 `NOT_RUN`（B 侧 11-20 无数据，物理上不可得，非失败）
- **真实 PASS/MISMATCH 实测值须等** 11-21：DS-DE-117 生产库入库 → `dsde115_post_close_factors.py` 落 11-21 因子 → A 侧快照 → 补跑 de038 四项全出实测值 → **另立 R11** → PM 粗评
- **dry-run 不能替代真实跨源对拍**（见 §三发现）
- 本复核只认证「建表与改造真实」，不认证覆盖度/对账达标

---

## 五、依据链

- `派单-DS-QA-047-独立复核-DS-DE-115对账B侧因子落库表补建-测试质量.md`（§二前置核实 / §三常规五项 / §四边界）
- `交付-DS-DE-115-DA-CMN-02对账B侧因子落库表补建-数据工程.md`（mtime 17:32:05）
- `data/dsde115/` 全证据：`precheck.json`（5 项 GREEN + 6_contract）、`caliber_check.json`、`create_table_summary_20261120_171821.json`、`factor_job_summary_2026-11-19_172819.json`、`dryrun_parity_output.log`、`de038_parity_check_dsde115.diff`
- `scripts/dsde115_create_factors_table.py` / `dsde115_post_close_factors.py` / `dsde115_test_compare.py` / `dsde115_dryrun_parity.py`
- `scripts/de038_parity_check.py` L90（`compare_factor_maps`）/ L224~283（第2项改造）
- `src/data/realtime/indicators_bridge.py`（A 侧路径同源 `compute_all`）
- `data/de038/parity_report_2026-11-20T17-28-51plus08-00.json`
- `裁定-DS-AR-049` §四/§五、`裁定-DS-AR-050` §一并案
- `data/dsqa047/qa_verify.py` + `qa_evidence.json`（本次独立复核取证全链路）
- `01-红线与约束.md` R1/R4/R5/R7/R11

---

*测试/质量独立复核 · 2026-11-21 20:0x · DS-QA-047 · 结论 PASS_WITH_CAVEAT（建表与改造真实达标 · 3 项 CAVEAT · 第2项仍无真实跨源实测值）· R11 三机械校验过、证据可复跑*
