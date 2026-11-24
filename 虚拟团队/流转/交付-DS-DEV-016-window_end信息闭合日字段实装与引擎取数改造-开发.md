# 交付 · DS-DEV-016 · window_end 信息闭合日字段实装与引擎取数改造 · 开发

> **产出会话**：开发（真独立会话，非 PM/架构/数据工程/测试自兼、非子代理）
> **派单**：`流转/派单-DS-DEV-016-window_end信息闭合日字段实装与引擎取数改造-开发.md`（PM 派发，2026-11-24 18:0x）
> **口径唯一来源**：`流转/裁定-DS-AR-062-…-架构.md`（**AR-065**，B 放行，§二.1 `window_end = T_last_closed + H 交易日`）
> **执行**：2026-11-24 18:0x ~ 19:3x
> **状态**：**R-1/R-2/R-3/R-4 全部完成**。加列（六步留痕）、引擎取数改造（`ts≤` → `window_end≤`）、防回填断言、单测（推导可复算 + 末截面未闭合回退 + 引擎过滤）44 项全过。**零越权**：不回填 ts（AR-064）、不造数（window_end 公式推导禁手填）、不改选股主流程、不判 gate/admission/OOS、配置维持 enabled=false、单测隔离 slim。台账 DE 段回合文末追加。交付后 PM 粗评 + 必派 R11。

---

## ⚠️ 首屏 · 结论先行（人话版）

1. **`factor_validation_results` 已加上 `window_end`（信息闭合日）列**，走完六步留痕。存量 1337 行 window_end **全 NULL**（尚未回填——回填归数据工程单 **DS-DE-158**，本单不越界）。
2. **引擎取数改对了**：ICIR 前视过滤从旧的 `ts ≤ as_of` 换成 **`window_end ≤ as_of`**（信息闭合日 ≤ 决策日），旧 ts 分支已删、ts 降为审计字段保留。holding_period 双口径过滤不回归。
3. **window_end 由公式推导，禁手填**：`window_end = T_last_closed + H 交易日`，末截面未来收益没回收时**自动回退到最后一个已闭合截面**（绝不取末截面）。这套推导逻辑做成可复算模块，数据工程回填（DS-DE-158）与本单引擎共用同一口径。
4. **防伪造断言在位**：`window_end ≤ ts`（信息闭合不可能早于统计量算出时刻）+ 批量同值异常检测。
5. **一个必须报告的取证**：加列后全库指纹比对，`stock_daily` 出现非目标表变化——经逐行取证，**仅最新两个交易日（11-20、11-23）各 1 行值被修订**，是**实时日线 ingest 在本单执行窗口内的并发写入**，与本单 ALTER（只碰 factor_validation_results）无因果。已取证留痕供 R11 独立复核。

---

## 一、任务逐项完成（R-1 ~ R-4）

| 段 | 要求 | 完成 | 证据 |
|---|---|---|---|
| **R-1** | schema 加列 window_end（六步+AR-063 新判据） | ✅ | `scripts/dsdev016/add_window_end_column.py` 六步；`data/dsdev016/` fp_before/after/diff 留痕 |
| **R-2** | 引擎过滤 `ts≤?` → `window_end≤?`，删旧分支，ts 降审计字段，holding_period 不回归 | ✅ | `weight_adaptive.py::load_icir_from_validation` L179-201 |
| **R-3** | 断言 `window_end ≤ ts` + 手填常量批量同值异常检测 | ✅ | `window_end_caliber.py::assert_window_end_le_ts` / `detect_constant_window_end` |
| **R-4** | 单测含截面清单推导可复算（覆盖末截面未闭合回退）+ 引擎过滤用例 | ✅ | `tests/test_window_end_caliber.py`（18 项）+ 改写 `test_factor_weight_adaptive.py::test_10`，**44 passed** |

---

## 二、核心口径实现（AR-065 §二.1 逐字落地）

### 2.1 推导模块 `src/selection/window_end_caliber.py`（DEV-016 与 DS-DE-158 共用）

| 函数 | 语义 |
|---|---|
| `holding_period_days(h)` | h5→5、h20→20；未知口径抛 ValueError（禁默认 H、禁造数）|
| `load_trading_calendar(db)` | 从 `trade_calendar`(is_open=1) 读交易日升序（只读）|
| `last_closed_cross_section(cs, H, cal)` | 返回最后一个「T→T+H 收益已完整回收」的截面日 T_last_closed；末截面未回收则**回退**；全未闭合→None |
| `derive_window_end(cs, H, cal)` | **`window_end = T_last_closed + H 交易日`**；无已闭合截面→None（宁缺不造 R1）|
| `assert_window_end_le_ts(we, ts)` | 断言 window_end ≤ ts（防伪造早闭合）；None 不参与 |
| `detect_constant_window_end(vals, k)` | 批量同值检测（防手填常量）|

**为何禁取截面末日**（AR-062 §二.2 驳回 PM 方案的依据）：`cross_section.py` L107/L115——截面 T 的 IC 用 `future = hfq[trade_date > reb]`、`fwd = future.iloc[HORIZON-1].close/base.close-1`，末截面 T_last 的 IC 用到 **T_last+H 交易日价格**。标截面末日＝新字段名重犯前视红线。本模块 `derive_window_end` 用「T_last_closed + H」公式，且**末截面未回收自动回退**，从机制上杜绝该违规。

