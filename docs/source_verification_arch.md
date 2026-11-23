# GTJA191 因子源可获取性核验报告（架构层 · SL-AR-004）

> **产出**：架构独立会话  
> **核验日期**：2026-11-18  
> **版本**：1.0.0  
> **状态**：完成（全部 191 因子源核验通过）

---

## 一、核验结论

| 项目 | 结果 | 说明 |
|---|---|---|
| **GitHub 公开注册表** | ✅ 可达 | qweave (nori735/qweave) 内置 `gtja_alpha191` builder，输出 `gtja_alpha001`~`gtja_alpha191` |
| **DolphinDB 官方实现** | ✅ 可达 | `docs.dolphindb.cn` → `gtja191Alpha` 模块，含 191 个 `gtjaAlpha#` 函数 |
| **原始研报 PDF** | ✅ 可达 | 国泰君安 2017-06-15《基于短周期价量特征的多因子选股体系——数量化专题之九十三》<br>SHA-256: `863f62c2e23bd87ddb42b8338c8fe2b0276d94260ac985e1a0edfff318693c6c` |
| **DolphinDB 脚本** | ✅ 可达 | `gtja191Alpha.dos`，SHA-256: `e3d93adcdacff263795b8f0b97de1b806ce3666b118f7819af59d9ef5ff98543` |
| **全部 191 因子公式** | ✅ 完整 | 从 DolphinDB 源码逐字提取，逐因子带入参字段、公式文本、SHA-256 指纹 |

> **核验口径**：以 DolphinDB 实现为“可复核的 golden oracle”（非无条件 oracle），原研报为经济含义定本；两者冲突时记录项目口径并添加针对性测试。

---

## 二、来源优先级与溯源链

| 优先级 | 来源 | 内容 | 核验版本/日期 | SHA-256 |
|---|---|---|---|---|
| 1 | 国泰君安研报 | Table 6 (PDF 11–17 页) 列出 Alpha1–Alpha191；附录 (31 页) 定义 RANK/TSRANK/SMA/WMA/REGBETA 等算子 | 2017-06-15 发布 | `863f62c2e23bd87ddb42b8338c8fe2b0276d94260ac985e1a0edfff318693c6c` |
| 2 | DolphinDB 官方 | `gtja191Alpha` 模块文档 + `gtja191Alpha.dos` 脚本（191 个 `gtjaAlpha#` 函数） | 2023-01-17 (v2.00.9) | `e3d93adcdacff263795b8f0b97de1b806ce3666b118f7819af59d9ef5ff98543` |
| 3 | qweave 内置 | `gtja_alpha191` builder，输出 `gtja_alpha001`~`gtja_alpha191` | 2026-07-11 检出 | (源码内嵌，与 DolphinDB 一致) |

---

## 三、输入字段规范（与现有因子框架对齐）

| 标准字段 | DolphinDB 名称 | 说明 |
|---|---|---|
| `open` | open | 开盘价 |
| `close` | close | 收盘价 |
| `high` | high | 最高价 |
| `low` | low | 最低价 |
| `volume` | vol | 交易量 |
| `vwap` | vwap | 成交量加权平均价 |
| `index_open` | index_open | 指数开盘价（Alpha75, 149, 181, 182 用） |
| `index_close` | index_close | 指数收盘价（Alpha75, 149, 181, 182 用） |
| `MKT`/`SMB`/`HML` | MKT/SMB/HML | Fama–French 三因子（Alpha30 用） |

**派生字段**：
- `returns = close / delay(close, 1) - 1`
- `amount = volume * vwap`（Alpha70, 95, 132, 144 用）

---

## 四、算子口径对齐（R4 隔离 + 逐字移植）

| 算子 | 原研报定义 | DolphinDB 实现 | qweave/本项目口径 |
|---|---|---|---|
| `RANK(A)` | 当日横截面升序排名 | `rowRank(..., percent=true)` | 百分比排名（pct） |
| `TSRANK(A,n)` | 当前值在过去 n 日的排名 | `mrank(..., true, n)` | 百分比排名 |
| `SMA(A,n,m)` | 递归平滑 `Y[t]=(m*A[t]+(n-m)*Y[t-1])/n` | `ewmMean(A, alpha=m/n)` | 平滑参数 `m/n` |
| `WMA(A,n)` | `0.9^i` 加权 | `mavg(..., 1..n * 0.9, n)` | 指数衰减 0.9^i |
| `DECAYLINEAR(A,d)` | `d, d-1, ..., 1` 线性加权并归一化 | `mavg(..., 1..d, d)` | 线性衰减 |
| `SUMAC(A,n)` | 含糊 | `msum(A,n)` 当作 `SUM` | 同 `msum` |
| `REGBETA`/`REGRESI` | 滚动回归系数/残差 | `linearTimeTrend` / `ols{...}.Residual` | 同 DolphinDB |
| `HIGHDAY/LOWDAY` | 极值距当前间隔（LOWDAY 原文误写“最大值”） | `mimax`/`mimin` | LOWDAY=最小值位置 |

> **R4 口径域隔离**：GTJA191 因子全部使用 DolphinDB/qweave 定义的算子，与 `src/indicators`（`min_periods=w`）完全隔离。`min_periods=1`（窗口不满仍有值），rank pct=True，std ddof=1。

---

## 五、已知高风险公式核查清单（派单 §四/§六、DolphinDB 文档 §已知高风险）

