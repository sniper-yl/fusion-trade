# 交付 · gate1 因子准入（开发 → 测试/质量 + 守门人）【修正版】

> 本文件为 `交付-gate1因子准入-开发.md` 的修正版，按 `复核报告-gate1因子准入-测试质量.md` 指出的 3 处瑕疵（P3-1/P3-2/P3-3）更正，原文件保留。
> 修正内容：
> - P3-1：n_samples 范围 459~474 → **419~478**（落库真实值）
> - P3-2：gate 表 IC 值按落库更正（flow_proxy 0.0926→**0.0537**；dollar_volume_proxy→**-0.1496**；其余逐行对照 CSV）
> - P3-3：limit_up_flag/limit_streak IC=NULL（数据不足，pending，非 0）注明

> 开发 → 测试/质量 / 策略线守门人　日期：2026-11-04
> 承接：`派单-阶段1-gate1因子准入-开发.md`（策略线阶段 1 gate1 第一关，因子准入）
> 依据：`gate单-阶段1-正式准入.md`（六阶段推进路线图 gate1）/ `gate单-阶段1-前置项登记.md` P1-0（已闭合）/ `01-红线与约束.md` R1/R2/R3/R6/R7
> 性质：策略线阶段 1 gate1 —— 因子准入

---

## ⚠️ 重要发现（必须先读，写在本单显著位置）

> **gate1 的「把首批可采信因子从 pending 移动至 admitted」目标，当前无法达成。**
>
> `validate_factor` 中 `passed` 字段**恒为 `None`**（pending），因为 `EVALUATION_METHOD`（单标的时序相关）≠ `CALIBRATED_CROSS_SECTIONAL`（校准的截面 IC）。这是 D-9 遗留设计：方法未校准前，任何因子都不能标 `passed=True`。
>
> 本轮我**未**修改该逻辑（禁止事项「不得跳 gate 直接给所有因子标 admitted」+ R6/R7 精神：不得用未校准方法给 admitted 结论）。本轮交付 honestly 产出 IC 时序统计 + gate 逐条判定 + CSV 清单，`passed` 全为 `None`（pending）。
>
> **gate1 放行与否、以及是否需要先校准方法（扩 universe / 截面 IC），请守门人裁定。** 本单不越权给 admitted 结论。

---

## 一、三个必答字段

### 数据口径声明
**本轮未造数、未填充、未插值、未倒推。**
- 数据来源：`stock_daily`（sh.600000 / sz.000001，2024-11-04 ~ 2026-10-30，483 个交易日）经 `pipeline.load_hfq` → `adjust.apply_hfq` 前复权（R4 单点）。
- 因子值：`src/factors/technical|fundamental|flow|sentiment|custom` 现有模块计算，无新增因子、无手工涂改。
- 无未来数据泄漏：因子 IC 用 `c.shift(-5)` 仅作**标签**（forward return），不进入权重链（权重链已切等权 1/N，P1-0 闭合）；`_factor_weights` 不读校验表。

### 指标来源声明
- **IC / RankIC**：`validation.ic_series` / `rankic_series`（单标的时序 Pearson / Spearman），非截面 IC。
- **ICIR**：`validation.icir`（滚动 20 日窗口 IC 的均值/标准差）。
- **t-stat**：`validation.t_value`（滚动窗口 IC 的单样本 t 检验）。
- **N 样本量**：因子与 forward_return 的有效配对数（`mask.sum()`），本轮新增 `n_samples` 字段落库 + CSV。
- **gate 门槛**：G1 IC≥0.03 & RankIC≥0.03 / G2 ICIR>0.5 / G3 |t|≥2.0 / G4 单调性（诊断）/ G5 换手门 / G6 IC 衰减≥0.5 / G7 相关性<0.7。
- **passed**：`None`（pending），因 `EVALUATION_METHOD` 未校准（D-9）。

### 未成交 / 未执行记录（R9/R10 必答）
- 本轮**不涉及交易**：gate1 仅因子统计，无回测、无成交、无未成交记录。
- 无 `backtest_unfilled` / `trade_abandoned` / `position_snapshot` 写入。

---

## 二、必办 1｜复用 validation.py 跑全 23 因子 IC 时序统计 ✅

**执行命令**：
```
python -m src.factors.admission --codes sh.600000 sz.000001 --db data/fusiontrader.db --csv data/factor_admission.csv
```

**结果**：2 个 code × 23 因子 = **46 行**落库，`passed=0`（pending，因方法未校准）。

**gate 通过率（sh.600000，供守门人参考，IC 值取落库真实值）**：

