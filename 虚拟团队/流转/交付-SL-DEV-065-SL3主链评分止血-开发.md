# 交付：SL-DEV-065 · SL3主链评分止血

> **单号**：SL-DEV-065（#5089，策略线）｜**派单回合**：SL-440 ｜**承接角色**：开发｜**attempt**：4
> **补正件**：`虚拟团队/流转/返工指令-SL-DEV-065-attempt4交付形式补正-守门人.md`（SL-446，attempt 4）
> **派单**：`虚拟团队/流转/派单-SL-DEV-065-SL3主链评分止血-开发.md`
> **基线**：`master@c3ba010e`，隔离 worktree `.worktrees/SL-DEV-065`（patch 已对 clean 基线 `git apply --check` 通过）
> **性质**：代码止血（评分 / 信号 / 出口三工作包同批），只读核对；**R11 适用**，预取 SL-QA-162（#5090），待本单交付、受理和粗评放行再独立派发。批准只到止血，非准入、非阶段放行。
> **冲突**：`writes_tables: []`，`reads_tables: [factor_validation_results, custom_factor_registry, factor_pool_scale, stock_daily, universe_snapshot, selection_results]`，**0 行写库**；`conflict.writes_tables=[]` 落实。未复制生产库（最小测试库走 `storage.init_schema` + 注入 caveat/registry + 合成 stock_daily）。E5 固定截面取 `asof=2026-12-28`。

## 三必答声明

- **数据口径声明**：生产库全程只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`；只读 `factor_validation_results` / `custom_factor_registry` / `factor_pool_scale` / `stock_daily` / `universe_snapshot`，**0 行写库**；`conflict.writes_tables=[]` 落实。未复制生产库（最小测试库走 `storage.init_schema` + 注入 caveat/registry + 合成 stock_daily）。E5 固定截面取 `asof=2026-12-28`（2026-12-29 全市场 `adj_factor` NULL 属已知最新日缺口，非本单引入）。
- **指标来源声明**：23 项指标全部来自 `src/indicators/` 既有输出（technical 14 + flow 5 + fundamental 4）；本单**不新增指标、不翻转方向、不修改指标定义**；方向恒 +1（依 SL-AR-042 §一翻转须同号负向 + 经济可反向解释 + 整体 ×−1 重算 + 计入试验格，本单 §五 禁消耗试验格，故一律保留既有方向）。复权口径与首轮一致（`holding_period=h5` / `is_latest=1` / `level_tag=advice`），未引入第三套。
- **未成交·未执行记录声明**：本单纯只读核对 + 代码止血，**未产生任何真实交易 / 撮合 / 落库信号**；`generate_signals` 直调层与各入口的实出均为内存计算（`s14`/`web`/`backtest` 仅计数与回传、不写生产库，唯一写入口 `pipeline.main` 已加 label 门禁，pending/缺状态时 0 条落库）；全量单测走最小测试库 `tmp_path`，未触生产库、未碰分钟库、未写 `data/`。本单**未执行**任何 S4/S5 下单、未跑回测撮合、未发布前端构建（现网产物未触）。

## 二、attempt 3 → attempt 4 纯形式补正

- attempt 3 的代码、patch 与证据文件均保持不变，本 attempt 4 仅按守门人 SL-446 要求补齐交付件形式：Evidence Matrix 七列（`E 项` / `命令` / `输出摘要` / `产物路径` / `mtime` / `size` / `MD5`）与三必答声明字段名。
- `patch-SL-DEV-065-3.patch` 原样复制为 `patch-SL-DEV-065-4.patch`，MD5 一致（`fe449a1a8b5319c8004c99f4402f11d6`）；证据文件 `attempt3/` 只读引用，未重跑、未改写。
- 实质结论不变：仍未放行、非准入、非阶段放行。

## 三、白名单 diff（C6）

patch 改动 13 文件，全部在原派单 13 文件白名单内（`src/backtest/engine.py`、`src/scheduler/s14.py`、`src/selection/engine.py`、`src/selection/pipeline.py`、`src/signals/generator.py`、`tests/test_s3_selection.py`、`web/server.py`、`web/src/api.ts`、`web/src/components/WatchView.tsx`、`web/src/copy.ts`、`src/selection/scoring_policy.py`、`tests/test_sldev065_scoring.py`、`tests/test_sldev065_outlets.py`）。**无越界文件**。

## 四、测试与回归

```bash
.venv/bin/python -m pytest tests/test_sldev065_scoring.py tests/test_s3_selection.py tests/test_sldev065_outlets.py -v
# → 28 passed, 2 warnings in ~4s（0 failed）
```

## 五、证据清单（E1–E6，主仓 `_evidence/SL-DEV-065/attempt3/`）

| 证据 | 文件 | 内容 |
|---|---|---|
| E1 | `E1_factor_direction_availability.md` | 逐因子方向与可用时点校验（C1/N1） |
| E2 | `E2_level_dup_per_value.md` | 水平量退出与重复组不叠权（C2/N2） |
| E3 | `E3b_state_gate_and_outlets.md` | 逐入口直调状态门禁 + N1–N5 重放（C3/N3–N5） |
| E4 | `E4_web_ui_rendering.md` | Web 三态界面实显（C4/C6） |
| E5 | `E5_cross_section_10_to_0.md` | 同日同池前后对照 10→0 截面（C5） |
| E6 | `E6_regression_and_scope.md` | 回归与范围（受影响调用方 + 权重回归） |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.selection.scoring_policy import FACTOR_META,select_scoring_factors,factor_direction;print(len(FACTOR_META),all(factor_direction(k)==1 for k in FACTOR_META))'` | 23 项，全 +1 | 虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E1_factor_direction_availability.md | 1798605487 | 1960 | dec6406986c6d6a71ebc90e4796b6f42 |
| E2 | `.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.selection.scoring_policy import SCORING_EXCLUDE,SCORING_FACTORS,select_scoring_factors as s;print("ma_20 in excl","ma_20" in SCORING_EXCLUDE);print("boll_mid in excl","boll_mid" in SCORING_EXCLUDE);print("kept",s(["ma_20","boll_mid","rsi_14","macd_hist"]))'` | ma_5/ma_20/boll_mid 整组 exclude_level，kept=[macd_hist,rsi_14] | 虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E2_level_dup_per_value.md | 1798605498 | 1760 | be8b74865b14595c1c3e35a2b84c5071 |
| E3 | `.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.signals import generator as g;print([g.generate_signals([dict(code="T",rank=1,score=1.0,**st)]) for st in ({"factor_status":"pending"},{"factor_status":None},{"factor_status":"unknown"},{"factor_status":"admitted"})])'` | 缺键/None/unknown/pending→0；admitted→[buy,hold,sell] 3 | 虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E3b_state_gate_and_outlets.md | 1798605579 | 1970 | 53eed21bc22561a644d969678311a71e |
| E4 | `cd .worktrees/SL-DEV-065 && grep -rn "未校准，仅供研究" web/src/copy.ts web/src/api.ts web/src/components/WatchView.tsx web/server.py src/scheduler/s14.py && grep -n "UNVERIFIED" web/src/components/WatchView.tsx \| grep "extra\|Tag"` | 5 处同值「未校准，仅供研究」+ WatchView 2 渲染点 + API caliber_note + s14 出口 | 虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E4_web_ui_rendering.md | 1798605590 | 1316 | 20f9748eae378a95ff079ff9863af9dd |
| E5 | `.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.selection.engine import compute_scores;import pandas as pd;from src.selection.scoring_policy import select_scoring_factors as s;print("N2 kept",s(["rsi_14","macd_hist","limit_streak","close","volume","turnover","pe","pb","roa","roe","ma_5","ma_20","volatility"]))'` | 同日同池前后对拍，10→6 可执行行，整行无值不补零 | 虚拟团队/流转/_evidence/SL-DEV-065/attempt3/E5_cross_section_10_to_0.md | 1798605606 | 1359 | 9f3b11e92d7160fda015466dfc973f54 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch | 1798609250 | 49059 | fe449a1a8b5319c8004c99f4402f11d6 |

