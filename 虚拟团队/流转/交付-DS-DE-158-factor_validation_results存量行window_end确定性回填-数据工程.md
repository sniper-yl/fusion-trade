# 交付 · DS-DE-158 · factor_validation_results 存量行 window_end 确定性回填 · 数据工程

> **产出会话**：数据工程（真独立执行会话，非 PM/架构/测试/守门人自兼、非子代理）。**注**：本会话先承接 DS-DEV-016（开发段：加列+引擎改造），后经用户「继续执行」指令承接本单 DS-DE-158（数据工程段：存量回填）——两段为同一执行链路（加列→回填），**R11 仍归真独立测试/质量会话复核**。
> **派单**：`流转/派单-DS-DE-158-factor_validation_results存量行window_end确定性回填-数据工程.md`（PM 派发，2026-11-24 18:0x）
> **前置依赖**：DS-DEV-016 已完成 `window_end` 加列（`data/dsdev016/` 六步留痕）+ 引擎改造（`window_end≤as_of` 过滤）
> **口径唯一来源**：`流转/裁定-DS-AR-062-…-架构.md`（**AR-065** §二.1 `window_end = T_last_closed + H 交易日`）
> **执行**：2026-11-24 19:5x ~ 20:3x
> **状态**：**R-1/R-2/R-3 完成**。存量 1337 行中，3 行（有 holding_period）按公式确定性回填、1334 行（holding_period=NULL 无法定 H）按「宁缺不造」置 NULL。六步留痕 fp_diff **干净**（target_changed 仅目标表、**unexpected=[]**）。ts 一字未动。端到端验证引擎已能按 `window_end≤as_of` 取到「当日已闭合」ICIR。交付后 PM 粗评 + 必派 R11。

---

## ⚠️ 首屏 · 结论先行（人话版）

1. **只有 3 行能回填**：`gtja191_171`(h5→2026-10-14)、`alpha101_040`(h20→2026-11-04)、`gtja191_144`(h20→2026-11-04)。这三行有明确持有期（h5/h20）+ 截面清单，window_end 按公式算出。
2. **其余 1334 行置 NULL（宁缺不造）**：这些行 `holding_period=NULL`，**不知道该用 h5 还是 h20 的 H**（SL-AR-009 双口径硬约束禁止默认 H），所以按红线**不猜、不手填**，window_end 保持 NULL、引擎不取。
3. **回填后引擎首次取到「当日已闭合」的 ICIR**：旧 `ts≤as_of` 过滤会恒取 0 行（这些行 ts 都是 11-24，晚于任何决策日）；现在 `window_end≤as_of` 过滤，h5 因子在 10-14 之后、h20 因子在 11-04 之后就能取到，早于此不取（前视防线正确）。这是本链路（DEV-016+DE-158）的核心价值。
4. **ts 一字未动**（AR-064 合规，MIN(ts) 未变）。
5. **写库六步干净**：fp_diff `unexpected=[]`、仅目标表变化（本单只 UPDATE 三行 window_end，无外部漂移干扰）。

---

## 一、回填范围与证据链（R-1）

### 1.1 范围判定逻辑

| 行类别 | 数量 | 判定 | window_end |
|---|---|---|---|
| holding_period ∈ {h5, h20} | **3** | 可定 H → 按公式 `T_last_closed + H` 推导 | **回填**（见 §1.3）|
| holding_period IS NULL | **1334** | 无法定 H（禁默认，SL-AR-009 双口径）| **NULL**（宁缺不造 R1，引擎不取）|

### 1.2 证据链（每行回填可追溯）

| 证据 | 来源 | 值 |
|---|---|---|
| 截面清单 | `universe_snapshot` rule_version=`cs_mv_30e_200e_hs_v1` 调仓日 ≤ is_end | **201 期**，T_last 候选=**2026-09-30** |
| is_end（IS 窗口上界）| SL-DEV-034 gate1 `gate1_results_v3.json` / `validation_h20.json` | **2026-09-30** |
| H（持有期）| `factor_validation_results.holding_period`（SL-DE-127 补录）| h5=5 / h20=20 交易日 |
| 推导日历 | `trade_calendar`(is_open=1) ≤ ASOF_MAX=2026-11-06（OOS 封存线=行情可回收边界）| last=2026-11-06 |
| 推导函数 | `src/selection/window_end_caliber.derive_window_end`（DEV-016 口径，末截面未回收自动回退）| 复用，禁重造 |

