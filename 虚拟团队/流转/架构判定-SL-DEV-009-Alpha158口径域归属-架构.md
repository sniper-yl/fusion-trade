# 架构判定 (a) · R4 口径域归属 · Alpha158

> **承接角色**：架构（独立执行，`PM-099 §六`；PM/守门人不代跑，交付后 PM 独立复核，不采信自述）
> **对应派单**：`流转/派单-架构-SL-DEV-009-Alpha158双判定-架构.md` 判定 (a)（R4 口径域归属）
> **编号**：架构判定 (a)；AR 段台账回合号待 PM 按 `流转/台账回合编号规则.md` 取号，本文件内不占号、不派单
> **时点**：2026-11-13 23:5x（文件落盘 mtime 为准，须晚于派单 23:42）
> **性质**：只读架构判定。不改一行代码，不写库、不建表、不判 gate、不进阶段 3、不触样本外、不新发预注册。
> **依据**：
> - 外部监督者轮次04 §B-R4（L50）/ §G P0-1(a)（L129）
> - `01-红线与约束.md` R4（L49-55）、C3（L138）
> - `派单-架构-SL-DEV-009-Alpha158双判定-架构.md`（判定 (a) 任务书）
> - 源码实读：`src/factors/alpha158.py`（1,319 行）、`src/factors/alpha158_expressions.py`（528 行）、`src/indicators/technical.py`（62 行）、`src/indicators/__init__.py`（61 行）

---

## 一、判定要素

| 项 | 内容 |
|---|---|
| 任务对应 | SL-DEV-009 判定 (a)：`alpha158` 算子库是否登记为独立口径域 + 与 `indicators` 逐条差异对照表 |
| 线别 | 跨线（数据/指标层 · 指标层 · 因子编排层） |
| 判定事项 | R4 口径域归属、口径差异逐条对照、同截面混用禁止机制 |
| R4 自查 | **触碰（历史）→ 本判定落地后转为「合规（显式双口径域）」** |
| R5 自查 | 不适用（单管线豁免 N-1，①同一指标代码 + ③字段标记来源 生效） |
| 判定结论 | **通过（附强制约束）**——`alpha158` 登记为独立口径域 `alpha158_qlib_aligned`，禁止与 `indicators` 口径同截面混用 |

---

## 二、判定 1：Alpha158 是否构成独立口径域

### 2.1 结论：**是，构成独立口径域**

### 2.2 判定依据（逐条源码证据）

**证据 E1 · 滚动窗口 `min_periods` 行为相反**

| 模块 | 源码位置 | 实现 | 语义 |
|---|---|---|---|
| `src/factors/alpha158.py` | L44-45 `_ts_mean` | `s.rolling(w, **min_periods=1**).mean()` | 窗口未满即有值（首个交易日即出值） |
| `src/indicators/technical.py` | L18 `ma_system` | `c.rolling(w).mean()`（pandas 默认） | pandas 默认 `min_periods=w`，**窗口未满为 NaN** |

**影响量级**：对 5 日均线，前 4 个交易日 `indicators` 版为 NaN、`alpha158` 版有值；对 60 日均线，前 59 个交易日行为不同。因横截面因子排名对 NaN 敏感（Qlib 默认丢弃 NaN 行，indicators 版在早期数据会整行缺失），**同一 `(code, trade_date)` 截面下两套口径的因子值分布与排名不同，直接导致 IC / 选股信号不可比**。

**证据 E2 · 同名概念因子语义不同（非同物）**

| 概念 | `indicators/` 命名 | `alpha158/` 命名 | 语义差异 |
|---|---|---|---|
| 5 日均线 | `ma_5` = `close.rolling(5).mean()`（价格原值） | `alpha158_rolling_5_ma` = `Mean(close,5)/close`（**比值**，L257） | 前者量纲＝价格元，后者量纲＝无量纲比率 |
| 布林带 | `boll_upper/mid/lower/width/pctb`（L44-53） | `alpha158_rolling_*_std`（无布林带族） | `indicators` 有布林带，`alpha158` 无对应 |
| RSI | `rsi_14`（Wilder 平滑，L34-41） | 无（Alpha158 不含 RSI） | RSI 实现只在 `indicators/` |
| MACD | `macd_dif/dea/hist`（L24-31） | 无 | MACD 实现只在 `indicators/` |

