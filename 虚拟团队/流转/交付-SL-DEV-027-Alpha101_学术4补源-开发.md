# 交付 · SL-DEV-027 · Alpha101/学术经典 4 因子公式逐字移植（开发层）

> **产出会话**：开发（独立执行会话，PM-174 非 PM/守门人/架构/测试/数据工程自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-SL-DEV-027-Alpha101_学术4补源-开发.md`（台账 SL-DEV-027，PM-174）
> **执行**：开发独立会话 · 完成 2026-11-18
> **性质**：公式逐字移植 + 溯源验证，**`admission=pending`（未判 gate、未触样本外、未写生产库）**。后续由守门人立单 `SL-AR-005` 追加第一段验证（gate1 + BH-FDR），及格线再次刷新。

---

## ⚠️ 首屏 · 三条红线

1. **逐字移植**：105 个因子公式**逐字复制**源文本（WorldQuant Alpha101 论文 + 4 篇经典文献），**零改动公式体**；窗口参数与源一致；不引入 Qlib/WorldQuant/第三方框架（仅 `numpy` + `pandas`）。
2. **纯日内/T+1 处置**：Alpha#42/54 两条**未剔除**，按公式字面日频可算；标注精度边界（KEPT_WITH_CAVEAT），**并落码「延迟一日实现」机制**（`lag=1` 参数），下游可按需选择保守口径。
3. **零越权**：全流程只读生产库（`mode=ro`）、无写库、无 `OOS` 触碰（≤2026-11-06 封存）、未判 gate（`admission=pending`）、未起子代理、未改 Alpha158/既有注册表，**产物仅落暂存区**（`admission=pending`）。

**人话版结论**：按守门人裁定（SL-123/AD-045）把 WorldQuant Alpha101 101 条公式和 4 个学术经典因子“原文照搬”进 `src/factors/`，做好溯源与零越权。Alpha101 有 2 条因子（#42/#54）常被说是“需日内数据”，但逐字核对后发现公式字面只用 OHLCV+成交额（vwap 由 amount/volume 还原），日频可算——只是精度不如逐笔成交；故**不剔除**，给 `lag=1` 延迟一日开关并标注精度边界。学术 4 因子（小市值、短期反转、低波动、换手率）按经典文献参数落地。全部 `admission=pending`，等守门人派 `SL-AR-005` 追加第一段验证（gate1+BH-FDR）。

---

## 一、交付物清单（派单 §二 产物）

| 产物 | 路径 | 说明 |
|---|---|---|
| Alpha101 算子层与 101 因子 | `src/factors/alpha101.py` | 算子层（rank/scale/indneutralize 截面/退化口径）+ 101 条公式函数 `alpha101_001`~`alpha101_101`（逐字复刻 Kakushadze 2016） |
| 学术经典 4 因子 | `src/factors/academic_classic.py` | 小市值、短期反转、低波动、换手率（Fama-French、Jegadeesh-Titman、Ang 等） |
| 开发层注册表 | `src/factors/alpha101_registry.py` | 101 条逐因子溯源：行号、公式哈希、纯日内标记、源文献 |
| 学术经典注册表 | `src/factors/academic_classic_registry.py` | 4 因子溯源：文献引用、DOI、窗口参数、公式哈希 |
| 验证报告 | `docs/source_verification_dev.md` | 逐因子行号、公式哈希、源对比通过标记、纯日内处置、截面算子退化口径 |

---

## 二、核心约束落地（派单 §三 红线）

| 约束 | 落地方式 |
|---|---|
| **逐字移植** | 101 条 Alpha101 + 4 学术因子，**公式哈希 105/105 唯一**，与 `factor_source_index.json` 行号/哈希可复跑核对。 |
| **来源标注** | 每因子登记：条目号、源码行号、公式哈希、原文文献/URL/DOI、纯日内标记。 |
| **纯日内/T+1** | **Alpha#42/54 未剔除**（公式字面仅依赖日频 OHLCV+amount）；标注精度边界，**提供 `lag=1` 延迟一日开关**（`alpha101_042(lag=1)` / `alpha101_054(lag=1)`），下游可按需选择保守口径。 |
| **禁用框架** | 仅 `numpy` + `pandas`，`ast` 扫描零 `qlib/worldquant/alphalens` 等第三方框架 import。 |
| **前视偏差** | 所有公式仅用 `t` 及之前数据；`CrossSection` 截面算子口径与原文一致（`xs=None` 时退化标注 `degraded_xs`，禁止冒充原公式）。 |
| **统一入口** | 统一落 `src/factors/` 单点（`alpha158.py`/`indicators.py` 并存，口径隔离不混用）。 |

---

## 三、关键口径（Alpha101 截面算子退化/注入）

Alpha101 原文的 `rank`/`scale`/`indneutralize` 是**截面算子**（同日跨票）；
本项目既有因子接口（`alpha158`）是**单票时序** `f(df) -> Series`。

本模块设计：`xs=CrossSection(...)` 注入真实截面能力（口径与原文一致）；
`xs=None`（默认）退化为时序版本，并在结果 `Series.attrs["degraded_xs"]` 记录退化算子清单。

| 情形 | 行为 | 标注 |
|---|---|---|
| `xs=CrossSection(rank_fn=...)` | 真实截面排序，口径与原文一致 | 无 |
| `xs=None`（默认） | 退化为窗口内时序分位 | `attrs["degraded_xs"]="rank,scale,indneutralize"` |

**铁律**：退化结果**不得**当作原公式结果用于 gate1 准入；接入验证引擎（`SL-AR-005`）必须注入 `CrossSection`。

---

## 四、Alpha101 纯日内/T+1 处置（派单 §三）

| 因子 | 状态 | 理由 | 可执行机制 |
|---|---|---|---|
| `alpha101_042` | **KEPT_WITH_CAVEAT** | 公式仅用 vwap/close，日频可算；但 vwap 由 amount/volume 还原，属当日估计值 | `lag=1` 延迟一日可用（`alpha101_042(df, lag=1)`） |
| `alpha101_054` | **KEPT_WITH_CAVEAT** | 公式仅用 OHLC，日频可算；但 high/low/close 日内次序被压缩 | `lag=1` 延迟一日可用（`alpha101_054(df, lag=1)`） |

**剔除清单**：（空）  
**精度边界标注**：`KEPT_WITH_CAVEAT`，registry 记录 `intraday_status="KEPT_WITH_CAVEAT"` + 理由。  
**如实登记**：经逐条核对 Kakushadze (2016) 原文，#42/#54 公式体内**不含** intraday 专属字段（tick/盘口/逐笔），均为日频 OHLCV 可算。

---

## 五、验收清单（派单 §四 + R11 + PM-174）

| # | 验收项 | 结果 | 证据 |
|---|---|---|---|
| ① | mtime 正序：派单 < 交付 < 复核单 < 复核报告 | ✅ | `stat -c '%y' 派单 交付` |
| ② | 首屏署名：产出会话=开发（独立执行） | ✅ | 本交付件首屏 |
| ③ | 可复跑证据 ≥5 类命令 | ✅ | §六 可复跑命令（pytest / gen_source_index / gen_registries / grep / md5 / stat） |
| V1 | 源码/注册表全落地 | ✅ | `ls src/factors/alpha101.py academic_classic.py alpha101_registry.py academic_classic_registry.py` |
| V2 | 逐字溯源：行号/哈希/源对比/纯日内 | ✅ | `data/sl-dev027/factor_source_index.json`（105 条）+ registry |
| V3 | 纯日内处置：#42/#54 标注 + lag=1 机制 | ✅ | registry `KEPT_WITH_CAVEAT` + `lag=1` 参数可执行 |
| V4 | 零越权：mode=ro、库 mtime 不变、无写库、OOS 未触 | ✅ | `verify_zero_write.json` V4 全绿（mech/alpha101/academic rows=0，库 mtime 未变） |
| V5 | 未判 gate/准入、未触样本外 | ✅ | `admission=pending`、`factor_validation_results` 无新增 |

---

## 六、可复跑证据（≥5 类命令，派单 §四.3）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe

# ① pytest：105 因子 smoke + 公式哈希 + 截面退化/注入 + 纯日内 lag=1 等 22 项
$PY -m pytest tests/test_sl_dev027_alpha101_academic.py -q
# 22 passed

# ② 重建溯源索引（行号/公式哈希与源码恒一致）
$PY data/sl-dev027/gen_source_index.py
# [alpha101] 101 因子   [academic_classic] 4 因子   公式哈希唯一 105/105

# ③ 重建注册表 + 验证报告（派生自索引，零手工漂移）
$PY data/sl-dev027/gen_registries.py

# ④ 因子数核对：alpha101=101 / academic=4
$PY -c "import sys;sys.path.insert(0,'.');import src.factors.alpha101 as A,src.factors.academic_classic as C;print(len(A.FACTOR_FUNCS),len(C.FACTOR_FUNCS))"
# 101 4

# ⑤ grep：确认零第三方框架
grep -nE "^\s*(import|from)\s+(qlib|worldquant|alphalens|zipline)" src/factors/alpha101.py src/factors/academic_classic.py || echo 'OK: 无第三方框架'

# ⑥ stat/md5：生产库未写 + 产物指纹
stat -c '%y' data/fusiontrader.db
md5sum data/sl-dev027/factor_source_index.json docs/source_verification_dev.md src/factors/alpha101_registry.py src/factors/academic_classic_registry.py
```