### 1.3 三行回填值（公式确定性推导）

| id | factor | holding_period | T_last_closed | window_end | ts | window_end≤ts |
|---|---|---|---|---|---|---|
| 1335 | gtja191_171 | h5 | 2026-09-30 | **2026-10-14**（+5 交易日）| 2026-11-24T11:21:38 | ✅ |
| 1336 | alpha101_040 | h20 | 2026-09-30 | **2026-11-04**（+20 交易日）| 2026-11-24T11:49:28 | ✅ |
| 1337 | gtja191_144 | h20 | 2026-09-30 | **2026-11-04**（+20 交易日）| 2026-11-24T11:49:28 | ✅ |

**验证**：末截面 T_last=2026-09-30 在日历（≤11-06）中后移 5/20 交易日分别落 10-14/11-04，均未越界、未取未回收末截面。三行 window_end≤ts（信息闭合不早于统计量算出时刻，AR-062 §四.3 断言）。

### 1.4 1334 行置 NULL（宁缺不造，R-1 验收 2）

1334 行 `holding_period=NULL`：无法定 H（SL-AR-009 双口径硬约束禁止默认 H），无法按 §一公式推导 → window_end 保持 NULL、引擎不取。**不估算、不手填常量**。清单见 `data/dsde158/null_rows.json`（含 null_cause=`holding_period_null_cannot_determine_H`）。

> **存量行 window_end 全晚于历史 as_of 属预期**（AR-062 §四.2）：这三行 window_end（10-14/11-04）虽早于 ts（11-24），但相对 as_of=2026-10-30 的历史决策日，h5 行 10-14≤10-30 已闭合可取、h20 行 11-04>10-30 未闭合不取——符合 point-in-time 纪律，不构成异常。

---

## 二、引擎取数端到端验证（回填核心价值）

回填后 `load_icir_from_validation`（DEV-016 改造的 `window_end≤as_of` 过滤）实测：

| as_of | h5 取数 | h20 取数 |
|---|---|---|
| 2026-10-01 | {} （171 window_end 10-14 未到）| {} |
| **2026-10-14** | **{gtja191_171: 0.646}** ← 首次闭合 | {} |
| 2026-10-31 | {gtja191_171} | {} （h20 11-04 未到）|
| **2026-11-04** | {gtja191_171} | **{alpha101_040: 0.528, gtja191_144: 0.528}** ← h20 首次闭合 |

- **旧 ts 过滤会恒取 0 行**（这些行 ts=11-24 晚于所有决策日）；**window_end 过滤首次让引擎按「当日已闭合窗口」取到 ICIR**——前视防线正确（早于 window_end 不取）。
- **holding_period 双口径不回归**：h5/h20 分离取数（禁混合加权，SL-AR-009）。

---

## 三、写库六步留痕（R-3，`data/dsde158/`）

| 步 | 结果 |
|---|---|
| 1 备份 | `backup_dsde158_20261124_202636.db`（4.04 GB，在线备份 API）|
| 2 fp_before | 48 表；factor_validation_results rows=1337 md5=`069f2f86…` |
| 3 apply | **UPDATE 3 行 window_end**（171@h5=10-14、040/144@h20=11-04）；置 NULL 1334 行；ts 一字不动 |
| 4 fp_after | factor_validation_results rows=1337 md5=`cd61cf78…` |
| 5 fp_diff | `target_changed=[factor_validation_results]`、**`unexpected=[]`** ✅ |
| 6 verify | fv=1337 行、window_end 非空=3、三行均 window_end≤ts、MIN(ts)=`2026-11-02T11:17:09` 未变 |

**AR-063 新判据**：fp_diff **unexpected=[]**（本单仅 UPDATE factor_validation_results.window_end，无 stock_daily 等外部漂移干扰——与 DEV-016 加列时的 unexpected=[stock_daily] 不同，本单 diff 干净）。

---

## 四、R-2 新增行写入规范（对齐 DEV-016 断言）