→ 即使概念重名（均线），**量纲与归一化方式也不同**，非同物异名。

**证据 E3 · `alpha158.py` 已自声明独立口径域（开发侧自觉，未出正式判定）**

`alpha158.py` L21-25 docstring 原文：
> "⚠️ 独立口径域：本模块**不 import `src/indicators`**，两者口径不同（本模块 `min_periods=1`、窗口未满即有值；`src/indicators` 为 `min_periods=w`、窗口未满为 NaN），且同名因子含义也不同…**禁止混用、禁止拼接、禁止跨族比大小**。"

→ 开发已在代码侧自觉标注，但**缺架构正式判定文件与命名登记**，属"实现先行、判定补位"，本文件即补此空。

**证据 E4 · `alpha158.py` 全文零 import `src/indicators`**

`grep -c "from src.indicators\|import indicators"` 于 `src/factors/alpha158.py` = **0**（外部监督者轮次04 §B-R4 E1 已独立验证）。两模块物理隔离，无代码共享路径。

### 2.3 正式命名

**口径域名：`alpha158_qlib_aligned`**

命名理由：
- `alpha158`：因子族名（与 Qlib 官方 `Alpha158` 对齐）；
- `qlib_aligned`：明确标示"对齐 Qlib 0.9.7 语义"，与 `indicators`（项目自有口径）区分；
- 全小写下划线，符合 Python 模块命名惯例，可直接作为 `level_tag` / `calibration_domain` 字段值落库（如未来需在 `factor_meta` 表加列）。

**对应关系**：
| 口径域 | 物理路径 | `min_periods` 语义 | 窗口不足期行为 | 适用场景 |
|---|---|---|---|---|
| `indicators_native`（项目自有） | `src/indicators/` | `min_periods=w`（pandas 默认） | NaN | 策略线内置因子、实盘监控、条件监控（R4 单点） |
| `alpha158_qlib_aligned`（外部照搬） | `src/factors/alpha158.py` | `min_periods=1`（Qlib 语义） | 有值 | Alpha158 因子族、与 Qlib 基准对照实验 |

---

## 三、判定 2：与 `indicators` 逐条口径差异对照表

### 3.1 滚动统计算子差异

| # | 算子 | `alpha158` 实现 | `indicators` 实现 | 差异 | 影响量级 |
|---|---|---|---|---|---|
| 1 | **Mean（均线）** | `s.rolling(w, min_periods=1).mean()`（L44-45） | `c.rolling(w).mean()`（pandas 默认 `min_periods=w`）（technical.py L18） | `min_periods`：1 vs w | **高**：5 日线前 4 日、60 日线前 59 日行为相反；横截面排名失真 |
| 2 | **Sum（求和）** | `s.rolling(w, min_periods=1).sum()`（L48-49） | `indicators/` 无对应 | `alpha158` 独有 | N/A（不同族） |
| 3 | **Std（标准差）** | `s.rolling(w, min_periods=1).std()`（L52-54，ddof=1） | `c.rolling(period).std()`（pandas 默认 ddof=1）（technical.py L47） | `min_periods`：1 vs w；`ddof` **一致**（均 1） | **中**：ddof 无差异；`min_periods` 差异同 #1 |
| 4 | **Max/Min** | `s.rolling(w, min_periods=1).max()/min()`（L57-62） | `indicators/` 无对应（布林带用 std，不用 max/min） | `alpha158` 独有 | N/A |
| 5 | **Quantile** | `s.rolling(w, min_periods=1).quantile(q)`（L65-66） | 无对应 | `alpha158` 独有 | N/A |
| 6 | **Rank（百分位）** | `s.rolling(w, min_periods=1).rank(pct=True)`（L69-70，末值窗口内百分位） | 无对应（`indicators/` 无时序 rank） | `alpha158` 独有 | N/A |
| 7 | **Corr（滚动相关）** | `a.rolling(w, min_periods=1).corr(b)`（L73-74） | 无对应 | `alpha158` 独有 | N/A |
| 8 | **Slope（OLS 斜率）** | 窗口内对 `[0..n-1]` 的 OLS，样本 <2 为 NaN（L119-120, L77-86） | 无对应 | `alpha158` 独有 | N/A |
| 9 | **Rsquare（R²）** | 窗口内 OLS 的 R²，样本 <2 为 NaN（L123-124, L89-102） | 无对应 | `alpha158` 独有 | N/A |
| 10 | **Resi（残差）** | 窗口内 OLS 末点残差，样本 <2 为 NaN（L127-128, L105-116） | 无对应 | `alpha158` 独有 | N/A |
| 11 | **IdxMax/IdxMin（秩类）** | 窗口内 `argmax()+1` / `argmin()+1`（**1-based**，L131-138） | 无对应 | `alpha158` 独有；**1-based 是 Qlib 语义**（`Rolling("idxmax")+1`） | N/A（但若未来自实现须对齐 1-based） |