### 2.2 可复算性（R-4 核心用例）

给定同一截面清单 + H + 日历 → window_end 确定唯一（乱序/重复不影响）。单测 `test_A7_deterministic_recomputable` 断言。

---

## 三、引擎取数改造（`weight_adaptive.py`）

**改前**（`ts ≤ as_of`，恒取 0 行）：
```sql
WHERE is_latest=1 AND icir IS NOT NULL AND ts <= ?
```
**改后**（`window_end ≤ as_of`，AR-065）：
```sql
WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL AND window_end <= ? [-- AND holding_period = ?]
ORDER BY factor, ts
```
- **旧 `ts ≤` 分支已删**（AR-062 §三.3：恒取 0 行、徒增歧义）；`ts` 降审计字段保留在 SELECT/ORDER BY（**不删列、一字不动**，AR-064）。
- **window_end IS NULL 行不取**（未定窗口/宁缺不造 R1），**有/无 as_of 两分支一致排除**。
- **holding_period 口径过滤不回归**（SL-AR-009 双口径禁混合加权，SL-DE-127 落地保留）。
- 只读 `mode=ro + query_only`，零写库。

**现状预期**：prod 存量 window_end 全 NULL（未回填）→ `window_end ≤ as_of` 过滤**恒空转**（AR-062 §三.3「空转＝已知可接受≠需求满足」）。回填后即按闭合窗口取数。

---

## 四、加列六步留痕（`data/dsdev016/`）

| 步 | 结果 |
|---|---|
| 1 备份 | `backup_dsdev016_20261124_175745.db`（4.04 GB，在线备份 API）|
| 2 fp_before | 48 表；factor_validation_results rows=1337 md5=`d98d7b49…` |
| 3 apply | `ALTER TABLE factor_validation_results ADD COLUMN window_end TEXT`；**存量 1337 行 window_end 全 NULL**（未回填，预期）；ts 列在位 |
| 4 fp_after | factor_validation_results rows=1337 md5=`069f2f86…`（列增致 md5 变）|
| 5 fp_diff | `target_changed=[factor_validation_results]`；`unexpected=[stock_daily]`（**外部并发写入，见 §五**）|
| 6 verify | 列数 28、window_end 在列=True、ts 在列=True、fv=1337 行、window_end 非空=0 |

---

## 五、stock_daily 非目标表变化取证（unexpected 定性，供 R11）

fp_diff 报 `unexpected=[stock_daily]`（md5 变）。本单 ALTER **只碰 factor_validation_results**，故做逐层取证定性：

| 取证 | 结果 |
|---|---|
| 行数 | BAK=14,254,012 / MAIN=14,254,012，**完全相同** |
| 日期集合 | 4100 日，BAK/MAIN **无独有日期** |
| 逐日聚合（行数/Σamount/Σclose） | **0 日差异** |
| 逐行值比对（open/high/low/close/volume/amount/adj_factor） | **仅 2 行值不同**：`2026-11-20` 1 行、`2026-11-23` 1 行，均**最新两个交易日 bar**，无增删、keys 相同、仅值变 |

**定性**：这 2 行是**实时日线 ingest 在本单执行窗口（4GB 库多轮扫描约 9 分钟/轮）内修订的最新 bar**（adj_factor/收盘等复盘值），属外部并发写入者的正常数据流。**与本单 ALTER 无因果**（ALTER 不触 stock_daily；且变化集中在"实时会被 revise 的最新 bar"，非随机分布）。fp_before（改前自取）与 fp_after（改后）之间本单仅写 factor_validation_results。

**留痕**：`data/dsdev016/stock_daily_content_verify.txt`（逐行顺序 md5）、`stock_daily_orderfree_verify.txt`（顺序无关校验和）、`stock_daily_rowdiff.txt`（精确锁定 2 行）。

**R11 建议**：以 fp_before 的 stock_daily md5 `407b46c7…` 为本单改前基线，独立复核 stock_daily 变化是否仅限最新 bar 修订（可用 `stock_daily_rowdiff.txt` 复跑逻辑），确认与本单 ALTER 无因果。

---

## 六、单测（44 passed）

| 文件 | 覆盖 |
|---|---|
| `tests/test_window_end_caliber.py`（18 项）| A 推导可复算：A1 常规 T_last+H、**A2 末截面未回收回退**（核心红线）、A2b h20、A3 全未闭合→None、A4 空清单、A5 未知 H→ValueError、A6 非交易日跳过、A7 可复算、A8 真实日历；B 断言：B1 通过/B2 违反抛错/B3 None 跳过/B4 常量检测；C 引擎：C1 window_end≤as_of 取数、**C2 旧 ts 过滤不再用**（NULL 不因 ts 新被取）、C3 holding_period 不回归、C4 无 as_of 排 NULL、C5 prod 空转 |
| `tests/test_factor_weight_adaptive.py::test_10`（改写）| as_of 过滤走 window_end（存量全 NULL→空转）、holding_period 接口可用 |
| `tests/test_factor_weight_engine.py` | 回归未破 |