后续新增验证行的 window_end 写入规范：
- **由验证流程落库时按截面清单+H 自动推导写入**（复用 `window_end_caliber.derive_window_end`），**禁止留空手补**；
- 落库时强制断言 `window_end ≤ ts`（`assert_window_end_le_ts`）+ 手填常量批量同值检测（`detect_constant_window_end`），与 DEV-016 R-3 对齐。

---

## 五、零越权与红线自证

| 红线 | 判定 | 证据 |
|---|---|---|
| 不回填 ts（AR-064）| ✅ | 仅 UPDATE window_end 列；MIN(ts) 未变 |
| 不造数（R1）| ✅ | window_end 由截面清单+H 公式推导（复用 DEV-016 口径）；1334 行无法定 H → NULL 不猜 |
| 不改引擎/业务代码 | ✅ | 引擎过滤改造归 DEV-016；本单只 UPDATE 数据，不改任何 .py 业务代码 |
| 不越界加列 | ✅ | 加列归 DEV-016（已完成）；本单只回填数据 |
| 不判 gate/admission/OOS | ✅ | 无 gate 判定；推导日历 ≤ OOS 封存线 11-06 |
| 写库合规（六步+AR-063）| ✅ | fp_diff unexpected=[]、target 仅目标表 |
| 不装包/不常驻/不起子代理 | ✅ | 无 |

---

## 六、三个必答声明

1. **数据口径**：window_end = T_last_closed + H 交易日（AR-065 §二.1）；截面清单=universe_snapshot(`cs_mv_30e_200e_hs_v1`) 调仓日 ≤ is_end 2026-09-30；H 来自 holding_period（h5=5/h20=20）；推导日历 ≤ ASOF_MAX 2026-11-06；复用 DEV-016 `derive_window_end`（末截面未回收自动回退）。
2. **指标来源**：仅确定性日历计算（非统计估计）；ICIR 未改（仍是落库历史值）；单源，非双源交叉验证（PM-088）。
3. **未成交/未执行记录**：无信号、无回测、无交易执行；本单为数据回填。

---

## 七、产物清单（`data/dsde158/` + `scripts/dsde158/`）

| 文件 | 说明 |
|---|---|
| `scripts/dsde158/backfill_window_end.py` | 回填脚本（--plan 演练/--apply/--verify，六步）|
| `data/dsde158/six_steps.log` | 六步完整日志 |
| `data/dsde158/backfill_plan.json` | 回填计划（3 行 + 截面清单/T_last/日历证据）|
| `data/dsde158/null_rows.json` | 1334 行置 NULL 清单 + null_cause（宁缺不造）|
| `data/dsde158/fp_before.json` / `fp_after.json` / `fp_diff.json` | 指纹与 diff（unexpected=[]）|
| `data/dsde158/backup_dsde158_20261124_202636.db` | 改前备份 |
| `流转/交付-DS-DE-158-…-数据工程.md` | 本交付件 |

**复跑**：
```bash
python scripts/dsde158/backfill_window_end.py --verify   # 自证（只读）
python scripts/dsde158/backfill_window_end.py --plan     # 演练回填计划（只读）
```

---

## 八、交回

按 R11，**独立复核由真独立测试/质量会话执行**，本会话未代写复核报告、未起子代理。

**后续流程**：交付后 PM 粗评 → **必派 R11 独立复核**（重点：window_end 逐行重算口径、置 NULL 行宁缺不造核验、ts 未动、fp_diff unexpected=[]）→ 守门人会签 →（可选）滚动重算管道（AR-065 §六.3）。

**待办/接续**：① 1334 行 holding_period=NULL 的存量行——待其补录 holding_period 后方可回填 window_end（归后续数据工程单，本单不越界补 H）；② 滚动重算管道立项；③ 引擎启用（enabled=false 待用户拍板）。

---

*数据工程 · 2026-11-24 · DS-DE-158 存量行 window_end 确定性回填 · 回填 3 行（171@h5=10-14、040/144@h20=11-04）· 1334 行宁缺不造置 NULL · fp_diff unexpected=[] · ts 未动 · 引擎端到端取到闭合 ICIR · 待 PM 粗评 + R11*
