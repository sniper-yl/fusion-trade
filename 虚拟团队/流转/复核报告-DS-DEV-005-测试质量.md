# 复核报告 · `DS-DEV-005` 附随独立复核（测试/质量，2026-11-10）

> **性质**：附随已编号 `DS-DEV-005` 的独立复核 → **不占 `DS-QA-###` 号**（系统线任务派单编号规则 §五第 4 条 + §四判别表）。
> **复核对象**：`流转/交付-DS-DEV-005-indicators单点模块建立-开发.md`（mtime **15:19**）。
> **派单 mtime**：11-09 09:42 → 交付 11-10 15:19，晚于派单，**R11 时序成立**。
> **纪律**：只报不改；独立复跑**不采信自述**；生产库只读（`mode=ro` + `PRAGMA query_only=1`）；不写库、不改码、不改交付、不代签、不判放行；不占 `DS-QA-###` 号。

---

## 一、A 组 · 交付物与落盘（A1~A5）

| # | 项 | 独立核验 | 判定 |
|---|---|---|---|
| A1 | 交付 mtime 晚于派单 | 交付 15:19 > 派单 11-09 09:42 | ✅ |
| A2 | 台账回合落盘 | `PM-065`（`DS-DEV-005 交付审核`）存在于 `05-台账.md`，编号未撞号 | ✅ |
| A3 | 新建 7 文件在位 | `src/indicators/{__init__,technical,flow,fundamental,sentiment,custom_eval,contract}.py` 7 文件均存在（mtime 15:07） | ✅ |
| A4 | 5 文件薄委托 | `src/factors/{technical,flow,fundamental,sentiment,custom}.py` 函数体均为单行 `return _ind.xxx(df)`（`technical.py` 已逐函数确认） | ✅ |
| A5 | 禁改文件未动 | `src/data/universe_etl.py` 末次修改 **11-09 15:54**，**早于** 本单执行窗（11-10 15:07~15:13），属既往任务，非本单所改；其余禁改清单（`src/data/adjust.py`、`selection/*`、`signals/*`、`web/*`、`pipeline.py`、`factors/__init__.py`）mtime 均早于派单 | ✅ |

---

## 二、B 组 · 数值零变化独立复跑（B1~B6，核心）

| # | 项 | 期望 | 独立实测 | 判定 |
|---|---|---|---|---|
| B1 | 基线完整 | 5 票全历史 + 财务列 | `indicators_baseline_before.json`：5 票行数 4042/4019/4086/4086/1638，含 `fundamental_cols_present`（pe/pb/roe/revenue_growth/gross_margin） | ✅ |
| B2 | **逐值相等（零容差）** | exact_equal=True，5/5 票 | **我方独立重跑**：以迁移后代码重新 `compute_factors` 5 票，与基线逐键（23 键）逐元素比对——5/5 票 `only_before=[]`/`only_after=[]`/`mismatch=[]`/`n` 一致。**exact_equal=True** | ✅ |
| B3 | ⚠️ cast-float 是否掩盖真差异 | 不掩盖 | **我方未用开发 cast 逻辑**，对 int 系列 `limit_up_flag`/`limit_streak` 直接按原始整数逐元素比对：**零不一致**。基线 JSON 以 float 存、迁移后代码以 int 返，二者 `int(round(float))==int` 全过 → 开发的 cast 未抹平任何真实数值差 | ✅ |
| B4 | 样本覆盖 | ≥3 票含正常/断档/财务缺失 | 样本 = 4 正常全历史 + `sh.600145` 真实断档（1638 行、`filled_segments=0`，无编造停牌填充段，符合 R1） | ✅ |
| B5 | 全量测试仍绿 | **89 passed** | **我方亲自跑 `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`** → **89 passed, 117 warnings, 0 failed/error**（37.03s），与自述实数一致 | ✅ |
| B6 | 统一入口建对 | UNIFIED_ENTRY_OK=True | 我方独立比对 `indicators.compute_all`(4 族) vs 逐族聚合：`sh.600000` 上 23 键**完全一致**（无多/缺/异），`UNIFIED_ENTRY_OK=True` | ✅ |

> **关于「本轮未切换」**：方案①下 `pipeline.compute_factors` 仍调薄委托，统一入口本期不切换。B2 证明「搬家没改数」，B6 证明「新入口本身也建对」——两者独立，均已验证。

---

## 三、C 组 · 单点约束与口径零改动（C1~C5）