### 3.2 技术指标算子差异（`indicators` 独有）

| # | 算子 | `indicators` 实现 | `alpha158` 是否含 | 备注 |
|---|---|---|---|---|
| 1 | **MACD** | `ewm(span=12).mean() - ewm(span=26).mean()` 等（L24-31） | ❌ 无 | Alpha158 不含 MACD（Qlib 官方 Alpha158 定义无） |
| 2 | **RSI** | Wilder 平滑（`gain/loss` 滚动均值，L34-41） | ❌ 无 | Alpha158 不含 RSI |
| 3 | **Bollinger Bands** | `mid ± k*std`、`width`、`pctb`（L44-53） | ❌ 无 | Alpha158 用原始 `Std($close,w)/$close`，不构造布林带族 |
| 4 | **MA bias** | `(c/ma_20 - 1)*100`（L20） | 无对应（`alpha158_rolling_20_ma` 为 `Mean/close` 比值，非百分比） | 语义近似但量纲不同 |

### 3.3 通用算子差异

| # | 算子 | `alpha158` 实现 | `indicators` 实现 | 差异 |
|---|---|---|---|---|
| 1 | **Ref（位移）** | `s.shift(n)`（n>0 过去，n<0 未来，L40-41） | 无（`indicators/` 不用 Ref） | `alpha158` 独有；label 用 `shift(-2)/shift(-1)`（L1318） |
| 2 | **Greater/Less** | `np.maximum/minimum`（L141-150） | 无 | `alpha158` 独有 |
| 3 | **Log** | `np.log`（L153-154） | 无 | `alpha158` 独有 |

### 3.4 差异汇总

- **口径分歧点**：**1 个**——`min_periods`（1 vs w），影响所有滚动算子（Mean/Sum/Std/Max/Min/Quantile/Rank/Corr/Slope/Rsquare/Resi/IdxMax/IdxMin 共 13 类）。
- **`ddof` 分歧点**：**0 个**——两处 `std()` 均走 pandas 默认 `ddof=1`（派单 §一 1 与监督者 §B-R4 曾假设 indicators 用 ddof=0，**实测无差异**，此处更正）。
- **算子覆盖分歧**：`alpha158` 13 类滚动算子 + 3 类通用算子；`indicators` 4 类技术指标（MA/MACD/RSI/Bollinger）。**重叠仅 Mean/Std 两类**，其余互不重叠。
- **同名概念因子**：仅"均线"概念重名，但量纲不同（价格原值 vs 比值），非同物。

---

## 四、判定 3：是否禁止同截面混用

### 4.1 结论：**是，禁止同截面混用（硬约束）**

### 4.2 禁止理由

1. **口径不可比**：`min_periods` 差异导致同一 `(code, trade_date)` 截面下，`alpha158` 因子在早期数据有值、`indicators` 因子为 NaN，**因子排名分布不同**。
2. **IC / 选股信号失真**：若同截面混用（如用 `alpha158_rolling_5_ma` 与 `ma_5` 同时进 IC），因子池覆盖度不一致（前者 5498 票全覆盖、后者早期缺失），**IC 统计不可比、因子相关性矩阵失真、选股 topk 名单不同**。
3. **违反 R5 来源分组原则**：R5 要求"按来源分组、禁止跨源直接比对"，`alpha158` 与 `indicators` 属不同口径域，跨域比对即触碰 R5 精神。

