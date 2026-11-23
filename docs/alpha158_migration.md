# Alpha158 公式移植说明（SL-DEV-009 Phase 1 · 修正重发）

> 结论：**只借公式，不借框架**。158 个价量因子已用纯 pandas 实现并登记进注册表，
> 运行期不依赖 pyqlib / qrun / MLflow；口径已与 qlib 0.9.7 官方实现逐值对拍。

---

## 1. 来源与许可

| 项 | 内容 |
|---|---|
| 公式来源 | `qlib.contrib.data.loader.Alpha158DL.get_feature_config()` |
| 版本 | pyqlib **0.9.7**（提取时所用版本，仅作公式来源，不进项目依赖） |
| 许可 | **MIT**（可商用、可修改、可再分发） |
| 原始导出 | `data/sl-dev009/alpha158_source.json`（158 条 `name` + `expression` 原文） |
| 生成器 | `scripts/gen_alpha158.py`（可重复执行，输出即源码） |

## 2. 158 条的构成

| 组别 | 数量 | 说明 |
|---|---|---|
| K 线形态（kbar） | 9 | KMID / KLEN / KMID2 / KUP / KUP2 / KLOW / KLOW2 / KSFT / KSFT2 |
| 价格位置（price） | 4 | OPEN0 / HIGH0 / LOW0 / VWAP0（各自除以 close） |
| 滚动统计（rolling） | 145 | 29 个指标 × 5 个窗口（5/10/20/30/60） |
| **合计** | **158** | 与官方 `Alpha158DL` 完全一致 |

滚动 29 个指标：ROC、MA、STD、BETA、RSQR、RESI、MAX、MIN、QTLU、QTLD、RANK、RSV、
IMAX、IMIN、IMXD、CORR、CORD、CNTP、CNTN、CNTD、SUMP、SUMN、SUMD、VMA、VSTD、
WVMA、VSUMP、VSUMN、VSUMD。

## 3. 算子口径（Qlib → 本地实现）

| Qlib 表达式算子 | 本地实现 | 关键细节 |
|---|---|---|
| `Ref($x, n)` | `x.shift(n)` | n>0 取过去、n<0 取未来（label 用 N=-1/-2） |
| `Mean($x, w)` | `x.rolling(w, min_periods=1).mean()` | **min_periods=1**，与 Qlib `Rolling` 一致 |
| `Sum($x, w)` | `x.rolling(w, min_periods=1).sum()` | 同上 |
| `Std($x, w)` | `x.rolling(w, min_periods=1).std()` | ddof=**1**（样本标准差） |
| `Max/Min($x, w)` | `rolling(...).max()/min()` | 同上 |
| `Quantile($x, w, q)` | `rolling(...).quantile(q)` | 线性插值 |
| `Rank($x, w)` | `rolling(...).rank(pct=True)` | 末值在窗口内的百分位，平均秩处理并列 |
| `IdxMax/IdxMin($x, w)` | `argmax()+1` / `argmin()+1` | **1-based** 位置 |
| `Slope($x, w)` | 窗口内 OLS 斜率（x=0..n-1） | 样本 <2 → NaN |
| `Rsquare($x, w)` | 窗口内 OLS 的 R² | `ss_tot=0` → NaN |
| `Resi($x, w)` | 窗口内 OLS 末点残差 | 样本 <2 → NaN |
| `Corr($a, $b, w)` | `a.rolling(w, min_periods=1).corr(b)` | — |
| `Greater(a,b)` / `Less(a,b)` | `np.maximum` / `np.minimum` | 与 `max/min` 语义一致 |
| `Abs` / `Log` | `x.abs()` / `np.log` | — |

> `min_periods=1` 是刻意对齐：Qlib 的 `Rolling._load_internal` 用
> `series.rolling(N, min_periods=1)`，因此窗口未满也有值。若改成 `min_periods=N`，
> 前 N-1 行会变 NaN，与官方结果不再一致。

### 3.1 与 `src/indicators` 的口径差异（**独立口径域，禁混用**）

`alpha158.py` **不 import `src/indicators`**，这是刻意的：两套口径不同，混用会得到两套答案。

| 项 | `src/indicators/technical.py` | `src/factors/alpha158.py` |
|---|---|---|
| 滚动窗口 | `rolling(w)`，即 `min_periods=w` | `rolling(w, min_periods=1)`（对齐 Qlib） |
| 窗口未满 | NaN | 部分窗口有值 |
| 同名因子含义 | `ma_5` = `close.rolling(5).mean()`（**价格**） | `alpha158_rolling_5_ma` = `Mean($close,5)/$close`（**≈1 的比值**） |

实测（同一只票同一段行情）：

| 行 | `close` | `ma_5` | `alpha158_rolling_5_ma` |
|---|---|---|---|
| 0 | 9.9350 | NaN | 1.000000 |
| 1 | 10.0857 | NaN | 0.992529 |
| 2 | 10.3262 | NaN | 0.979608 |
| 3 | 10.3189 | NaN | 0.985226 |
| 4 | 10.3927 | 10.21170 | 0.982584 |

**三条禁令**：

