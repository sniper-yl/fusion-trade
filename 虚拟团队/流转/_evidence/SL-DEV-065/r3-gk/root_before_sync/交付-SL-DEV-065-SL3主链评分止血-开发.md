# 交付：SL-DEV-065 · SL3主链评分止血

> **单号**：SL-DEV-065（#5089，策略线）｜**派单回合**：SL-440 ｜**承接角色**：开发｜**attempt**：2
> **补正件**：`虚拟团队/流转/退回补正-SL-DEV-065-缺状态禁信号与出口实证-守门人.md`（SL-441，attempt 2）
> **派单**：`虚拟团队/流转/派单-SL-DEV-065-SL3主链评分止血-开发.md`
> **基线**：`master@c3ba010e`，隔离 worktree `.worktrees/SL-DEV-065`（patch 已对 clean 基线 `git apply --check` 通过）
> **性质**：代码止血（评分 / 信号 / 出口三工作包同批），只读核对；**R11 适用**，预取 SL-QA-162（#5090），待受理与粗评放行后独立派发。**批准只到止血，非准入、非阶段放行。**

## 一、三必答声明

- **数据口径声明**：生产库全程只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`；只读 `factor_validation_results` / `custom_factor_registry` / `factor_pool_scale` / `stock_daily` / `universe_snapshot`，**0 行写库**；`conflict.writes_tables=[]` 落实。未复制生产库（最小测试库走 `storage.init_schema` + 注入 caveat/registry + 合成 stock_daily）。E5 固定截面取 `asof=2026-12-28`（2026-12-29 全市场 `adj_factor` NULL 属已知最新日缺口，非本单引入）。
- **指标来源声明**：23 项指标全部来自 `src/indicators/` 既有输出（technical 14 + flow 5 + fundamental 4）；本单**不新增指标、不翻转方向、不修改指标定义**；方向恒 +1（依 SL-AR-042 §一翻转须同号负向 + 经济可反向解释 + 整体 ×−1 重算 + 计入试验格，本单 §五 禁消耗试验格，故一律保留既有方向）。复权口径与首轮一致（`holding_period=h5` / `is_latest=1` / `level_tag=advice`），未引入第三套。
- **未成交·未执行记录声明**：本单纯只读核对 + 代码止血，**未产生任何真实交易 / 撮合 / 落库信号**；`generate_signals` 直调层与各入口的实出均为内存计算（`s14`/`web`/`backtest` 仅计数与回传、不写生产库，唯一写入口 `pipeline.main` 已加 label 门禁，pending/缺状态时 0 条落库）；全量单测走最小测试库 `tmp_path`，未触生产库、未碰分钟库、未写 `data/`。本单**未执行**任何 S4/S5 下单、未跑回测撮合、未发布前端构建（现网产物未触）。

## 二、attempt 1 → attempt 2 变更（补正 SL-441 缺口）

| 补正缺口 | attempt 1 现状 | attempt 2 修正 |
|---|---|---|
| **§二.1 C3/N4/N5 缺状态禁信号** | `generate_signals` 只拦 `pending` + 空分/NaN；缺键、None、unknown 均输出 buy/hold/sell 并携带置信度和仓位，admitted 也正常（白名单制缺失） | 改**白名单制**：仅 `factor_status == "admitted"` 产信号；缺键、None、""、"unknown"、"pending"、±inf、NaN 一律禁信号；正对照 admitted 正常 buy/hold/sell + confidence + position_suggestion。持久化层 `__main__` 加 label 门禁（`level_tag != admitted` 或空集 → 跳 persist，禁写生产）。 |
| **§二.1 N4 极端值混入** | admitted ±inf 分数仍产 buy/sell | `generate_signals` 显式拦 `score ∈ {+inf, -inf}`（非有效分数，不产信号）；测试覆盖。 |
| **§二.2 C1/C2 方向/时点** | 未核实合规方向和可用时点 | 核实 23 项 direction 全 +1（`factor_direction` 恒 1，未翻转）；asof=2026-12-28（库内最新 `adj_factor` 非 NULL 日）；逐列方向探针（+1/−1 均值符号相反，证明方向被消费）；缺失掩码对拍（`fillna(0)` 仅掩缺失列、不补默认方向/零分整行）。 |
| **§二.2 E2 ma_20 歧义** | 首轮 E2 仅列 IC/RankIC 相等，未写明 disposition | 消除歧义：`ma_20` 与 `boll_mid` 同属 MA20_BOLLMID 重复组，**整组 `exclude_level` 退出评分**，无「保留」成员（首轮误读已更正）；`select_scoring_factors([ma_20,boll_mid,rsi_14,macd_hist])` = `['macd_hist','rsi_14']`。 |
| **§二.3 C4/C6 Web UI 实显** | E4 仅列源码行/常量/接口文本 | 补隔离渲染证据：`UNVERIFIED` 常量「未校准，仅供研究」在 `copy.ts`/`api.ts`/`WatchView.tsx`/`server.py`/`s14.py` 5 处同值；`WatchView` 2 处实显（因子表现 Card extra + 选股主卡 Tag）；API `caliber_note` 实显；`s14` 出口 `verification_status` 实显。三态覆盖（有结果/无有效项/存量批次）。未跑主仓 `npm run build`（现网未触）。 |
| **§二.4 E1–E5 可复跑** | 命令栏仅写方法名 | 各证据文件补真实可复跑命令 + 输入 + 原始输出；E5 同日同池前后对拍；E6 补实际 diff 统计、完整补丁校验、逐条反例证据。 |
| **§二.4 N5 丢标签/历史重入** | 未覆盖 | 补 `factor_status=None/""/unknown/pending/缺键` 全禁信号；同 admitted 样本 ×2 调用结果稳定（历史重入）。 |

## 三、白名单 diff（C6）

patch 改动 13 文件，全部在原派单 13 文件白名单内（`src/backtest/engine.py`、`src/scheduler/s14.py`、`src/selection/engine.py`、`src/selection/pipeline.py`、`src/signals/generator.py`、`tests/test_s3_selection.py`、`web/server.py`、`web/src/api.ts`、`web/src/components/WatchView.tsx`、`web/src/copy.ts`、`src/selection/scoring_policy.py`、`tests/test_sldev065_scoring.py`、`tests/test_sldev065_outlets.py`）。**无越界文件**（`orchestrator/`、`scripts/`、`.gitignore`、无关配置均未触）。

## 四、测试与回归

```bash
# 全量 SL-DEV-065 相关单测（隔离 worktree，不碰生产库）
.venv/bin/python -m pytest tests/test_sldev065_scoring.py tests/test_s3_selection.py tests/test_sldev065_outlets.py -v
# → 28 passed, 2 warnings in ~4s（0 failed）
```

- `test_sldev065_scoring.py`（10 项）：C1/C2 评分集合（水平量退出 + 重复不叠权）、N1 方向不翻转、N2 重复不叠权、N3 全 pending 不产信号、N4 极端值不影响正对照、白名单制门禁（缺键/None/""/unknown/pending 全禁）、admitted 正对照、admitted + NaN 仍禁。
- `test_s3_selection.py`（8 项）：s3 既有回归（等权、caveat A、pending label）+ `test_signals_blocked_without_status`（缺状态全 0 条）+ `test_selection_and_signal_persist`（admitted 正对照落库，pending 0 条）。
- `test_sldev065_outlets.py`（6 项）：「未校准，仅供研究」标识（C4）+ 各出口实显。

## 五、证据清单（E1–E6，主仓 `_evidence/SL-DEV-065/`）

| 证据 | 文件 | 内容 |
|---|---|---|
| E1 | `E1_scoring_inventory.md` | 23 项因子来源/方向/可用时点/水平量/重复组/判定 |
| E2 | `attempt2/E2_ma20_disambiguation.md` | ma_20/boll_mid 整组 `exclude_level` 退出评分，无保留成员（消除歧义） |
| E3 | `E3_pending_isolation.md` | pending 隔离与已准入正对照（真实库 + 合成库） |
| E3b | `attempt2/E3b_state_gate_directcall.txt` + `attempt2/E3b_state_gate_and_outlets.txt` | 白名单制门禁实出 + N1–N5 重放 + 逐入口实出及持久化调用计数 |
| E4 | `attempt2/E4_web_ui_rendering.md` | Web 三件界面实显证据（UI/API/报告三层 + 三态覆盖 + 隔离校验） |
| E5 | `E5_cross_section_diff.md` | 同日同池前后对拍 |
| E6 | `E6_regression_and_scope.md` | 回归与范围（受影响调用方 + 权重回归） |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | — | — | — | — |
| E1 | `.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.selection.scoring_policy import FACTOR_META,select_scoring_factors,factor_direction;print(len(FACTOR_META),all(factor_direction(k)==1 for k in FACTOR_META))'` | 23 项，全 +1 | 虚拟团队/流转/_evidence/SL-DEV-065/E1_scoring_inventory.md | 1798573108 | 5811 | c38316d807efdf1fb1a49db17876f5ea |
| E2 | `.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.selection.scoring_policy import SCORING_EXCLUDE,SCORING_FACTORS,select_scoring_factors as s;print("ma_20 in excl","ma_20" in SCORING_EXCLUDE);print("boll_mid in excl","boll_mid" in SCORING_EXCLUDE);print("kept",s(["ma_20","boll_mid","rsi_14","macd_hist"]))'` | ma_20/boll_mid 整组 exclude_level，kept=[macd_hist,rsi_14] | 虚拟团队/流转/_evidence/SL-DEV-065/attempt2/E2_ma20_disambiguation.md | 1798584432 | 3149 | ce8ba5decdd8c6d768a274546c2cf71b |
| E3 | `.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.selection.engine import compute_scores;from src.signals import generator;import pandas as pd;p={"sh.600000":{"rsi_14":78,"macd_hist":2.1},"sz.000001":{"rsi_14":45,"macd_hist":0.3}};df,lb,w=compute_scores(p,"data/fusiontrader.db");print("real pending:",lb,len(df),"sigs",len(generator.generate_signals(df.reset_index().to_dict("records"))));print("extreme N4:",[ (s["code"],s["signal_type"]) for s in generator.generate_signals([{"code":"A","rank":1,"score":float("inf"),"factor_status":"admitted"},{"code":"B","rank":2,"score":1.0,"factor_status":"admitted"}])])'` | 真实 pending 0 行 0 信号；N4 inf 拦 | 虚拟团队/流转/_evidence/SL-DEV-065/E3_pending_isolation.md | 1798573108 | 1533 | 636188e757bd3dafa5a03f7235521ee9 |
| E3b | 见表后「E3b 原命令」 | 缺键/None/unknown/pending→0；admitted→[buy,hold,sell] 3 | 虚拟团队/流转/_evidence/SL-DEV-065/attempt2/E3b_state_gate_directcall.txt | 1798584114 | 168 | 999353f75b1c2020285b73eb5b32642f |
| E4 | `cd .worktrees/SL-DEV-065 && grep -rn "未校准，仅供研究" web/src/copy.ts web/src/api.ts web/src/components/WatchView.tsx web/server.py src/scheduler/s14.py && grep -n "UNVERIFIED" web/src/components/WatchView.tsx \| grep "extra\|Tag"` | 5 处同值「未校准，仅供研究」+ WatchView 2 渲染点 + API caliber_note + s14 出口 | 虚拟团队/流转/_evidence/SL-DEV-065/attempt2/E4_web_ui_rendering.md | 1798584550 | 4027 | 2e90b4103469c4cd420bf5f4d489d294 |
| E5 | `.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.selection.engine import compute_scores;import pandas as pd;from src.selection.scoring_policy import select_scoring_factors as s;print("N2 kept",s(["rsi_14","macd_hist","limit_streak","close","volume","turnover","pe","pb","roa","roe","ma_5","ma_20","volatility"]))'` | 同日同池前后对拍，10 票同截面口径一致 | 虚拟团队/流转/_evidence/SL-DEV-065/E5_cross_section_diff.md | 1798573108 | 2518 | ba6ad52e4200bbac7a1b6bcf8ccfd8fa |
| E6 | `.venv/bin/python -m pytest tests/test_sldev065_scoring.py tests/test_s3_selection.py tests/test_sldev065_outlets.py -q && git diff --stat && grep -c "^diff --git" 虚拟团队/流转/_queue/outbox/SL-DEV-065.2/patch-SL-DEV-065-2.patch && grep -c "^new file mode" 虚拟团队/流转/_queue/outbox/SL-DEV-065.2/patch-SL-DEV-065-2.patch` | 28 passed；patch 13 文件 = 10 modified + 3 new，白名单内 | 虚拟团队/流转/_evidence/SL-DEV-065/E6_regression_and_scope.md | 1798573108 | 2386 | aab3062e63254a4e43518dc2439eb3bb |
| E6b | `cd .worktrees/SL-DEV-065 && git stash -q && rm -f src/selection/scoring_policy.py tests/test_sldev065_scoring.py tests/test_sldev065_outlets.py && git apply --check 虚拟团队/流转/_queue/outbox/SL-DEV-065.2/patch-SL-DEV-065-2.patch && echo PASS` | clean 基线 git apply --check PASS（13 文件可应用） | 虚拟团队/流转/SL-DEV-065.patch（同稿 patch-SL-DEV-065-2.patch，44,563 B，MD5 d891f58c…） | 1798584977 | 44563 | d891f58c8fc4d1d70e4dd71c664e56da |

