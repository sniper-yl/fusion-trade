# Alpha158 口径域判定 · R4（指针件）

> **性质**：**指针件，非权威**。完整判定见 `虚拟团队/流转/架构判定-SL-DEV-009-Alpha158口径域归属-架构.md`（架构会话 2026-11-13 23:5x 产出，权威版本）。
> **本文件作用**：满足 `派单-架构-SL-DEV-009-Alpha158双判定-架构.md` 验收标准 1 的 `docs/` 路径命名要求；内容与权威版本一致，若冲突以 `虚拟团队/流转/` 版为准。

---

## 一句话结论

**`alpha158` 算子库登记为独立口径域 `alpha158_qlib_aligned`，与 `indicators`（`indicators_native`）口径不同，禁止同截面混用。**

## 核心差异（逐条见权威版 §三）

| 差异点 | `alpha158`（`alpha158_qlib_aligned`） | `indicators`（`indicators_native`） |
|---|---|---|
| `min_periods` | **1**（窗口未满即有值） | **w**（pandas 默认，窗口未满为 NaN） |
| 影响 | 5 日线前 4 日、60 日线前 59 日行为相反 | — |
| `ddof`（std） | 1（pandas 默认） | 1（pandas 默认）—**无差异** |
| 同名概念 | `alpha158_rolling_5_ma` = `Mean(close,5)/close`（比值） | `ma_5` = `close.rolling(5).mean()`（价格原值） |
| 算子覆盖 | 13 类滚动 + 3 类通用 | 4 类技术指标（MA/MACD/RSI/Bollinger） |
| 重叠 | 仅 Mean / Std 两类 | 仅 Mean / Std 两类 |

## R4 结论

- **R4 未触碰**：`alpha158` 不进生产管线（`indicators.compute_all` 不调用它），与 R4"盘后/实时同一份"约束不冲突；
- **登记为独立口径域后转为合规**：`alpha158_qlib_aligned` 成为合法的研究侧第二口径域（专用于 Alpha158 对照实验）。

## 禁混用机制（建议）

1. **口径域标记**：`factor_meta` 表 / `config/factor_catalog.json` 加 `calibration_domain` 字段；
2. **研究入口拦截**：因子池加载时校验 `calibration_domain` 唯一性（伪代码见权威版 §四机制 B）；
3. **代码层隔离**：已满足（`alpha158.py` 不 import `src/indicators`）；
4. **文档警告**：已满足（`alpha158.py` L21-25 docstring）。

## 边界

- 未改一行代码、未写库、未判 gate、不进阶段 3；
- 纯文档动作，权威版本落 `虚拟团队/流转/`。

---

*指针件 · 2026-11-13 23:5x*