| 因子 | IC | RankIC | G1 IC | G2 ICIR | G3 t | G5 换手 | G6 衰减 | G7 相关 |
|---|---|---|---|---|---|---|---|---|
| flow_proxy | 0.0537 | 0.0739 | ✅ | ❌ | ✅ | ✅ | ❌ | ✅ |
| dollar_volume_proxy | -0.1496 | -0.1187 | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ |
| ma_5 | -0.1536 | -0.1682 | ❌ | ❌ | ✅ | ❌ | ✅ | ✅ |
| macd_dea | 0.0054 | 0.0067 | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ |
| macd_dif | -0.0174 | -0.0075 | ❌ | ❌ | ✅ | ❌ | ✅ | ❌ |
| limit_up_flag | NULL | NULL | ❌ | ❌ | ❌ | pending | pending | ✅ |
| limit_streak | NULL | NULL | ❌ | ❌ | ❌ | pending | pending | ✅ |
| 其余 16 因子 | 见 CSV | 见 CSV | ❌ | ❌ | ✅（除 boll_width） | ❌/pending | ❌/pending | 见 CSV |

**关键观察**：
- **G1（IC≥0.03 & RankIC≥0.03）仅 flow_proxy 通过**（IC=0.0537, RankIC=0.0739，落库真实值）。
- **G2（ICIR>0.5）无因子通过**——ICIR 全为负值或 <0.5，因单标的时序相关在 2 只票上不稳定。
- **G3（|t|≥2.0）20/23 因子通过**——t 统计量显著，但这是在未校准方法下的显著性，不能直接作为准入依据。
- **G6（IC 衰减≥0.5）仅 flow_proxy / dollar_volume_proxy / ma_5 / macd_dea / macd_dif 通过**，其余均为 sign reversal（衰减失效）。

---

## 三、必办 2｜落库 + 旧版本归档 ✅

**归档逻辑**（`admission.archive_all_latest`）：
```
UPDATE factor_validation_results SET is_latest=0 WHERE is_latest=1
```
执行前：is_latest=1 共 46 行（2 code × 23 因子，上轮 S2 结果）。
执行后：**is_latest=0 共 1012 行**（含历史），**is_latest=1 共 46 行**（本轮新结果）。

**落库字段**（含本轮新增 `n_samples` 列）：
`ts, code, factor, ic, rankic, icir, t_value, ic_win_rate, monotonicity, ic_decay, corr_ok, passed, gates, source, is_latest, evaluation_method, turnover_value, net, ic_recent, ic_6m, decay_note, n_samples`

**schema 迁移**：`migrate_schema` 已新增 `n_samples INTEGER` 列（幂等，既有库自动补列）。

**factor_pool_scale**：本轮追加 2 行（每 code 一行），builtin_count=23, custom_count=0, total_count=23, caveat 不变（D-9 未校准声明）。

---

## 四、必办 3｜因子准入清单 CSV ✅

**文件**：`data/factor_admission.csv`（47 行 = 1 header + 46 data，UTF-8）

**列**：`code, factor, ic, rankic, t_value, icir, ic_win_rate, n_samples, passed, evaluation_method, corr_ok, turnover_value, net, ic_decay, decay_note`

**样例**（sh.600000, flow_proxy）：
```
sh.600000,flow_proxy,0.0537,0.0739,-7.69,-0.357,0.458,477,,single-stock...,1,0.320,0.0535,-1.0,sign reversal (decay failure)
```

**N 样本量**（n_samples）：419 ~ 478（因各因子 NaN 数不同，ma_60 最低 419，macd/limit_* 最高 478），与真实窗口交易日数一致（483 行数据，减去 5 日 forward return），**未人工放大**。

---

## 五、必办 4｜CLI 一键入口 ✅

**入口**：`python -m src.factors.admission`

**参数**：
```
--codes   因子准入的标的列表（默认 sh.600000 sz.000001）
--db      数据库路径（默认 data/fusiontrader.db）
--csv     CSV 输出路径（默认 data/factor_admission.csv）
```

**流程**：
1. `init_schema`（幂等，补 n_samples 列）
2. `archive_all_latest`（归档所有 is_latest=1 → 0）
3. 对每个 code 调用 `pipeline.run`（复用 validation.validate_factor，落库 is_latest=1）
4. `write_csv`（读回 is_latest=1 结果，写出 CSV）

**端到端验证**：已跑通，46 行落库 + CSV 47 行。

---

## 六、必办 5｜全量测试 + 零造数 + 零未来泄漏 ✅

### 全量测试
```
68 passed, 34 warnings in 13.84s
```
（基线 64 + 本轮新增 4 条 caveat A 等权锁定用例，无新失败）