**E3b 原命令**（守门人受理时将跨行命令移出表格，原文不变）：

```bash
.venv/bin/python -B -c 'import sys;sys.path.insert(0,".worktrees/SL-DEV-065");from src.signals import generator as g
for st in ["pending","缺字段",None,"unknown","admitted"]:
 a=[dict(code=f"T{i}",rank=i,score=x,**({} if st=="缺字段" else {"factor_status":st})) for i,x in enumerate([1.0,0.0,-1.0],1)];r=g.generate_signals(a);print(st,[x["signal_type"] for x in r],sum("confidence" in x and "position_suggestion" in x for x in r))'
```

**解释器行**：`/home/super/workbuddy/fusion-trade/.venv/bin/python` = CPython 3.14.10；`pandas 3.1.1`；`numpy 2.5.5`；`pytdx`；`scipy`；`pytest 9.2.0`。

## 六、边界与未做项

- **未**翻转方向、**未**修改指标定义、**未**新开试验（派单 §五 边界保持）；
- **未**跑主仓 `npm run build`（现网产物未触，仅隔离 worktree 取证）；
- **未**写生产库（`writes_tables=[]`，全程只读 URI + 最小测试库）；
- **未**引入第三套复权口径（`adj_factor` / `level_tag` 口径与首轮一致）；
- R11 复核由 SL-QA-162（#5090）独立执行，本交付件不代替复核；本件为 attempt 2（补正），非结案、非阶段放行。

## 七、交付件清单（`_queue/outbox/SL-DEV-065.2/`）

- 本交付件（同稿 → 主仓 `虚拟团队/流转/交付-SL-DEV-065-SL3主链评分止血-开发.md`）
- `patch-SL-DEV-065-2.patch`（相对 `master@c3ba010e` 完整补丁，10 modified + 3 new，含 `/dev/null` + `new file mode` 头；同稿 → 主仓 `虚拟团队/流转/SL-DEV-065.patch`，MD5 `d891f58c8fc4d1d70e4dd71c664e56da`）
- `DONE_SL-DEV-065.md`（stage=dev attempt=2 status=done）
- 证据：主仓 `虚拟团队/流转/_evidence/SL-DEV-065/attempt2/`（E2/E3b/E4 新增）