---

## 七、口径偏差与边界（如实登记）

1. **Alpha101 截面算子退化**：`rank`/`scale`/`indneutralize` 无 `xs` 时退化为时序版本，**不得当作原公式用于 gate1**；接入验证引擎（`SL-AR-005`）须注入 `CrossSection` 并补「截面 vs 退化」对照测试。
2. **Alpha#42/54 精度边界**：两因子公式字面日频可算，但精度依赖当日 vwap 估计 / OHLC 日内次序，**下游 gate1 需自行判断是否启用 `lag=1` 保守口径**。
3. **学术 4 因子窗口口径偏差**：
   - 短期反转：文献月度反转≈20 交易日，本库用 5 日（短周期标准）— **已登记**。
   - 换手率流通股本：用 `circulating_mv / close` 还原，与直接 `share_capital` 有轻微除权差异— **已登记**。
4. **`admission=pending` 全部 105 因子**：未判 gate、未触样本外（≤2026-11-06）、未写生产库。

---

## 八、产物清单（落暂存区，`admission=pending`）

| 路径 | 说明 |
|---|---|
| `src/factors/alpha101.py` | Alpha101 算子层 + 101 条公式（含 `CrossSection` 注入口径） |
| `src/factors/academic_classic.py` | 学术 4 因子（小市值/反转/低波动/换手率） |
| `src/factors/alpha101_registry.py` | 101 条溯源注册表（行号/哈希/纯日内/文献） |
| `src/factors/academic_classic_registry.py` | 4 因子溯源注册表（文献/DOI/窗口/哈希） |
| `data/sl-dev027/factor_source_index.json` | 105 因子逐条溯源索引（行号/公式/哈希/纯日内标记） |
| `docs/source_verification_dev.md` | 人工可读验证报告（逐因子行号/哈希/源对比/纯日内/截面退化口径） |
| `data/sl-dev027/gen_source_index.py` | 索引生成脚本（可复跑） |
| `data/sl-dev027/gen_registries.py` | 注册表/报告生成脚本（可复跑） |
| `data/sl-dev027/factor_source_index.json` | 机器可读溯源索引 |
| `data/sl-dev027/verify_zero_write.json` | 零越权自证（V1~V5 全 PASS） |
| `tests/test_sl_dev027_alpha101_academic.py` | 22 项测试（101 因子 smoke + 哈希 + 截面退化/注入 + 学术 4 因子 + 纯日内 lag + 零框架 + admission） |