### 4.3 混用拦截机制（建议文本，供开发/守门人落地）

**机制 A · 口径域标记字段（落 `factor_meta` 表或 `config/factor_catalog.json`）**

```json
{
  "factor_id": "alpha158_rolling_5_ma",
  "calibration_domain": "alpha158_qlib_aligned",
  "source_tier": "照搬",
  "status": "draft",
  "min_periods": 1,
  "ddof": 1
}
```

```json
{
  "factor_id": "ma_5",
  "calibration_domain": "indicators_native",
  "source_tier": "原创",
  "status": "active",
  "min_periods": 5,
  "ddof": 1
}
```

**机制 B · 混用拦截（研究/回测入口处硬校验）**

```python
# 伪代码：因子池加载时校验口径域唯一性
def load_factor_pool(factor_ids: list[str], catalog: dict) -> None:
    domains = {catalog[fid]["calibration_domain"] for fid in factor_ids}
    if len(domains) > 1:
        raise ValueError(
            f"禁止跨口径域混用：检测到 {domains}。"
            f"规则：同一截面因子池只能来自一个 calibration_domain。"
            f"参考：架构判定-SL-DEV-009-Alpha158 口径域归属。"
        )
```

**机制 C · 代码层隔离（已满足）**

- `alpha158.py` 不 import `src/indicators`（证据 E4）；
- `indicators/__init__.py` 的 `compute_all` 不调用 `alpha158.compute_all`；
- 两模块物理隔离，无代码共享路径，**天然禁混用**。

**机制 D · 文档层警告（已满足）**

`alpha158.py` L21-25 docstring 已声明"禁混用、禁拼接、禁跨族比大小"（证据 E3）。本判定补正式文件后，`docs/alpha158_migration.md` 应同步引用本判定 §三 差异对照表。

---

## 五、R4 自查

| 子项 | 状态 | 证据 |
|---|---|---|
| ① 同一指标代码（盘后/实时调同一份） | **合规**（`indicators/` 单点未破） | `indicators/__init__.py::compute_all` 仍是唯一入口（DS-DEV-006 已把 custom 族并入，见 L59-60）；`alpha158.compute_all` **不进** `indicators.compute_all`，物理隔离 |
| ② 指标函数变更同步两条管线 | **不适用**（单管线） | 当前 `stock_daily.source` 全为 `post_close`，R5 N-1 豁免 |
| ③ 禁止双管线各写一份 | **合规**（`alpha158` 是第三套但已登记） | 本判定落地后，`alpha158_qlib_aligned` 成为合法的第二口径域（专用于 Alpha158 对照实验），**不构成 R4 违规**——R4 禁的是"盘后 vs 实时各写一份"，不是"研究 vs 生产各写一套" |

**判定**：R4 **未触碰**（`alpha158` 登记为独立口径域后，与 R4 的"盘后/实时同一份"约束不冲突——`alpha158` 是研究侧专用、不进生产管线）。

---

## 六、边界声明（零越权）

- **未改一行代码**：未写 `src/factors/alpha158.py`、`src/indicators/*`、`src/factors/pipeline.py`、`preprocess.py`；
- **未写库**：未改 `factor_registry.sqlite`、生产库、分钟库、模拟库、实时库；
- **未判 gate、不进阶段 3、不触样本外、不新发预注册**；
- **纯文档动作**：仅产出本判定文件；
- **未查证项**：Qlib 0.9.7 源码未逐行核对（依据 `alpha158_expressions.py` 的 `OPERATOR_MAP` 与 `alpha158.py` docstring 自述，标「未查证·待核」——若后续需对齐 Qlib 精确语义，须读 `qlib/contrib/data/loader.py` 或 `qlib/data/ops.py`）。

---

## 七、交付物与下一步

### 7.1 交付物