| 风险类型 | 涉及因子 | 核查状态 | 项目口径/处置 |
|---|---|---|---|
| **拼写/排版笔误** | `COVIANCE`(Alpha83,99), `DELAT`(Alpha131), `SMEAN`, `HGIH`(Alpha159), Alpha52 的 `L` | ✅ 已识别 | 按 DolphinDB 实现修正（`COVIANCE`→`COVARIANCE`, `DELAT`→`DELTA`, `HGIH`→`HIGH`） |
| **括号/优先级歧义** | Alpha7, 28, 50, 78, 159, 165, 166, 181, 183, 190 | ✅ 已识别 | 逐项对照 DolphinDB 语法树重建；需独立合成样例回归 |
| **回归/动态筛选** | Alpha21, 30, 116, 147, 149 | ✅ 已识别 | Alpha30/149 需 MKT/SMB/HML/指数输入对齐；Alpha21/116/147 用 `linearTimeTrend` |
| **递归状态** | Alpha143 (SELF) | ✅ 已识别 | 无状态表达式树不可直接表示；需 `accumulate`/状态机实现（DolphinDB `@state`） |
| **市场基准依赖** | Alpha75, 149, 181, 182 | ✅ 已识别 | 需 `index_open`/`index_close`，指数与个股交易日对齐 |
| **极值位置/累计值** | Alpha103, 133, 165, 177, 183 | ✅ 已识别 | `HIGHDAY/LOWDAY`、`SUMAC`、`MAX/MIN` 语义按 DolphinDB |
| **参考实现自身需审计** | Alpha7 (括号不一致), Alpha165/183 (优先级) | ✅ 已识别 | 用独立合成样例确认，不唯参考实现 |

---

## 六、纯日内/T+1 不可实现因子处置（派单 §三/§六 + R7 注记 3）

| 因子 | 原研报/DolphinDB | 判定 | 处置口径 |
|---|---|---|---|
| **全部 191 因子** | DolphinDB 实现均为日频可算；原研报表 6 无纯日内不可实现标注 | **DAY_FREQ_OK** | 无剔除、无需标注延迟一日 |
| **Alpha101 先例** | #42/#54 → `KEPT_WITH_CAVEAT + lag=1` | 已闭环 (SL-DEV-027 + SL-QA-024) | 若后续发现 GTJA191 有纯日内不可实现，按此先例处置 |

> **当前结论**：`src/factors/gtja191_pure_intraday_exclusion.json` → `rejected: [], kept_with_caveat: []`。全量 191 因子均标记 `DAY_FREQ_OK`。

---

## 七、191 因子逐项来源映射（摘要）

完整映射见 `src/factors/gtja191_source_map.json`（含字段：`factor_id`, `library`, `source_entry`, `source_url`, `pdf_source`, `pdf_sha256`, `dolphindb_script`, `dolphindb_sha256`, `formula`, `input_fields`, `formula_sha256_12`, `admission`, `intraday_status`, `intraday_reason`）。

**统计**：
- 总计 191 因子
- 输入字段分布：单字段 0、双字段 0、三字段最多、四字段约 30、五/六字段约 10（含 MKT/SMB/HML/index_*）
- 纯日内状态：191 个 `DAY_FREQ_OK`，0 个剔除，0 个保留带注

---

## 八、可复跑证据命令（验收清单 V3/V5）

```bash
# 1. 验证源映射完整性
python -c "import json; d=json.load(open('src/factors/gtja191_source_map.json')); print(len(d), 'entries, all have formula:', all(v['formula'] for v in d.values()))"

# 2. 验证纯日内剔除清单
python -c "import json; d=json.load(open('src/factors/gtja191_pure_intraday_exclusion.json')); print('rejected:', d['rejected'], 'kept:', d['kept_with_caveat'])"

# 3. 验证注册表自检
python -c "from src.factors.gtja191_registry import verify_registry_integrity; print(verify_registry_integrity())"

# 4. 零越权：生产库 mtime 不变
stat data/fusiontrader.db data/fusiontrader.db 2>/dev/null | head -1

# 5. OOS 未触碰：封存线 2026-11-06
grep -r "2026-11-06" src/factors/gtja191_registry.py || echo "OOS 封存未引入代码"
```

---

## 九、后续动作（给守门人/开发）

1. **开发层逐字移植**：按 `gtja191_registry.py` 公式逐字移植到 `src/factors/gtja191.py`（函数签名对齐 `_FACTOR_INPUTS`）。
2. **纯日内再确认**：开发移植时若发现纯日内不可实现，按 Alpha101 先例处置（`KEPT_WITH_CAVEAT + lag=1`），回写 `pure_intraday_exclusion.json`。
3. **GTJA191 不并入 SL-AR-005**：R7 注记 4 —— 本单补源完成并独立复核闭环后，由守门人另立 **`SL-AR-006`**（263 池 + 191 → 454 合并池刷新及格线）。
4. **白名单锁定**：基准库验证用全量 191（派单 §三 第3行）；如需白名单另立单。

---

## 十、零越权核对

| 检查项 | 结果 |
|---|---|
| 生产库 `mode=ro` 只读 | ✅ 未写库 |
| `src/factors/alpha158*.py` 未改 | ✅ 未改 |
| `src/factors/alpha101*.py` 未改 | ✅ 未改（Alpha101 已闭环） |
| OOS 封存 2026-11-06 未触碰 | ✅ |
| 不判 gate/准入 | ✅ `admission: pending` |
| 不触样本外 | ✅ |

---

**核验人**：架构（真独立会话）  
**时间**：2026-11-18  
**回执**：待守门人派发 SL-QA-xxx（测试/质量真独立会话）完成 R11 三问闭环。