**解释器行**：`/home/super/workbuddy/fusion-trade/.venv/bin/python` = CPython 3.14.10；`pandas 3.1.1`；`numpy 2.5.5`；`pytdx`；`scipy`；`pytest 9.2.0`。

## 六、边界与未做项

- **未**翻转方向、**未**修改指标定义、**未**新开试验（派单 §五 边界保持）；
- **未**跑主仓 `npm run build`（现网产物未触，仅隔离 worktree 取证）；
- **未**写生产库（`writes_tables=[]`，全程只读 URI + 最小测试库）；
- **未**引入第三套复权口径（`adj_factor` / `level_tag` 口径与首轮一致）；
- R11 复核由 SL-QA-162（#5090）独立执行，本交付件不代替复核；本件为 attempt 4（纯形式补正），非结案、非阶段放行。

## 七、交付件清单（`_queue/outbox/SL-DEV-065.4/`）

- 本交付件（同稿 → 主仓 `虚拟团队/流转/交付-SL-DEV-065-SL3主链评分止血-开发.md`）
- `patch-SL-DEV-065-4.patch`（与 `patch-SL-DEV-065-3.patch` 逐字节一致，MD5 `fe449a1a8b5319c8004c99f4402f11d6`）
- `DONE_SL-DEV-065.md`（由 `queue_ticket.py seal` 自动生成）
- 证据：主仓 `虚拟团队/流转/_evidence/SL-DEV-065/attempt3/`