1. 不得把 `alpha158_rolling_5_ma` 当 `ma_5` 用（量纲不同，一个是比值一个是价格）；
2. 不得把两族的序列拼接成同一列（预热期口径不同，拼接点会突变）；
3. 不得跨族比较数值大小或排名（口径不同，排名不可比）。

若业务上确需互通，须先出「口径对照表 + 换算规则」并另立单，不在本模块内做隐式适配。


## 4. 字段对照

| Qlib | 本项目 df 列 | 必需性 |
|---|---|---|
| `$open` / `$high` / `$low` / `$close` | `open` / `high` / `low` / `close` | 必需（K 线与全部滚动） |
| `$volume` | `volume` | 必需（V*/CORR/CORD 等 11 个） |
| `$vwap` | `vwap` | 仅 `alpha158_price_0_vwap` 需要 |

缺列时抛 `KeyError`（不静默填 0，符合 R1）。

## 5. 命名规范

`alpha158_<组别>_<窗口>_<指标>`：

```
alpha158_kbar_0_kmid        # K 线形态无窗口，窗口位写 0
alpha158_price_0_vwap
alpha158_rolling_5_roc      # 滚动指标带真实窗口
alpha158_rolling_60_vsumd
```

唯一性、合规性由 `tests/test_alpha158.py::test_count_and_naming` 守卫。

## 6. 与 qlib 的数值对拍（核心证据）

| 项 | 值 |
|---|---|
| 对拍数据 | `tests/fixtures/alpha158_probe.csv`（3 只票 × 200 交易日，固定种子） |
| 金标准 | `tests/fixtures/alpha158_golden.json`（qlib 0.9.7 计算，94,800 个单元） |
| 生成脚本 | `data/sl-dev009/build_golden.py`（在隔离 venv 中运行） |
| 比对结果 | **0 个单元超差**（`rtol=1e-3, atol=1e-5`），最大绝对偏差 **2.2e-5** |
| NaN 结构 | 615 个 NaN 位置**完全一致**（窗口不足/未来值缺失） |

容差说明：对拍数据经 qlib bin 以 float32 落盘（相对误差 ≤6e-8），
分母含 `(high-low)` 的 `*2` 类因子在日内振幅小时会把存储误差放大约两个数量级，
故取 1e-3/1e-5；这是**数据存储精度**的误差，不是公式差异。

复现：

```bash
# 生成金标准（隔离环境，含 pyqlib）
data/spike_qlib_155/venv_qlib_spike/Scripts/python.exe data/sl-dev009/build_golden.py
# 对拍（项目解释器，无 pyqlib）
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe -m pytest tests/test_alpha158.py -q
```

## 7. label 口径对照（不改现有口径）

| 项 | Alpha158 label【照搬】 | 现有 5 日前瞻（`validation._forward_return`） |
|---|---|---|
| 表达式 | `Ref($close,-2)/Ref($close,-1)-1` | `close[t+5]/close[t]-1` |
| 起算 | T+1 收盘 | T 收盘 |
| 终点 | T+2 收盘 | T+5 收盘 |
| 跨度 | **1 个交易日** | **5 个交易日** |
| 用途 | Alpha158 训练标签（Qlib 基准） | 本项目 IC/ICIR 验证口径 |

实测对照（`data/sl-dev009/label_compare.py`，400 只票 × 2024-01-01~2025-12-31）：

| 指标 | fwd5 | alpha158 label |
|---|---|---|
| 均值 | 0.003669 | 0.000652 |
| 标准差 | 0.06531 | 0.02686（约 1/2.4，与跨度比一致） |
| 逐票时序相关（均值，n=400） | — | **0.466**（p10 0.412 / p90 0.525） |
| 逐日截面相关（均值，n=480） | — | **0.468**（p10 0.299 / p90 0.615） |

**结论**：两者相关但不相等，**不可互换**。Alpha158 label 仅作并行 baseline，
现有 5 日口径不变（派单硬约束）。

## 8. 明确不引入的组件

| 组件 | 状态 | 原因 |
|---|---|---|
| `pyqlib` 运行时 | **不引入** | 只借公式；引入即等于整体迁移（外部监督者轮次01 已否） |
| `qrun` / MLflow 实验管理 | **不引入** | 记账走本项目 `trials_ledger` + R6 口径 |
| Qlib 数据格式（bin） | **不引入** | 继续用现有 SQLite / pandas 通道 |
| Qlib 的 `DatasetH` / `segments` | **不引入** | 该切分不满足 R3 的 Purged K-Fold + Embargo |

## 9. 已知边界

1. **未做因子有效性评估**：本单只交付"公式正确、能算、已登记"，
   IC/ICIR/Bonferroni 属研究活动，须进 `trials_ledger` 记账（R6），不藏在单测里。
2. **未做去极值/中性化**：`alpha158.compute_all` 输出原始值，
   预处理由 `preprocess.StandardizePipeline` 单独负责（缺数据 fail-closed）。
3. **NaN 处理与 Qlib 一致但不额外补齐**：窗口不足即 NaN，不做前向填充（R1 不造数）。
4. **`vwap` 依赖导出字段**：本项目 `stock_daily` 无 vwap 列，实盘使用需先用
   `amount/volume` 构造或从行情源补；本次对拍用的是合成 vwap。