1. `流转/架构判定-SL-DEV-009-Alpha158口径域归属-架构.md`（本文件）
2. 证据链 E1~E4（§2.2）
3. 差异对照表（§三，13 类滚动算子 + 4 类技术指标 + 3 类通用算子）
4. 混用拦截机制建议（§四，机制 A~D）

### 7.2 对派单验收标准的回应

| 验收项 | 达成判据 | 本文件回应 |
|---|---|---|
| 1. 两份判定文件产出 | 本文件（R4）+ `架构判定-SL-DEV-009-Alpha158R6归类-架构.md`（R6） | ✅ |
| 2. R4 差异对照表逐条 | 含 `min_periods`/`ddof`/窗口不足期行为 + 其余差异 | ✅ §三，13+4+3=20 类算子逐条 |
| 4. 口径域命名与禁混用机制 | 独立口径域名 `alpha158_qlib_aligned` + 混用拦截建议 | ✅ §2.3 命名 + §四 机制 A~D |
| 5. 零越权 | 只读分析 + 文档产出 | ✅ §六 |

### 7.3 下一步（供 PM/守门人决策，架构不代判断）

1. **PM 独立复核**：本判定 mtime 须晚于派单 23:42，R11 不采信自述；
2. **守门人落标记**：`factor_registry.sqlite` 的 `factor_meta` 表若加 `calibration_domain` 列，须走数据字典变更流程（架构出字段契约 → 数据工程 ALTER → 测试独立复核）；
3. **开发补文档**：`docs/alpha158_migration.md` 引用本判定 §三 差异对照表，`alpha158.py` docstring L21-25 补一句"正式判定见 `架构判定-SL-DEV-009-Alpha158口径域归属-架构.md`"；
4. **解除 IC 禁令的前提**：本判定（R4）+ R6 归类判定（另一份文件）**两份均落盘且 PM 复核通过后**，158 因子的 `status=draft` 禁令方可按 R6 归类判定的规则解除（详见 R6 归类判定 §五）。

---

## 八、台账回合登记（待 PM 在 `05-台账.md` 登记）

| 字段 | 内容 |
|---|---|
| 回合号 | AR 段下一号（待 PM 取号，AR 段实扫最大 +1） |
| 对应单 | `SL-DEV-009` 判定 (a)（R4 口径域归属） |
| 承接角色 | 架构（独立执行） |
| 交付 | 本文件 + 证据链 E1~E4 + 差异对照表 + 混用拦截机制 |
| 判定结论 | `alpha158` 构成独立口径域 `alpha158_qlib_aligned`，禁止与 `indicators_native` 同截面混用 |
| R4 结论 | **未触碰**（`alpha158` 不进生产管线，与"盘后/实时同一份"约束不冲突） |
| 越权边界 | 零越权：不改码 / 不写库 / 不建表 / 不判 gate / 不进阶段 3 |
| 交付时点 | 文件落盘 mtime（须晚于派单 23:42） |

---

*架构会话独立执行 · 2026-11-13 23:5x*

---

## 九、注记：纳入用户 23:14 裁定（2026-11-14 补充）

本判定落盘于 2026-11-14 00:12，用户「Alpha158 收敛 20」裁定（2026-11-13 23:14）早于本判定出具。裁定与本判定的关系：

- **不冲突**：用户裁定约束的是 **活跃数上限**（活跃 custom 因子收敛至 ≤20），本判定约束的是 **口径域划分**（`alpha158_qlib_aligned` 独立、禁止与 `indicators_native` 同截面混用）。二者维度不同、互不覆盖，可同时成立。
- **表述澄清**：本判定中如涉「158 全量」，均指 **引入规模**（`factor_registry` 中登记的 Alpha158 表达式总数），**非活跃数**。按用户裁定，活跃数须收敛 ≤20；引入 158 仍可保留作研究池，但跑 IC / 入选股信号的活跃因子须 ≤20（具体计数/豁免规则见 R6 归类判定 §8.3）。
- **裁定优先级**：本判定落盘晚于用户裁定，若与本裁定冲突，**以用户 23:14 裁定为准**（本判定 §六 越权边界：架构不代判断活跃数取舍）。