**隔离**：单测用 slim 库临时副本（`tmp_path`）注入确定性 fixture，ALTER 只作用于副本，不污染共享 slim、不写生产库。跑法：`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`。

---

## 七、零越权与红线自证

| 红线 | 判定 | 证据 |
|---|---|---|
| 不回填 ts（AR-064）| ✅ | ts 列一字未动；加列脚本不写 ts；verify ts MIN=`2026-11-02T11:17:09` 未变 |
| 不造数（R1）| ✅ | window_end 由截面清单+H 公式推导，禁手填；本单**不回填任何存量 window_end**（归 DS-DE-158）；未知 H 抛错不默认 |
| 不改选股主流程 | ✅ | 只改 `load_icir_from_validation` 取数过滤 + 加列 + 断言；`engine.py` 选股主流程未动 |
| 不判 gate/admission/OOS | ✅ | 无 admitted/gate 判定；OOS 封存未触 |
| 配置维持 enabled=false | ✅ | `config/factor_weight.json` enabled=false、algorithm=equal 未改 |
| 写库合规（六步+AR-063）| ✅ | 加列走六步留痕；fp_diff target_changed 仅目标表；unexpected=stock_daily 已定性为外部并发（§五）|
| 单测隔离 slim | ✅ | 临时副本 fixture，不写生产库 |
| 不装包/不常驻/不起子代理 | ✅ | 无 |

---

## 八、三个必答声明

1. **数据口径**：window_end 由 `trade_calendar`(is_open=1) 交易日 + 截面清单 + H(h5=5/h20=20) 公式推导（`window_end_caliber.py`）；本单只加列不回填，存量 window_end 全 NULL；引擎前视过滤唯一化 `window_end ≤ as_of`。
2. **指标来源**：ICIR 仍取 `factor_validation_results.icir`(is_latest=1)；单源、非双源交叉验证（PM-088）；window_end 推导为确定性日历计算，非统计估计。
3. **未成交/未执行记录**：无信号、无回测、无交易执行；本单为字段实装 + 取数过滤改造。

---

## 九、边界与待办（如实登记）

| 项 | 状态 | 归属 |
|---|---|---|
| 存量行 window_end 回填 | 未做（本单不越界）| **DS-DE-158 数据工程**（按 §二.1 公式确定性重算，宁缺不造、无法定者 NULL）|
| 滚动重算管道（每调仓日截断重算闭合 ICIR）| 未做 | AR-065 §六.3 归开发/数据工程后续单 |
| B3 历史逐期 point-in-time 重算 | 未立项 | 用户拍板 → PM 排期（AR-065 §六.6）|
| stock_daily unexpected 变化 | 已定性为外部并发写入（§五）| R11 独立复核 |
| 引擎启用（enabled=true）| 维持 false | 待用户最终拍板（非本单范围）|

---

## 十、产物清单

| 文件 | 说明 |
|---|---|
| `src/selection/window_end_caliber.py` | **核心**：window_end 推导（可复算）+ 断言 + 常量检测 |
| `src/selection/weight_adaptive.py` | 引擎取数改造：`window_end ≤ as_of`、删旧 ts 分支、ts 降审计字段 |
| `scripts/dsdev016/add_window_end_column.py` | R-1 加列六步脚本 |
| `data/dsdev016/` | 六步留痕（backup/fp_before/after/diff/verify）+ stock_daily 取证（content/orderfree/rowdiff）|
| `tests/test_window_end_caliber.py` | R-4 单测（推导可复算 + 末截面回退 + 引擎过滤）|
| `tests/test_factor_weight_adaptive.py` | test_10 改写为 window_end 过滤 |
| `流转/交付-DS-DEV-016-…-开发.md` | 本交付件 |

**复跑**：
```bash
# 加列六步（幂等）
python scripts/dsdev016/add_window_end_column.py --verify
# 单测（slim 隔离）
FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q tests/test_window_end_caliber.py tests/test_factor_weight_adaptive.py
```

---

## 十一、交回

按 R11，**独立复核由真独立测试/质量会话执行**，本会话未代写复核报告、未起子代理。

**后续流程**：交付后 PM 粗评 → **必派 R11 独立复核**（重点：window_end 推导口径逐行重算、引擎 window_end≤as_of 前视防线、stock_daily unexpected 定性）→ 数据工程 DS-DE-158 回填 → 守门人会签 → （可选）滚动重算管道。

**待裁定/接续项**：① DS-DE-158 存量回填（本单加列后即可接续）；② stock_daily 变化 R11 复核；③ 滚动重算管道立项；④ 引擎启用拍板。

---

*开发 · 2026-11-24 · DS-DEV-016 window_end 字段实装 + 引擎取数改造 · 加列六步留痕 · 引擎 ts≤→window_end≤ · 推导可复算（末截面回退）· 断言+常量检测 · 44 单测全过 · 零写 ts/不造数/不改主流程/enabled=false · stock_daily unexpected 定性为外部并发 ingest · 待 PM 粗评 + R11*