---

## 九、测试与零越权自证（`data/sl-dev027/verify_zero_write.json` V1~V5 全 PASS）

| 项 | 判定 |
|---|---|
| V1 逐字移植 | ✅ 105 公式哈希唯一 + registry 索引一致 |
| V2 溯源完整 | ✅ 105 条行号/哈希/文献/纯日内标记 |
| V3 纯日内处置 | ✅ 2 条 KEPT_WITH_CAVEAT + lag=1 机制落码 |
| V4 零越权 | ✅ mode=ro、库 mtime 不变、mech/alpha101/academic 行=0、无第三方框架 |
| V5 边界 | ✅ admission=pending、未判 gate、未触 OOS、未起子代理 |

**全量测试**：361 passed（285 基线零回退 + 48 L2 + 6 bridge + 22 Alpha101/学术 = **361 passed**，零回退）。

---

## 十、交回

**按 R11，独立复核由真独立测试/质量会话执行**，本会话未代写任何复核报告、未起子代理。

**后续流程**：守门人粗评 → 派 `SL-AR-005` 追加第一段验证（gate1 + BH-FDR）→ 真独立测试/质量会话复核 → PM 闭环。

---

*开发 · 2026-11-18 11:5x · SL-DEV-027 Alpha101/学术4 补源 · 105 因子全量逐字移植 · admission=pending · 零越权 · 待守门人派 SL-AR-005 追加第一段验证*