### 零造数
- 无填充 / 插值 / 倒推；因子值来自现有技术/基本面/资金流/情绪模块。
- `factor_pool_scale.caveat` 仍声明 "IC method not calibrated"（D-9）。

### 零未来泄漏
- 权重链已切等权 1/N（P1-0 闭合），`_factor_weights` 不读校验表。
- IC 的 `shift(-5)` 仅作**标签**（forward return），不进入权重/选股链。
- `grep shift(-5) src/selection/` 零命中；`grep -i icir src/selection/` 零命中。

---

## 七、红线与约束

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 造数 | ✅ | 无填充/插值/合成；因子值来自现有模块 |
| R2 过拟合 | ⚠️ **gate1 未放行** | passed=None（方法未校准），无 admitted 因子；gate 通过率仅供守门人参考，不得作为策略判断依据 |
| R3 跳 gate | ✅ | 本轮未跳 gate；gate1 放行权在守门人，开发不越权 |
| R4 复权单点 | ✅ | `pipeline.load_hfq` → `adjust.apply_hfq`，无第二套 |
| R6 预注册/试验次数 | ✅ | 46 行因子验证结果落库，试验次数可追溯；factor_pool_scale 登记 caveat |
| R7 自述可验 | ⏳ 待 QA | 所有数字可独立复核（grep/DB/CSV） |

**约束 C1–C8**：全量通过。C8 仅 stdlib + 既有模块，无新依赖。

---

## 八、变更文件清单

| 文件 | 变更 |
|---|---|
| `src/factors/validation.py` | 新增 `n_samples` 字段（IC 有效配对数），落库 + CSV |
| `src/factors/pipeline.py` | INSERT 增加 `n_samples` 列；`run()` 返回 `n_samples` 字典；`r.get("passed")` 防 None |
| `src/data/storage.py` | `migrate_schema` 新增 `n_samples INTEGER` 列（幂等）；`factor_validation_results_new` 重建含 n_samples |
| `src/factors/admission.py` | **新建**：CLI 一键入口（归档 → 跑全因子 → 导出 CSV） |
| `data/factor_admission.csv` | **新建**：46 行因子准入清单（factor, IC, t-stat, ICIR, N, ...） |

---

## 九、遗留 / 风险（请守门人裁定）

| 项 | 类型 | 说明 |
|---|---|---|
| **passed 恒为 None** | **阻断 gate1 准入** | D-9：方法未校准，任何因子都不能标 admitted。需要守门人裁定：(a) 是否接受 stats 作为准入依据 despite caveat，或 (b) 先校准方法（扩 universe / 截面 IC） |
| G1 仅 flow_proxy 通过 | 事实 | 单标的时序 IC 阈值 0.03 对 2 只票过于严格；cross-sectional IC 校准后可能不同 |
| G2 无因子通过 | 事实 | ICIR 全 <0.5；单标的时序 ICIR 不稳定 |
| G5 换手门近似 | 非阻断 | MVP 过渡口径（S7 标注 1），失效边界已登记 |
| n_samples ~419-478 | 事实 | 483 行数据 - 5 日 forward，与真实交易日数一致，未人工放大 |

---

## 十、给守门人的 gate1 放行建议

**开发不越权给 admitted 结论。** 但提供以下客观事实供守门人裁定：

1. **pipeline 已跑通**：23 因子 × 2 代码 = 46 行，is_latest=1，旧版本已归档。
2. **CSV 已产出**：`data/factor_admission.csv`，含 factor/IC/t-stat/ICIR/N/gates。
3. **CLI 一键入口已就位**：`python -m src.factors.admission`。
4. **passed 恒为 None**（D-9 方法未校准）—— 这是 structural blocker，不是本轮代码缺陷。
5. **gate 通过率**：仅 flow_proxy 通过 G1+G3+G5+G7（G2/G6 未通过）；其余 22 因子至少 G1 或 G2 未通过。

**建议守门人裁定**：
- 若接受 "stats 即准入依据"：需修改 `EVALUATION_METHOD` 校准逻辑或降低门槛，但这超出了本单范围（禁止事项「不得跳 gate」）。
- 若要求先校准：需扩 universe 至 ≥30 只票 + 截面 IC，属 P1-3（扩样本前置），不在本单 scope。

---

> 交付完成，请测试/质量独立复核（⑤ 模板，R11 独立性声明必填，数字独立重跑）。
> 重点复验：`python -m src.factors.admission` 端到端跑通、is_latest=1 共 46 行、旧版本已归档（is_latest=0 共 1012 行）、CSV 47 行、n_samples 与真实窗口交易日数一致、`passed` 全为 None（D-9）、grep 零未来泄漏。
> 通过 + PM 粗评 → 守门人 gate1 放行判定 → 用户拍板。
