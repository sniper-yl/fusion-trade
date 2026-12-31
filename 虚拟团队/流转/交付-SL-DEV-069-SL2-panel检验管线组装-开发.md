# 交付：SL-DEV-069 · SL-2 panel 检验管线组装（开发）

> 单号 SL-DEV-069（策略线 #5099）｜承接角色：开发（dev）｜票 `SL-DEV-069.1`（第 1 次）
> 派单件：`虚拟团队/流转/派单-SL-DEV-069-SL2-panel检验管线组装-开发.md`
> 施工基线：HEAD `c1c16b34`
> 交付件落点：`虚拟团队/流转/_queue/outbox/SL-DEV-069.1/` + `虚拟团队/流转/`
> **分段说明**：段 1、段 2（代码部分）、段 4 已落盘；**段 3（全量过筛）阻塞未跑**——见 §派单前置阻塞。

## 三必答

- **数据口径声明**：`writes_tables: []`——不写生产库、不建表、不建快照、不写准入/登记表。所有生产库访问仅 `file:...?mode=ro&immutable=1` 只读。未触碰 OOS（`ASOF_MAX` 未改），未跑正式 gate1，未判 admitted，未消耗试验格。
- **指标来源声明**：单测使用 mock 数据（不依赖生产库）；`limit_streak` 抽样回归用生产库只读取样（3 个调仓期 × 每期 300 票，小样本，**非 SL-1 全量验收算例**，仅作方向性验证）；F-1/F-6（`m_intraday_rev_20d`/`m_amihud_20d`）不在当前 `src/factors` 因子库内（属 061 分钟线因子），本次无法复跑全量对拍，如实记录。
- **未成交·未执行记录声明**：本单零交易、零下单、零成交记录；未写任何交易/信号表。

## §派单前置阻塞（段 3——全量过筛，未跑）

派单 §十五 段 3 前置：「守门人已出预注册并冻结 `m_batch`」。实核：

- `data/trials_ledger.json` 现行 `r6_ledger.trial_cells = 170`（135 + 35）；`m_batch = 2` / `m = 172` 属 SL-DE-153 已锁批，规格拆解明确「不能把该 2 格借给 SL-2」。
- 检索 `虚拟团队/流转/` 未发现 SL-2 全量 450+23 过筛的守门人预注册（含冻结 `m_batch`）件。
- 按派单 §三「预注册前起跑全量 = FAIL」，**未跑全量过筛**，段 3 产出（`scripts/sl2_panel_screen.py` 过筛清单、R4–R5 反例、可复跑哈希对拍、A2/A3/A4/A6/A7 全量证据）**未产出**，如实报阻塞，待守门人出预注册并冻结 `m_batch` 后另段续跑。

## §已交付内容

| 段 | 文件 | 变更 |
|---|---|---|
| 1 | `src/factors/panel_engine.py` | 补完 `build_panel_for_reb`（批量加载 + `_apply_adj` 复权 + `_shift_date`）+ `run_panel_entry` panel 模式接入 `cross_section.build_period_frame` / `preprocess.preprocess` / `run_from_periods`；移除 NotImplementedError 桩 |
| 1 | `web/src/components/DashboardView.tsx:685` | `未验证 · 仅供研究参考` → `未校准，仅供研究参考` |
| 1 | `web/server.py:3445` | 文档串旧文案 → `未校准，仅供研究参考`（未动 copy.ts、未 `npm run build`） |
| 2 | `src/factors/cost_model.py`（新） | ADR-042 A5 参数表：佣金 2.5bp 最低 5 元（临界 20,000 元）、印花 5bp 卖单边、过户 0.1bp 双边、滑点 10/20bp；往返 30.2/50.2bp；`net_return = gross - turnover*C/10000` |
| 2 | `src/factors/pit_filters.py`（新） | PIT 双表取交（`stock_tradability` ∩ `stock_st_history`）、默认排除北交所 83/87/92、无记录 fail-closed |
| 2 | `tests/test_sl2_pipeline.py`（新） | 6 条单测（成本/最低佣金/net/预处理 fail-closed/PIT 逻辑/双表取交），全绿 |
| 4 | 证据/交付/patch | 见 Evidence Matrix 与 patch |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `./.venv/bin/python -m pytest tests/test_sl2_pipeline.py -q` | 6 passed in 0.91s, rc=0 | 虚拟团队/流转/_evidence/SL-DEV-069/E1_pytest.txt | 1798697289 | 103 | 307930cba3be7360598b8d9ec6205a78 |
| E2 | `python -c` cost_model/pit_filters/panel_engine 冒烟 | roundtrip 30.2/50.2, commission 20000=5.0/30000=7.5, net ok, callable True | 虚拟团队/流转/_evidence/SL-DEV-069/E2_cost_pit.txt | 1798697291 | 190 | e9d3e6843829edaf801aaa7243ae3d6a |
| E3 | `grep -n 未校准，仅供研究参考 DashboardView.tsx server.py` | 两处命中，旧串 `未验证 · 仅供研究参考` 0 命中 | 虚拟团队/流转/_evidence/SL-DEV-069/E3_copy_grep.txt | 1798697291 | 297 | a691c0ebdecc6c768f4999d8c36cb2c5 |
| E4 | `python -c` limit_streak 3 期×300 票只读抽样回归 | IC +0.0434 / RankIC −0.0053 异号 → G1=False（RankIC 否决，方向与 SL-1 预期一致；非全量） | 虚拟团队/流转/_evidence/SL-DEV-069/E4_limit_streak_sample.txt | 1798697339 | 253 | 6732a4158694299dcfa3070cc51ad0f1 |
| E5 | `git diff HEAD -- 本单 6 文件` + `git apply --stat` | 6 files changed, 336 insertions(+), 14 deletions(-)；仅本单改动 | 虚拟团队/流转/_evidence/SL-DEV-069/patch-SL-DEV-069.patch | 1798697381 | 17098 | d80f180c0e38708854e530f67fd6a62e |

## §未完成 / 阻塞项（如实报，不降门槛）

1. **段 3 全量过筛（A2、A3、A4、A6、A7、R4–R5）**：前置预注册（含冻结 `m_batch`）缺失，**未跑**；`scripts/sl2_panel_screen.py` 未产出。
2. **A1 全量对拍**：`F-1`/`F-6` 不在当前因子库，无法复跑；`limit_streak` 仅做小样本抽样（方向吻合：IC 正 / RankIC 负 → 被 G1 RankIC 否决），**非 SL-1 全量验收算例**。
3. 本单未改 `testing.py`/`validation.py`/`deflated_sharpe.py` 的既有阈值；m 取 `data/trials_ledger.json` 的 `trial_cells` 既有函数未动。

## §零越权确认

- 未写生产库 / 未建表 / 未跑 gate1 / 未判 admitted / 未触 OOS / 未消耗未预注册试验格。
- 未动 `data/`、`config/`、纲领、台账、索引、他人派单/交付；未 `git add .` / `git add -A` / 未提交（仅导出 patch）。
- R11：适用（另派 SL-QA-* 独立复核），本单不代判。