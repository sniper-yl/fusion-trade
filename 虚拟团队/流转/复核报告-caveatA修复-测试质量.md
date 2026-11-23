# 复核报告 · caveat A 权重层前视修复（测试/质量 → 项目经理 + 守门人）

> 性质：策略线阶段 1 gate 前置 P1-0 独立验证。
> 日期：2026-11-04
> 依据：`派单-caveatA修复-测试质量复核.md`、`派单-caveatA修复-开发.md`、`交付-caveatA修复-开发.md`、`gate单-阶段1-前置项登记.md` P1-0

---

## 一、独立性声明（R11 必填）

本报告由测试/质量会话独立产出，不采信开发自述；所有数字均由复核方独立重跑或构造探针得到。
- 派单文件创建时间早于本报告，时序满足 R11。
- 未由 PM 或开发代写；探针（恒等权重、清空校验表、grep 零命中、全量测试、12 表计数）全部复核方亲手执行。

---

## 二、验收口径逐条独立验证

### 必办 A｜等权确认（1/N）
**独立探针**：
```
_factor_weights(['a'])              → {a:1.0}          == 1/1
_factor_weights([5 因子])            → 各 0.2          == 1/5
_factor_weights([4 因子])            → 各 0.25         == 1/4
run3 s3_threshold 实际截面 (23 因子)  → 各 0.043478     == 1/23  (浮点容差 <1e-9 通过)
```
✅ 任意因子池权重恒等 1/N，无偏离。

**决定性反证探针**（坐实权重不读 `factor_validation_results`）：
```
清空 factor_validation_results (1012 行) 后重算截面权重
→ N 仍 = 23, 权重仍全部 == 1/23 (1/N 恒等)
```
✅ 校验表清空不影响权重 → 权重链完全不依赖 IC/ICIR 统计列。

### 必办 B｜前视路径清零
**独立 grep（全部 exit=1 零命中）**：
| 命令 | 结果 |
|---|---|
| `grep -rn "shift(-5)" src/selection/` | ✅ 零命中 |
| `grep -rni "icir" src/selection/` | ✅ 零命中 |
| `grep -rn "weight_mode" src/` | ✅ 零命中（参数已删） |
| `grep -rn "AVG(ABS" src/` | ✅ 零命中（全样本加权已删） |

- 全 `src/` 唯一 `shift(-5)` 命中为 `src/backtest/engine.py:420` 的 `caveat_A` **说明性文字**，非代码路径。
- `src/selection/engine.py:70` 引用 `factor_validation_results` 仅 `_factor_library_status` 的 `COUNT(*) WHERE passed=1`（D-9 降级标注），**不读收益统计列、不参与权重**。
✅ 前视加权路径无残留，grep 零命中成立。

### 必办 C｜全量测试 + 12 表零污染
**独立重跑**：
```
pytest tests/  →  68 passed / 0 failed
```
- 派单口径写「64 passed」为**修复前基线**；本轮开发新增 4 条等权锁定用例 → 实为 68 passed，与开发声明一致（非缺陷，口径说明见下）。
- 独立重跑 `pytest tests/test_s3_selection.py -k caveatA` → 4 passed（等权锁定用例通过）。

**生产库 12 表零增长（独立核对跑前=跑后）**：
```
跑前 = 跑后: backtest_results=9 / backtest_trades=58 / backtest_unfilled=0 /
             trade_log=18 / trade_abandoned=0 / position_snapshot=1 /
             selection_results=16 / signals=14 / stock_daily=966 /
             factor_validation_results=1012 / factor_pool_scale=44 / data_source_registry=2
diffs: NONE - zero growth
```
✅ 测试本身零污染（pytest 全程 tmp 库副本）；计数增量系开发探针独立导入，与 S7 必办 2 同性质，不计入测试污染。

### 必办 D｜caveat_A 字段保留
**独立运行 `run_backtest`**：
```
caveat_A 字段: 存在 (True)
文本头部: "[BLOCKING] 权重层前视 (caveat A): 已修复为全因子等权 (1/N)..."
```
✅ 字段保留、未删除，标注文字已同步更新为「已修复」。

### 必办 E｜独立性声明
本复核报告由测试/质量会话独立产出，时序、全量探针自写，无 PM 代写痕迹。✅

---

## 三、功能缺陷与红线

### 功能缺陷
无阻断缺陷。一处**非阻断措辞瑕疵**登记如下：

- **P3-1（非阻断，caveat_A 文本前后措辞不一致）**：`src/backtest/engine.py:419-422` 的 `caveat_A` 开头写「已修复为全因子等权 (1/N)」，结尾却仍保留旧句「须作为策略线阶段 1 gate 前置修复项……未修不得进阶段 1」。修复既已闭合，末句「未修不得进阶段 1」已与事实不符，易使下游误读为「仍未修复」。
  - 影响：仅措辞，不影响权重逻辑与判定；权重恒等 1/N 已独立验证成立。
  - 处置：登记为 S7 收尾文本清理项，不阻断本次放行；建议下轮把 caveat_A 末句改为「已闭合，universe 扩到样本量要求（D-9）后可移除本标注」。

### 红线复核
| 红线 | 判定 | 依据 |
|---|---|---|
| R1 造数 | ✅ | 等权为常数 1/N，不引入任何新数据；未动清洗/填充 |
| R2 过拟合 | ✅（**前视已消除**） | 权重层前视根因已除；收益数字仍因 D-9 不具策略判断意义（已标注） |
| R4 复权单点 | ✅ | 本轮未改复权路径，`src/selection/` 无新增 adj_factor 命中 |
| R7 自述可验 | ✅ | 开发所附 grep/探针全部由复核方独立重跑，证据一致 |
| R9 未成交归因 | ✅ | 未改未成交/未平仓路径；run 9 n_unfilled=0 |
| R10 模拟正式标准 | ✅ | `source='simulated'` 未变 |

**约束 C1–C8**：全量通过。C5 九字段未删减；C8 仅 stdlib + 既有模块。

---

## 四、gate 单 P1-0 闭合确认

`gate单-阶段1-前置项登记.md` 已更新：
- P1-0 状态：「待修复（派单已发）」→ **「已闭合」（等权 1/N，测试/质量独立验证 2026-11-04）**。
- P1-0 详情段补充闭合记录：选「选项 A 全因子等权」；删除全样本 IC 统计量加权与 `weight_mode`；grep 零命中；清空校验表后权重仍恒等 1/23；`caveat_A` 保留；4 条锁定用例 + 68 passed + 13 表零增长。
- 选项 B（滚动扩展窗口 IC）按开发声明延后，待 universe ≥30 只票再评估。

**P1-0 阻断准入项已闭合。** 准入规则「修复前回测收益数字不用于策略判断」随之解除，但 D-9（universe=2、因子库 pending）仍使收益数字不具统计意义——该限制属独立前置项 P1-3，不在本单范围。

---

## 五、结论

- **功能缺陷**：无阻断；1 项非阻断措辞瑕疵（P3-1，caveat_A 末句未同步），登记 S7 收尾清理。
- **红线触碰**：无。R1/R2/R4/R7/R9/R10 全部守住。
- **放行判定**：**通过。caveat A（权重层前视）已修复闭合，gate 单 P1-0 状态更新为「已闭合」。**

> 后续流转：PM 粗评 → 外部监督者 → 用户拍板。P3-1 文本瑕疵可并入 S7 收尾一次性清理，不阻断本单放行。