| # | 项 | 独立实测 | 判定 |
|---|---|---|---|
| C1 | 单点约束 grep 重跑 | 自有模式 grep `rolling(/ewm(/`.mean(`/def ma_/macd/rsi/boll/atr` → 命中 `src/indicators/**`（新唯一实现）+ 豁免 `src/backtest/engine.py` + `src/selection/engine.py`、`src/factors/validation.py` 的 `.mean()`（前者为 z-score 归一、后者为校验指标，均**非**重实现 `ma_system/macd/rsi/bollinger`，grep `ma_system\|macd\|rsi\|bollinger\|limit_up_flag` 在其内无命中） | ✅ |
| C2 | 薄委托真单行 | `factors/technical.py` 每函数体 = 单行 `return _ind.xxx(df)`，`_s` 占位保留 | ✅ |
| C3 | 参数/口径零改 | `windows=(5,10,20,60)`、`macd fast=12/slow=26/signal=9`、`rsi period=14`、`bollinger period=20,k=2` 在 `indicators/technical.py` 与 `factors/technical.py` **逐项一致**；无 `min_periods`/`ewm(adjust=)` 改动 | ✅ |
| C4 | custom_eval 未越界 | `custom.py` register/unregister/list_custom/compute_all 原样保留；`evaluate→indicators.custom_eval.evaluate_expr`；`custom_eval.py` 沿用 **`eval(expr, {"__builtins__": {}}, ns)`** 沙箱（与原实现等价，未放宽白名单） | ✅ |
| C5 | assert_input 不参与计算 | `assert_input(df, strict=False)` 默认不拦截；grep 确认 `src/indicators/{technical,flow,fundamental,sentiment}.py` 及 `factors/pipeline.py` **无任何调用** | ✅ |

---

## 四、D 组 · 零写库与越界（D1~D5，红线相关）

| # | 项 | 独立实测 | 判定 |
|---|---|---|---|
| D1 | 两次指纹 DIFF=0 | 读 `data/mvp_evidence/sl_dev005_fp_before.json` / `_after.json` 逐表 diff：**24 表行数+md5 全同**，`stock_st_period` 两快照均 1,319（即写前状态） | ✅ |
| D2 | 指纹时间窗证明边界 | fp_before mtime **15:06:10**、fp_after mtime **15:13:17**；生产库末次修改 **15:32:56**（= DE-022 写库）。**两次快照均早于库下一次写**，故 diff=0 证明「本单执行窗（15:07~15:13）内未写任何表」；库下次写（15:32:56）归因 DE-022，非本单。证明边界清晰，无误判 | ✅ |
| D3 | src 改动范围 | 本单执行窗内改动的 `.py` 仅 `src/indicators/**`（15:07）+ `src/factors/{custom,flow,fundamental,sentiment,technical}.py`（15:08），恰为白名单；`universe_etl.py` 改动在 11-09，早于本单 | ✅ |
| D4 | 未写验证层 | 无 `level_tag=validation`；指标未进入 `factor`/`st_at` 计算路径（零写库已证） | ✅ |
| D5 | 未实现 S9/未碰策略线 | `src/indicators` 仅计算实现，无 `realtime`/`gate1`/α 相关代码；`config/research_status.json` 未被改 | ✅ |

---

## 五、必答五问（结论唯一）

1. **① 交付物与落盘是否成立**：成立（A1~A5 全过）。
2. **② 「零变化」是否真成立**：是。**B2 exact_equal=True（5/5 票）**；**B3 独立整数比对零不一致（cast 未掩差异）**；**B5 我方亲数 89 passed**；B6 统一入口等价。
3. **③ 单点约束/口径是否没动**：是。**C1 仅 `src/indicators/**` 有实现**（selection/validation 的 `.mean()` 为通用统计非重实现）；C3 参数逐项一致。
4. **④ 零写库与越界是否成立**：是。**D1 24 表零 diff**；**D2 证明边界清晰**（两快照早于库下次写 15:32:56，diff=0 证本单未写）。
5. **⑤ 总判定**：**可采信**（红线 0、偏差均非阻断）。

---

## 六、缺陷登记

- **红线触碰**：**无**（R1 禁造数 / R3 / R4 单点 / R5 口径 / R7 越权 / R11 时序 / L23 前视 均未触）。
- **偏差（非阻断，已合理归因）**：
  - **D-1（取数路径偏离，已接受）**：A1 由契约原拟 `pipeline.load_hfq` 改为生产库原始 OHLCV 直喂，诱因是执行当日 13:11 DE-008 重写 `stock_daily` 致 `adj_factor` 重置 NULL（86.5%）。指标计算与复权无关，改用原始价使「零变化」证明更干净。我方 B2 用同一原始价路径独立重算，确认零变化成立——**偏离未使证明失效**，亦未证复权路径可用（边界已厘清）。属 DE-008 职责，非本单违规。
  - **D-2（universe_etl.py 改动时点）**：末次修改 11-09 15:54，早于本单执行窗，属既往任务，本单未触碰，仅作透明记录。

---

## 七、边界（明确不做）

- 只报不改；未写库/改码/改交付/改台账（仅按「不占 QA 号」口径追加本回执至 `PM-065`）。
- 不判 DEV-018 关闭（归 PM 在放行后登记）；不修 `adj_factor`（DE-008 职责）；不裁契约 §2.2 custom 族张力（架构/PM 裁定）；不恢复策略线、不判 gate。

**依据链**：复核单-DS-DEV-005、交付-DS-DEV-005、`05-台账.md` PM-065、`裁定-生产环境代理策略与指标接口契约-架构.md` §2.1~§2.6、`01-红线与约束.md` R1/R3/R4/R5/R7/R11、AD-026、SL-005、`data/indicators_baseline_before.json`、`data/indicators_parity_report.json`、`data/mvp_evidence/sl_dev005_fp_{before,after}.json`、`scripts/indicators_parity.py`、`scripts/run_tests.sh`、`scripts/db_fingerprint.py`、独立重跑（recompute + 整数比对 + 89 passed + 统一入口等价）。
