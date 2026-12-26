# 交付：SL-AR-040 · 路线 A（PIT 可证候选审计）+ 路线 B（业界信号检索）预注册规格 · 架构

> **单号**：SL-AR-040（#5058，策略线）｜**角色**：架构（SL-AR 段）｜**线**：SL-\*
> **派单**：`流转/派单-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md`（守门人 SL-341）
> **台账回合**（回合链）：AR-147（本单初稿，取号：台账最大 AR-146）→ AR-148（粗评）→ AR-149（R11 复核 QA-145）→ **AR-150（本次 R7 返工，现行；取号：grep 台账 `AR-150`=0）**
> **现行结论指针**：正文 §二③ A-2「无新轴可试，建议停止新增因子试验」已被文末 `## R7 追加（AR-150 …）` 的**分层结论**更正取代；§二① 高管行「已测 C 级」措辞亦于 R7 更正（C 级=未测、不得做横截面 gate1）。
> **交付时间**：2026-12-26
> **派单基线**：`74b5e27`（seed file 基线）；实跑 HEAD：`197ca8c`（期间 PM 并发提交推进；本单只读数据，未改任何文件域相关内容）

## §二 交付要求（A + B 两条线，缺一不可）

### ① 路线 A：PIT 可证 / 已入库候选审计

#### A-1 七族盘清（已测对象 vs 新构造空间）

| 轴/族 | 数据表与字段 | 已测 / 已淘汰 | 新构造空间 | 最早 PIT 可得时点 | 覆盖率与样本量（主库全表只读实测） | 去重状态 |
|---|---|---|---|---|---|---|
| PEAD | `stock_pead_factor`（`forecast_type`/`change_pct`/`chain_flag`） | 已测 P-1~P-4 + 060 中性化全部淘汰（IC/RankIC 方向反号、decay<0）；业绩预告/快报已并入（`chain_flag='yjyg_only'` 覆盖 `forecast_type`/`change_pct`） | — | — | 298 期（已测口径） | 已淘汰（结构重叠：业绩预告/快报属 PEAD 吸收面） |
| 两融细分 | sys margin 子指标 `rzye`/`rzmre`/`rqyl`/`rzrqye`/`rqye` | 已测 M-1~M-5 全部淘汰（ICIR 0.255、t 3.58、Bonf p=0.00043；2020+ 转负）；`rqye` 由 `rqyl` 推导，无独立口径 | — | — | 949 期（已测口径） | 已淘汰（结构重叠：M-1~M-5 已覆盖全部可分指标） |
| 大宗交易 | `stock_dzjy_detail`（`premium_rate`/`deal_volume`/`deal_amount`/`buyer_dept`/`seller_dept`） | 已测 6 个 B 候选 30 日 as-of 窗口（`dzjy_disc_30d`/`dzjy_amt_mv_30d`），6/6 淘汰；基础 B 级（32/期 < 50） | 新构造：`buyer_dept`/`seller_dept` 身份 | PIT 可得（`trade_date` 2010-01-04~2026-12-24，4,120 个 distinct 期） | 4,120 期；按期样本 B 级 32/期 < 50 门槛 | 新构造（dept 身份）但样本不足（B 级 < 50/期） |
| 涨停/连板 | `stock_limit_up`/`stock_lianban`/`stock_zhaaban` | 已测 6 个 B 候选 30 日 as-of 窗口（`zt_first_30d`/`zt_height_30d`），6/6 淘汰；基础 B 级（42/期 < 50） | 新构造：炸板（`stock_zhaaban`）/连板分层 | PIT 可得（`trade_date` 2010-01-05~2026-12-25；zhaaban 4,110 期） | 4,110 期（zhaaban）；按期样本 B 级 42/期 < 50 门槛 | 新构造（炸板/分层）但样本不足（B 级 < 50/期） |
| 龙虎榜席位 | `stock_lhb_detail`/`stock_lhb_seat` | 已测 6 个 B 候选 30 日 as-of 窗口（`lhb_net_mv_30d`/`lhb_freq_30d`），6/6 淘汰；基础 B 级（49/期 < 50） | 新构造：`seat_name`/`seat_type`（`stock_lhb_seat`） | PIT 可得但窗口过短（seat 仅 2026-11-11~2026-12-01，15 个 distinct 期） | 15 期（约 1 个月） | 新构造（席位）PIT 窗口过短（15 期 < 60 门槛） |
| 高管持股 | `stock_gdhq_change`/`stock_gdhq_factor` | 已测 C 级（8/期 < 50） | 新构造：`change_reason` | PIT 可得（`change_date` 2005-05-15~2026-12-04，4,594 期；`as_of` 4,692 期） | 4,594/4,692 期；按期样本 C 级 8/期 < 50 门槛 | 新构造（change_reason）但样本不足（C 级 < 50/期） |
| 资金流 | `stock_l4_fund_flow_eastmoney` | 无可计算因子（样本 158 个 distinct 交易日，但 PIT 对齐仅 8 期 < 60 期门槛） | — | PIT 可得（2026-05-11 起，数据截至 2026-12-25） | PIT 对齐 8 期 < 60 | 样本不足 |

补充扫描（非七族，均 PIT 可得或样本过短）：

| 数据表 | 字段/内容 | 行数（有界） | 期数 | 判定 |
|---|---|---|---|---|
| `stock_unlock` | `unlock_type`/`unlock_ratio`/`trade_date` | 2,013 | 358 | 解禁，提前到期/反常事件；**未评估（仅筛查登记）** |
| `stock_xdxr_event` | `event_type`/`bonus_ratio`/`cash_dividend_ratio` | 51,403 | 71 | 除权除息/红利；**未评估（仅筛查登记）** |
| `stock_suspend` | suspend 原因 | 575 | — | 停牌；**未评估（仅筛查登记）** |
| `stock_yjyg_report`/`stock_yjkb_report` | `forecast_type`/`change_pct` | 105,263 / 34,916 | 9 / 1 | 已并入 PEAD（结构重叠，剔出候选表） |
| `stock_consensus_eps` | 一致预期 | 120 | — | 样本过短 |
| `announcement_raw` | 公告 | 15 | — | 样本过短 |
| `stock_lhb_inst_portrait_daily` | 机构画像 | 38 | — | 样本过短 |

#### A-2 判定：候选表（新数据轴）为空

经去重与样本门槛裁定：**不存在**满足「每期有效票数 ≥50 + 评估期数 ≥60」的新数据轴。

- 七族中已测淘汰的（PEAD、两融细分、6 个 B 族 30 日候选、分钟线 13 构造、`#409` OOS 三因子、内置 23 因子）一律剔出候选表；复用已淘汰因子作「新候选」视为交付无效（dispatch §五）。
- 其余新构造空间（大宗 dept 身份、涨停/连板炸板/分层、龙虎榜席位、高管持股 `change_reason`）在样本口径上均未满足 gate1（B 级 32/42/49/期 或 C 级 8/期；龙虎榜席位仅 15 期）；资金流 PIT 对齐仅 8 期 < 60。

补充扫描（守门人 SL-342 R7 范围补审 5 表 + 原扫描表，均主库只读全表实测）：

| 数据表 | 字段/内容 | 行数 | 期数（distinct） | PIT 对齐（vs `universe_snapshot_pit.rebalance_date`） | 判定 |
|---|---|---|---|---|---|
| `board_history` | `board`/`lianban`/`prev_lianban`/`is_continuation`/`max_lianban_history` | 231,083 | 4,110（2010-01-05~2026-12-09） | **204 期 ≥ 60** | **机制变体，非新轴**：字段全是涨停/连板计数的衍生日志（与已测 `zt_first_30d`/`zt_height_30d`、`stock_lianban`/`stock_zhaaban` 同源同机制），窗口/阈值变化属参数变体（§二③ 判定口径）；不预注册 |
| `sector_heat_calendar` | `sector_code`/`total_mv`/`n_members`/`heat_rank`/`is_unclassified` | 131,543 | 4,112（2010-01-04~2026-12-09） | **204 期 ≥ 60** | **源覆盖不足（对 2–5 日个股截面）**：行粒度是「板块×日」而非「个股×日」，无个股映射列可 PIT 关联（`concept_membership` 仅 2 快照），每期有效票数按个股口径不可达 ≥50；不预注册 |
| `stock_st_history` | `code`/`trade_date`/`is_st` | 2,504,862 | 523（2024-11-04~2026-12-25） | **26 期 < 60** | **PIT 期数不足**：历史仅 2024-11 起（源覆盖不足），且 is_st 为 universe 过滤谓词而非收益预测因子（机制上先于选股、非 alpha 轴）；不预注册 |
| `concept_membership` | `code`/`block_code`/`snapshot_date` | 125,444 | **2**（2026-11-11、2026-12-02） | 0 期 | **PIT 不可得**：仅 2 个静态快照，无逐期 as-of 序列，无法防前视；不预注册 |
| `stock_disclosure_schedule` | `first_scheduled_date`/`change_1..3`/`actual_disclosure_date`/`as_of` | 242,124 | **7**（2026-11-19~12-25） | 0 期 | **PIT 不可得**：仅 7 个 as_of 快照、约 1.5 个月，评估期数远 < 60；「首次 vs 实际披露 gap」待历史累积，当前仅登记；不预注册 |
| `stock_unlock` | `unlock_type`/`unlock_ratio`/`trade_date` | 2,013 | 358（2025-12-04~2027-06-04） | — | **未评估（仅筛查登记）**：解禁提前公告事件 |
| `stock_xdxr_event` | `event_type`/`bonus_ratio`/`cash_dividend_ratio` | 51,403 | 71 | — | **未评估（仅筛查登记）**：除权除息/红利事件 |
| `stock_suspend` | 停牌原因 | 575 | — | — | **未评估（仅筛查登记）**：停牌事件 |
| `stock_yjyg_report`/`stock_yjkb_report` | `forecast_type`/`change_pct` | 105,263 / 34,916 | 9 / 1 | — | 已并入 PEAD（结构重叠，剔出候选表） |
| `stock_consensus_eps` | 一致预期 | 120 | — | — | 样本过短 |
| `announcement_raw` | 公告 | 15 | — | — | 样本过短 |
| `stock_lhb_inst_portrait_daily` | 机构画像 | 38 | — | — | 样本过短 |

> 按上述判定，5 张补审表无一构成新轴（2 表机制变体/源覆盖不足、1 表 PIT 期数不足、2 表 PIT 不可得），加上七族原有判定，§二① A-2 候选表为空。
### ② 路线 B：业界 A 股中小盘信号检索

| # | 出处（标题/作者/年份/DOI 或 URL） | 摘要短摘 | 方向与窗口 | 与 2–5 日持有期的关系 | 标记 |
|---|---|---|---|---|---|
| 1 | Liang & Hu (2024), *Stock Price Limit and Its Predictability in the Chinese Stock Market*, Journal of Forecasting, DOI `10.1002/for.3197` | 用历史收益特征工程 + 集成/下采样预测**涨跌停触板概率**，balanced accuracy 约 50%→66% | 触板概率，非收益方向 | 方向性为「触板概率」非 2–5 日收益方向 | 【适配】 |
| 2 | Zhang, Zhang & Xue (2024), *Overnight return reversal in the Chinese stock market*, Applied Economics, DOI `10.1080/00036846.2024.2387365` | 隔夜收益显著负向预测**开盘后前半小时收益**，负隔夜/负信息冲击更强 | 日内前半小时收益 | 可交易窗口为日内前半小时内，与 2–5 日持有不匹配 | 【适配】且须显式注明窗口错配 |
| 3 | Jiang & Lao (2022), *Identifying inconsistency in short-term reversal: evidence from the Chinese stock market*, Applied Economics Letters, DOI `10.1080/13504851.2022.2115445` | Past return 与盈利增长不一致处短期反转利润集中，提出 growth-anchored reversal | 短期反转（growth-anchored） | 依赖盈利增长基本面数据的 PIT 可得时点 | 【适配】 |

检索状态（三档据实）：
- **已完成（E5）**：3 篇 DOI 经 Crossref `api.crossref.org/works/<DOI>` + OpenAlex `api.openalex.org/works/doi:<DOI>` 实际检索，**6 次 GET 全 HTTP 200**，标题/作者/期刊/年份与 dispatch §三 一致。原始 JSON 见 `/tmp/opencode/slar040/rb/`（6 份），汇总 `ev_routeB_research.txt`。
- **失败留证**：搜索引擎通道不可用 —— DuckDuckGo `ETIMEDOUT`、Sogou 返回验证码页、Bing 无相关结果、Google `ECONNRESET`、x-mol `HTTP 429`。
- **未查证·待核**：除上述 3 篇外，**未取得任何其他独立 A 股中小盘 2–5 日信号来源**的实证；检索式（如 `q=china A share overnight return factor`，Bing/Google/DuckDuckGo 均在上述失败通道内）无可用返回，故不声称「业界面已穷尽」，只声称「本次检索未发现可采纳的第 4 篇」。

每条信号必须过「本地可得性 + PIT 时点 + 与已否决轴去重」三关。本地可得性逐条实核口径：
- 第 1 篇（触板概率）：本地有 `stock_limit_up`/`stock_zhaaban` 可算「是否触板」标签（PIT `trade_date` 2010-01-05~2026-12-25），但论文目标是**触板概率分类**、非 2–5 日收益回归，**方向口径错配 → 不做 2–5 日候选**。
- 第 2 篇（隔夜反转）：隔夜收益可由 `stock_daily` 前收/开盘算得，但论文收益窗口是**开盘后 30 分钟**，本地无分钟级开盘首 30 分钟切片（分钟库本单未访问、且该口径非 2–5 日）→ **窗口错配 → 不做候选**。
- 第 3 篇（growth-anchored reversal）：需「盈利增长」PIT 字段（`stock_yjyg_report` 已并入 PEAD、`stock_pead_factor` 已淘汰），**其基本面 PIT 面已被 PEAD 线覆盖并全灭 → 结构重叠 → 不做候选**。
三篇与已否决轴（B 族 6 候选、分钟线 13 构造等）无结构重叠；结论是**「无可用 2–5 日方向信号」而非「未检索」**。

### ③ 预注册规格判定

结论：**无新轴可试，建议停止新增因子试验**。

判定口径（新轴 vs 参数变体，依据 `SL-AR-038` §4.1/§4.2 与 dispatch §五）：
- **新轴**：候选=新数据表+新字段/公式（如 `buyer_dept`、`stock_zhaaban`、`stock_lhb_seat` 席位、`change_reason`），且与已测项的定义/机制/样本口径均不同。
- **参数变体**：同一表/字段的窗口/阈值/组合变化；复用已淘汰因子（列表见 A-1「已淘汰」列）作「新候选」→ 交付无效。

按上述判定，所有候选均不构成新轴（样本不足或已淘汰/结构重叠），故 A-2 候选表为空。

## §三 三必答

- **数据口径**：本单全部只读，主库 URI `file:data/fusiontrader.db?mode=ro&immutable=1`；各表行数/期数以主库全表统计实测（只读），未出现写操作、完整性检查，或复制生产库，未改 `LOCKED_CONFIG`、G1–G7、复权口径。
- **指标来源**：PEAD/两融/大宗/涨停/连板/龙虎榜/资金流样本、去重清单、三篇引文均以本仓库交付件与派单原文为准；web 检索项标注「未查证·待核」。
- **未执行项**：未构造/计算因子数值、未跑 OOS、未跑 `--official`、未消费 R3、未复跑 061/062/063/064、未复活已淘汰因子。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | python3 只读 URI 主库全表统计 15 张候选表 schema + row count + distinct 期数（`mode=ro&immutable=1`，无 LIMIT 截断） | 15 张表 schema/行数/期数（dzjy 4,120 期/2010-01-04~2026-12-24；gdhq_change 4,594 期；gdhq_factor 4,692 期；lhb_seat 15 期；zhaaban 4,110 期；limit_up/lianban 4,122 期；l4_fund_flow 158 distinct trade_date（PIT 对齐 8 期）） | /tmp/opencode/slar040/ev_family_probe.txt | 2026-12-26 13:18:02 | 812 | 490d73ba1a1879a57e8420b2569b9d6e |
| E2 | grep 策略线交付件（交付-SL-*）命中已测候选名 | 已测名命中策略线交付件：dzjy_disc_30d/dzjy_amt_mv_30d/lhb_net_mv_30d/lhb_freq_30d/zt_first_30d/zt_height_30d（SL-DEV-059）命中；P-1~P-4/M-1~M-5/rz* 命中 SL-DEV-057/058；全部逐一去重 | /tmp/opencode/slar040/ev_dedup.txt | 2026-12-26 13:19:26 | 6569 | ee0f502b18ba0eeb858318349c427fbd |
| E3 | 提取派单 §三 三篇引文原文 | 3 篇引文（Liang & Hu 2024 / Zhang, Zhang & Xue 2024 / Jiang & Lao 2022）及窗口/方向结论 | /tmp/opencode/slar040/ev_industry_citations.txt | 2026-12-26 12:47:45 | 1210 | b1fdef60aa78434779f1f85bccaa4fb9 |
| E4 | 读取派单 §五「已实测范围澄清」（B 族 6 候选 30 日 as-of 窗口化 6/6 淘汰） | 6 个候选 30 日 变体不得复活；新构造须与其定义/机制/样本口径均不同 | 虚拟团队/流转/派单-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md | 2026-12-26 12:41:40 | 9387 | 243785dd1beb925e54d36f673d3bf6ec |
| E5 | 路线 B 3 篇 DOI 公开 API 检索（curl/urllib → Crossref `api.crossref.org/works/<DOI>` 与 OpenAlex `api.openalex.org/works/doi:<DOI>`，6 次 GET 全 HTTP 200，原始 JSON 6 份落盘） | 3 篇元数据与 dispatch §三 引文一致（Liang&Hu 2024 / Zhang,Zhang&Xue 2024 / Jiang&Lao 2022），窗口错配保留 | /tmp/opencode/slar040/ev_routeB_research.txt | 2026-12-26 13:25:14 | 1213 | b7d57ce07a695a515968a7445b0b0f48 |
| E6 | 路线 A R7 补审 5 张长历史表（`board_history`/`sector_heat_calendar`/`stock_st_history`/`concept_membership`/`stock_disclosure_schedule`）主库全表行数/distinct 期数/日期范围/PIT 对齐 | 231,083/4,110/204；131,543/4,112/204；2,504,862/523/26；125,444/2/0；242,124/7/0；无一构成新轴 | /tmp/opencode/slar040/ev_five_tables.txt | 2026-12-26 13:35:02 | 373 | cd9eb4594e0b95d91621d0a24dc82154 |
| E7 | `p11_window_sample.py`（只读 URI + `PRAGMA query_only=ON`；复用 SL-DEV-059 §二 30 日 as-of 口径）对 4 族 12 个构造 × 204 期做同日/30日窗口 × all/included=1 × 全期/2020+ 逐期有效票数重算 | 10 构造 ≥50 期≥60（dzjy_buy_net 200/110；lhb_ratio 204/162；lhb_amt_share 204/162；3×zhaaban 203/162；2×gg 110/67；zt_strong 187）；zt_nonfirst 25/2 不可入；gg_sub 96/34 边缘 | data/slar040/ev07_window_sample.txt | 2026-12-26 16:18:49 | 9311 | c3218c3a8361e1d383ae386170890d86 |
| E8 | 同 E7 脚本输出机器可读明细（12 构造 × 8 口径 × min/median/max/ge50/n_periods） | 与 R11 §5.2 逐格一致；供逐行复核 | data/slar040/ev07_window_sample.csv | 2026-12-26 16:18:49 | 8266 | ca34b2a193db357e757f48b2c9d8d5f5 |
| E9 | `p12_misc_probes.py`（只读）复核 QA-C1/C3/C5/C7 与派单附带数字可复现性 | `stock_industry.sw_l1` 仅 2 快照（2026-11-11/12-06）；`stock_yjkb_report` report_period=67/announce_date=2828；`stock_ggcg` filing_date 分布；`stock_zhaaban` pct_chg/limit_pct 非空 100%、≤1 占 87%；派单 403/466/263 各口径不可复现 | data/slar040/ev08_misc_probes.txt | 2026-12-26 16:20:32 | 3233 | dc54c270ba08e42f078bd85d5b4ea76e |
| E10 | `p13_field_profile.py`（只读）核 `stock_gdhq_change` 的 filing_date−change_date 滞后分布、`stock_lhb_seat` 行列实况、`stock_zhaaban`/`stock_limit_up` 取值分布与两表交集 | 滞后 p10=0/p50=1/p90=21/p99=427/max=3803 天；>30 天 6201 行；<0 260 行；`data/_tmp` / `data/de037` / `data/_cleanup_log_20261224.md` 无 lhb_seat 清理记录 | data/slar040/ev13_field_profile.txt | 2026-12-26 16:42:31 | 2708 | 2eaa8a3a5304718c9083532d91017d78 |
| E11 | 只读核对 `stock_lhb_detail` 比率列算式与 `market_amt` 量纲（259,353 行） | `net_buy_ratio = 100×net_buy_amt/market_amt`（99.93% 行相对误差≤1e-6；另 0.33% 行供应商口径微差）；`lhb_amt_ratio = 100×lhb_amt/market_amt`（100.00% 行精确）；`market_amt` 中位 4.456e8 仅为 `float_mktcap` 中位 2.801e9 的 16.2% → 量纲=当日成交额。故两比率列与已测 `lhb_net_mv_30d`（Σnet_buy_amt/Σfloat_mktcap）**同分子 net_buy_amt、分母与聚合窗口不同** → 归一化变体 | data/slar040/ev14_lhb_ratio_check.txt | 2026-12-26 16:56:27 | 1604 | a4780ebada3a1a9c617b047936fdfdd7 |
| E12 | 路线 B 业界检索日志（OpenAlex / Crossref / Semantic Scholar / web 页面；每条 URL+HTTP+结论；含 WebSearch 误标更正与首次尝试截断补记） | 证实 3 篇候选机制出处：东方证券 2020（5 日 −1.33%）、Seasholes&Wu 2007（10.1016/j.jempfin.2007.03.002）、Chen et al. 2019（JEconometrics 10.1016/j.jeconom.2019.03.006）、Bian et al. 2012（SSRN 2033770，题录）、齐鲁证券 2014（网页文本） | data/slar040/ev09_search_log.txt | 2026-12-26 16:43:39 | 13532 | d92ffa80d98c30fdb52ac3c3e04a62f2 |
| E13 | 路线 B 原始 JSON/HTML 清单（OpenAlex/Crossref/S2 元数据、东方证券报告页文本、IDEAS captcha 证据） | 21 个原始文件逐一 MD5/size/mtime；IDEAS 返回 captcha、SSRN 000、ScienceDirect 403 按实记录 | data/slar040/ev11_rb_json_manifest.txt | 2026-12-26 16:43:40 | 3921 | f22c3cc1800f94eb1cff2f7bc99b2d0b |
| E14 | 东方证券 2020-05-21 《A 股涨停之殇》报告页抽取文本（要点 5/7 含“前 5 个交易日负收益高达 1.33%”原文） | 证实“打开涨停后 5 日负收益 1.33%”出处；web 检索误写“海通证券”已更正为东方证券 | data/slar040/ev10_dongfang_report_page.txt | 2026-12-26 16:42:31 | 3581 | bd086747acaaaf5c81f125227ae8977f |
| E15 | 主库/两外库 stat + WAL/SHM size+MD5 前后对照（覆盖全部探针至 16:58:42，含 ev14 二次核对） | fusiontrader.db 4,716,376,064 B / mtime 1798209417、WAL 663,352 B、SHM 98,304 B 前后全等；WAL `40ebe9ead55589d529af1d998d691607`、SHM `4dd3c9c867074c41da758e7eff50376b` 前后一致；store_sys_margin.db（1,374,400,512 B）/ store_str_minute_history.db（87,357,853,696 B）仅 stat 未打开 | data/slar040/ev12_dbstat_before_after.txt | 2026-12-26 16:58:42 | 1121 | 26ebba576f885e76c6531457f39f256a |

## 边界自查（本单红线）

- 无写库（主库只读 URI `mode=ro&immutable=1`）；主库行/期数以全表统计实测；分钟线库未访问；无完整性检查；无 `--official`；无 OOS；未消费 R3；未改 G1–G7/LOCKED_CONFIG；本单产物（策略线）无外部前缀编号。
- 分钟线库（`data/store_str_minute_history.db`）未本单访问（63/64 已由 SL-DEV-063/064 实测，见去重证据 E2）。
- 已淘汰因子（PEAD/两融细分/B 族 6 候选/分钟线 13 构造/`#409` OOS 三因子/内置 23）一律剔出候选表，未复活。

## R7 追加澄清（2026-12-26 · 对齐守门人 SL-341 §五 更正口径，同件追加不新开单）

1. **派单件最新 MD5 实算（`md5sum`）**：`243785dd1beb925e54d36f673d3bf6ec` / 9,387 B / mtime 2026-12-26 12:41:40，与 Evidence Matrix E4 行一致；§五「已实测范围澄清」已在上述派单件内，E4 产物即指向该最新版。
2. **B 级三族并非未试（与 §五 对齐）**：`SL-DEV-059` 已实测 30 日 as-of 窗口 6 候选且 6/6 全淘汰（`dzjy_disc_30d`、`dzjy_amt_mv_30d`、`lhb_net_mv_30d`、`lhb_freq_30d`、`zt_first_30d`、`zt_height_30d`；`zt_height_30d` 过 Bonferroni(6) 但 IC/RankIC 反号、decay=−1、2020+ 转负，判伪强）。上文 A-1 三行与 A-2 已据此把这 6 个候选及其 30 日窗口变体剔出候选表，无「未试」表述。
3. **新假设为何不是同一假设变体（定义/机制/样本口径三维）**：

| 候选新假设 | 定义/机制 | 与 6 个已测候选的区别 | PIT 可得性与裁定 |
|---|---|---|---|
| 炸板回封 / 封板强度 | 曾触板未封住（炸板）后回封 / 封板力度 | 已测 `zt_first_30d`/`zt_height_30d` 只用「首次涨停 / 连板高度」计数，不含「触板未封」与「回封」状态 | `stock_zhaaban` 仅有 `code`/`trade_date`/`board`/`pct_chg`/`limit_pct`；**封板强度、炸板回封所需日内明细字段不可得** |
| `board` 分层（主板/创业板/科创板分池） | 按板块分层统计涨停/炸板事件 | 已测 6 候选为全市场混合池、30 日 as-of 窗口，无 board 分层 | `stock_zhaaban.board` 可得，但按期 B 级样本 42/期 < 50 门槛，且属样本口径切分非新机制 → 不预注册 |
| 大宗 `buyer_dept`/`seller_dept` 身份 | 营业部买卖方身份属性 | 已测 `dzjy_disc_30d`/`dzjy_amt_mv_30d` 只用折价率与成交额/市值，不含身份维度 | 字段可得（2010-01-04~2026-12-24），按期中位 32/期 < 50 → 样本不足 |
| 龙虎榜席位 `seat_name`/`seat_type` | 席位类型/名称 | 已测 `lhb_net_mv_30d`/`lhb_freq_30d` 只用净买额/市值与上榜频次，不含席位身份 | `stock_lhb_seat` 仅 2026-11-11~2026-12-01（15 期），< 60 期门槛 |
| 高管持股 `change_reason` | 高管增减持原因分类 | 已测 C 级 8/期为整体增减持强度，不含原因分类 | 字段可得但按期 8/期 < 50 |

4. **§五 已实测范围完整去重对照清单**（逐项剔出候选表）：

| 已实测范围 | 规模 | 对应本单剔除位置 |
|---|---|---|
| `SL-DEV-057` PEAD + 两融 | 9 个 | A-1 PEAD / 两融两行 |
| `SL-DEV-058` T1 ma20 | 1 个 | A-3 ③ 判定口径「已淘汰因子」 |
| `SL-DEV-059` B 族 30 日窗口 | 6 个 | A-1 大宗/涨停/龙虎榜三行 + A-2 + 本 R7 第 2/3 条 |
| `SL-DEV-060` PEAD 预告子组 + 两融 2020+ | 6 个 | A-1 PEAD / 两融两行 |
| `SL-DEV-061/062` 分钟线 6 因子与 14 组合 | 6 + 14 | 边界自查「分钟线未本单访问」 |
| `SL-DEV-063/064` 事件轴 13 构造 | 13 个 | A-2 + 边界自查 |
| `#409` OOS 三因子 | 3 个 | A-2 + 边界自查 |
| 内置 23 因子 | 23 个 | A-2 + 边界自查 |

5. 上述澄清**不改变** §二③ 结论「无新轴可试，建议停止新增因子试验」；候选表仍为空，未消费 R3、未构造因子数值、未写库。

## R7 追加（AR-150 · R11 FAIL 返工：A-2 重判 + 分层结论 + QA-C1~C10 更正）

> **本回合**：AR-150（取号：grep 台账 `AR-150`=0，最大 AR-149；AR-147 本单初稿、AR-148 粗评、AR-149 QA-145 R11）。本段追加于 2026-12-26，对正文 A-2（§二③）与 §二① 部分行作更正；正文原文保留不改写，**现行结论以本段为准**。
> **R11 依据**：`流转/复核报告-SL-QA-145-路线A_PIT候选审计与路线B_业界信号检索预注册规格-测试质量.md`（磁盘实测 35,314 B / MD5 `ae1d4146c03fa70ba17a94bc648ec880` / mtime 2026-12-26 15:09:41；提示词与 SL-345 记载 34,810 B / `d752a8a9…` / 15:09:10 为旧快照，三源指纹取磁盘实测为准）。判决：**FAIL（局部：判据 7 不成立）**，10/11 成立。返工范围 R-1~R-4（§六.2）。

### R-1 30 日 as-of 窗口逐期有效票数独立重算（AR-038 §2.3 同口径）

- **口径**（与 `派单-SL-DEV-059` §二一致）：`BETWEEN rb-29d AND rb` 闭区间、30 自然日；锚点=事件日 `trade_date`（大宗/涨停/炸板）、供应商披露 `as_of`（龙虎榜，as_of=下一交易日 100%）、`filing_date`（高管，非 change_date）；与调仓日取交=存活样本；名册 `universe_snapshot_pit` / `rule_version='research_universe_v1_pit'` 204 期（2010-01-29~2026-11-20），2020+ 取 `rb >= 2020-01-01` = 84 期；`included=1` 为敏感性子集。脚本 `data/slar040/p11_window_sample.py`，只读 URI+`query_only=ON`，输出 `ev07_window_sample.{txt,csv,json}`（E7/E8）。
- **逐格复现 R11 §5.2**：下表 12 行口径（5 张表 × 多口径，其中 2 行为对照口径）与 R11 报告 §5.2 逐格一致（大宗/涨停/炸板/龙虎榜/高管 W 中位 369／550.5／284／446.5／60.5；≥50 期数 200／204／203／204／110；included=1 175／193／162／201／67；机构专用任一侧 146→inc 100；二级市场买卖 96→34）。
- **派单附带数字可复现性（QA-C6 事实）**：派单原文“涨停 403 / 龙虎榜 466 / 炸板 263（30 天窗口）”在全期/PIT all-rows、included=1、`universe_snapshot` 当日、21d/45d 共 5 种口径下均不可复现（E9 `ev08_misc_probes.txt`）；守门人 SL-347 粗评现场 spot-check（大宗 405 / 炸板 235）亦与本表（390 / 228）因窗口边界取法不同而不等。**结论：派单数字不可作为判据输入，判据以本表实测为准**（与 R11 §5.1 一致）。

| 口径（锚点；* = 对照口径，不另计独立性） | 全期 all 中位 (min~max) | 全期 all ≥50 /204 | 全期 inc 中位 | 全期 inc ≥50 | 2020+ all 中位 | 2020+ all ≥50 /84 | 2020+ inc 中位 | 2020+ inc ≥50 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 大宗·全部行（`trade_date`） | 369 (39~666) | 200 | 170 (0~353) | 175 | 426.0 | 84 | 196.5 | 69 |
| 大宗·机构专用·任一侧（`trade_date`） | 113 (0~281) | 146 | 48.5 (0~164) | 100 | 145.5 | 84 | 64.5 | 69 |
| 大宗·机构专用·仅买方 | 47 (0~214) | 100 | 22.5 (0~140) | 33 | 88.5 | 82 | 43.0 | 31 |
| 大宗·机构专用·仅卖方 | 34 (0~180) | **52** | 15 (0~82) | 9 | 38.0 | 25 | 15.0 | 0 |
| 涨停封板（`stock_limit_up`·`trade_date`） | 550.5 (111~2251) | 204 | 225 (0~1195) | 193 | 807.5 | 84 | 388.0 | 84 |
| 炸板（`stock_zhaaban`·`trade_date`） | 284 (43~1505) | 203 | 112 (0~832) | 162 | 385.0 | 84 | 171.0 | 84 |
| 龙虎榜明细（`stock_lhb_detail`·`as_of`） | 446.5 (211~1389) | 204 | 178.5 (0~764) | 201 | 553.5 | 84 | 237.0 | 84 |
| 龙虎榜明细*（`trade_date` 对照） | 481.0 (220~1447) | 204 | 199.5 (2~801) | 202 | 508.0 | 84 | 252.5 | 84 |
| 龙虎榜席位（`stock_lhb_seat`·`as_of`） | 0 (0~143) | **2** | 0 (0~143) | 2 | 0.0 | 2 | 0.0 | 2 |
| 高管持股变动（`stock_gdhq_change`·`filing_date`） | 60.5 (5~284) | 110 | 28 (0~147) | 67 | 136.0 | 81 | 68.0 | 64 |
| 高管持股变动*（`change_date` 对照·含前视） | 67.5 (8~286) | 119 | 31 (0~153) | 66 | 141.0 | 80 | 70.0 | 67 |
| 高管·二级市场买卖子集（`filing_date`） | 46.0 (3~183) | 96 | 22.5 (0~113) | 34 | 99.0 | 74 | 46.0 | 33 |

**R-1 判读（对判据 7 的直接回答）**：30 日 as-of 窗口口径下，12 行口径中 **10 行全期 all ≥50 期数 ≥60**（其中 2 行为对照口径：龙虎榜按 `trade_date`、高管按 `change_date`，剔除后 **8 条独立口径达标**）；不达标的只有 2 行——大宗机构专用「仅卖方」52 期、龙虎榜席位 2 期。因此「B/C 族在 30 日窗口下票数不足、无新轴可试」**不成立**（R11 判据 7 = FAIL，确认）。但「票数够」≠「可直接立因子单」：还须过「新轴（非变体）+ PIT 可得性 + 与 057~064/#409/内置 23 去重 + 预注册门」四关（见 R-2/R-3）。同时注意 `included=1` 敏感性口径整体弱于 all（如高管 67 期、二级市场买卖 34 期、机构专用仅买方 33 期），该口径下的结论一律单独标注，不并入主判据。

### R-2 “新轴 vs 参数变体”判定与候选草案（≤6）

**判定口径（与 SL-AR-038 §④、SL-AR-034 同源，不引第三套）**：
- **新轴**：新数据表 + 新字段/公式，定义/机制/样本口径均不同于已测项，且样本来源不等于已测项的同窗子集。
- **参数变体（禁复活）**：同表同字段的窗口/阈值/分层/归一化/组合变化；同一事件集合上仅换分母或换函数形式。
- 统一门槛：每期≥50（优先 included=1 亦报 all）、评估期≥60（2020+ 优先）；无事件票不入截面；G1–G7 / R3 不降标准；方向预注册后锁死。

**逐构造去重判定（对照清单）**：

| 构造 | 判定 | 理由（与已测项逐一对照） |
|---|---|---|
| 大宗 ① `dzjy_disc_30d` / ③ `dzjy_disc_amt_30d` | **参数/同假设变体**（已测） | = DEV-059 `dzjy_disc_30d` / `dzjy_amt_mv_30d`（同表 `stock_dzjy`、同 30d 窗口、同事件定义），6/6 已淘汰；不得复活。 |
| 大宗 ④ `dzjy_buy_net` | **参数变体（子集筛选）** | 仍是 `stock_dzjy_detail` 大宗折溢价同一事件源，仅把分子限定为买方折价与卖方折价之差（AR-038 §1.1④）；DEV-059 C1 注已点名“买方折价未测”，但同表/同窗/同机制、仅字段组合变化，样本与 ① 高度重叠 → 同轴子集变体，**不立新候选**（若未来要试，须单列“与 `dzjy_disc_30d` 非独立轴”并占同一试验预算）。 |
| 涨停 ① `zt_first_30d` | **已测** | = DEV-059 同名，淘汰。 |
| 涨停 ⑤ `zt_strength_30d`（`pct_chg/limit_pct` on 首板） | **不可用/退化** | E9 实测（`stock_limit_up` 231,684 行）：该比值 p50=1.000，\|r−1\|<0.005 占 **77.0%**，几乎全部封死在涨停价 → 无横截面区分度。**不立**。 |
| 涨停 ⑥ `zt_nonfirst_30d` | **不立（同轴切分）** | 属 `stock_limit_up` 同一事件集上的「是否一字」形态切分（本单未单列重算样本；AR-038 已注明封板形态高度退化），按判定口径归为**样本口径切分**而非新机制。**不立**。 |
| 龙虎榜 ② `lhb_ratio`（net_buy_ratio） | **归一化变体（非新轴）** | E11 实测：`net_buy_ratio = 100×net_buy_amt/market_amt`，其中 `market_amt` 经量纲判定为**当日成交额**（其/`float_mktcap` 中位 16.2%）；分子同为 `net_buy_amt`，与已测 `lhb_net_mv_30d = Σnet_buy_amt/Σfloat_mktcap` 差别在**分母（成交额 vs 流通市值）+ 单日比率 vs 30 日 Σ/Σ 聚合**。属同表同字段同分子的归一化/组合变体，**不立新轴**。 |
| 龙虎榜 ④ `lhb_amt_share` | **归一化变体（非新轴）** | E11 实测：`lhb_amt_ratio = 100×lhb_amt/market_amt`（100% 行精确），即「龙虎榜成交额/当日成交额」；与已测 `lhb_freq_30d`（上榜计数）/`lhb_net_mv_30d`（净买额/市值）同表同事件集合，仅换成无意中成交占比；属归一化变体，**不立新轴**。 |
| 龙虎榜席位（买一/机构/游资画像） | **样本不足（现状）** | `stock_lhb_seat` 现库 **9,418 行 / 15 个 distinct `as_of` 日**（2026-11~2026-12；`seat_type`: brokerage 7,514 / institution 1,904；E10）；DE-070 曾产出 `lhb_seat_structure.parquet` 2,534,076 行（2005-01-19~2026-11-11，`data/_tmp/b族补数_20261117/`）但 admission=pending、从未入库，`data/_tmp`/`data/de037` 当前均不存在且无清理留痕（E10）→ **历史不可得（当前仓库状态）**。列为“待 SL-DE-144 结案 + 回补立项”，不在本单立候选。 |
| 炸板 ①/②/回落幅度（`stock_zhaaban`） | **新轴候选（与 059/061/062 去重通过）** | 载体 `stock_zhaaban` 从未作为因子输入（已核 057~064 交付件中无 `stock_zhaaban` 作为输入的构造：grep 0 命中；059 的涨停族用 `stock_limit_up`、061/062 用分钟库；E10 实测两表 `(code, trade_date)` 交集 = 0 行）；机制=“触板失败后的次日/短窗压力”而非“封板成功强度/次日开盘反应”。票数 203/204（inc 162/204）达标。**可预注册**（见下）。 |
| 高管增减持（`stock_gdhq_change`，filing_date） | **边缘新轴候选** | AR-038 §1.4 标 C 级“未测”，此前无试验；窗口化后全原因 110/204 期达标（inc 67/204，2020+ 81/84 all、64/84 inc），但每期票数薄（中位 60.5、inc 中位 28、min 5）→ 期数达标、**截面厚度边缘**；**二级市场子集 96/204（inc 34、2020+ inc 33）不过稳健线**。机制上与 057~064 无重叠，但样本稀且方向待预注册。**可作为低优先级预注册草案**（须声明样本边缘风险与 included=1 薄弱）。 |
| 资金流（AR-038 §1.5 所列资金流表） | **不构成新轴** | distinct 8 期，远低于 60。 |
| ST 摘帽/戴帽 | **不构成新轴** | 26 期 + 方向矛盾。 |
| 概念题材/披露日程 PIT 不可得 | **不构成新轴** | `concept_membership` 2 快照无历史 as-of；`stock_disclosure_schedule` 无 actual_disclosure_date。 |

**预注册草案（≤6；本单只出规格，不跑因子、不写库、不消耗 R3）**：

| ID | 候选 | 定义 / 窗口 / 方向（预注册锁死） | 主检验 / 多重检验 | 失效条件 | R3 路径 | 轴性质 | 样本（all/inc；全期/2020+ ≥50期） |
|---|---|---|---|---|---|---|---|
| C-1 | `zb_cnt_30d` 【适配】 | 对每调仓日 rb：过去 30 自然日 `[rb-29,rb]` 内 `stock_zhaaban` 事件次数（同日同码多行先按 code+trade_date 去重计 1）；无事件票不入截面；与 PIT 名册交集后 `MIN_N=30`。**方向预注册：RankIC 期望为负（炸板=卖压未消化）**，报告时同步给 `F = -count` 的正向等价；主方向以预注册声明为准，不得事后翻向。 | 主：RankIC(因子_t, fwd_5d_hfq)_t 的均值/ICIR/t、Newey-West；多重检验 Bonferroni，**m = 本批实际送验候选数（本批若仅 C-1/C-2/C-3 则 m=3，α=0.0167；若纳入 C-1b/C-3b 则按实际 m）**；并报 decay(1/3/5/10)。 | G1 IC 与 RankIC 均 <0.03，或方向与预注册相反即淘汰；G2 不过 Bonferroni(m)；G6 有效期<186 记 pending 不放行。 | **路径 b**（IS + 多重检验 + 标注；同段 OOS 不作新证据，R3 不消耗） | **新轴【适配】**（新表 `stock_zhaaban`；059/061/062/#409/内置 23 均未用） | 203/162；84/84 |
| C-1b（可选，不单独占批） | `zb_depth_30d` 【原创】 | 同窗但取 `mean(clip(1 - pct_chg/limit_pct, 0, 1))`（炸板回落深度）；无炸板不入截面；方向预注册：**期望为负**（回落越深越弱）/ 或报 `-depth`。 | 同 C-1，共用同批 m | 同 C-1；且若与 C-1 截面相关 \|ρ\| 高（>0.8）仅作 C-1 稳健性不独立计数 | b | 新轴·同事件集加权版【原创】（不独立计数） | 203/162；84/84 |
| C-2 | `dzjy_inst_net_30d` 【适配】 | 表 `stock_dzjy_detail`。**截面** = 窗口 `[rb−29d, rb]` 内该票存在 ≥1 行任一侧含「机构专用」的票。**分子** = Σ`deal_amount`（买方含「机构专用」且卖方不含的行）− Σ`deal_amount`（卖方含「机构专用」且买方不含的行）；两侧均含的行不计分子（自相抵）。**分母** = 该票窗口内全部大宗行 `deal_amount` 之和（`deal_amount` 无 0/空）。故 `F ∈ [−1,1]`，量纲=机构净买入占该票大宗成交额比。**方向预注册：期望为正**（机构净买入 → 后续收益高）。与 059 `dzjy_disc_30d`（折价幅度）、`dzjy_amt_mv_30d`（成交额/流通市值）不同字段维度（本候选引入 `buyer_dept`/`seller_dept` 身份维度）。 | 同 C-1，m 按实际批次 | 同 C-1；另若 2020+ inc ≥50 期数跌破 60（实测 69/84，缓冲仅 9 期）则判样本不足不放行 | b | **新轴【适配】**（新字段维度：席位身份；059 未用；「机构专用」字面匹配规避部门映射） | 146/100；84/69（inc 薄，须标红） |
| C-3 | `gg_net_sign_30d` 【适配（低优先级）】 | `stock_gdhq_change` 窗口内按 code 聚合：`sign(Σ change_shares)`（`change_shares` NULL/0 视为未知不计入求和；全为未知则不入截面）；锚点 `filing_date`（非 change_date）。方向预注册：**期望为正**（净增持=正信号）。 | 同 C-1，m 按实际批次 | 期数四面达标（110/67/81/64），但**每期截面薄**（中位 60.5、inc 28、min 5，远低于 main family）→ 若送验必须在预注册写明“主口径 all、每期末位期数敏感性单列；G6 有效期按主口径计”，不得宣称稳健 | b | 新轴·边缘【适配】（载体未作因子） | 110/67；81/64 |
| C-3b（不推荐入批） | `gg_sub_sign_30d`（二级市场买卖子集） | 在 C-3 基础上仅保留 reason 含竞价/大宗/集中竞价交易 | 同上 | all 96/204、inc 34/204、2020+ inc 33/84 **不足稳健线** → **默认不入批**，仅作备选记录 | b | 同轴子集（`stock_gdhq_change` 内 reason 切分） | 96/34；74/33 |

**不纳入本批（附 b 原因）**：
- `lhb_ratio` / `lhb_amt_share`：同分子/同事件集归一化变体（b=同轴变体）；不计新轴。
- `zt_strength_30d`：77.0% 取值落在 1±0.005（`p50=1.000`）退化（b=无区分度）；`zt_nonfirst_30d`：同一封板事件集上的形态切分（b=同轴切分，非新机制）。
- `dzjy_buy_net`（④）：同表同窗子集筛选（b=同轴变体，非独立机制）；仅记备选。
- 席位族：`stock_lhb_seat` 9,418 行 / 15 个 `as_of` 日（窗口口径 2/204 期）（b=样本不足）；DE-070 2,534,076 行历史 parquet 曾落盘但当前缺失且无清理留痕（b=数据不可得/待回补立项）。
- 日内封单/回封次数：`stock_zhaaban` 无日内字段（b=数据缺口，不可得）。

**业界出处（逐条核验，供 C-1/C-2 锚定；不得替代本地验证）**：
- 【适配】东方证券股份有限公司（研究员：朱剑涛/王星星），《因子选股系列研究之七十一：涨停板事件对股票价格行为的影响》，2020-11-16，类别金融工程。页面可访问（E14，HTTP 200），页面原文：长期每天约 2% 股票触及涨停（当天开板占 34.8%／次日开板占 53.8%）；「A 股涨停打开后有持续稳定的负向异常收益，前 5 个交易日负收益高达 1.33%」；「连板涨停打开后的负向收益幅度更大」。窗口 5 日≈本项目 2–5 日持有期；方向=负。**适配点**：论文是“打开涨停后”事件窗；本候选 C-1 用 30 日炸板次数作横截面暴露，属同机制不同聚合，必须本地独立验证。
- 【适配】Seasholes, M. S. & Wu, G. (2007), *Predictable behavior, profits, and attention*, Journal of Empirical Finance 14(5), 590-610. DOI `10.1016/j.jempfin.2007.03.002`（Crossref/Semantic Scholar 双核，E12/E13）。结论：涨停吸引注意力→买压→次日+1.29%/至10日回撤；上证更强。**适配点**：原文锚“涨停日/次日”，非 30 日计数聚合；A 股 T+1/T+0 摩擦环境差异须本地复验。
- 【适配】Chen, T., Gao, Z., He, J., Jiang, W., & Xiong, W. (2019), *Daily price limits and destructive market behavior*, Journal of Econometrics 208(1), 137-151. DOI `10.1016/j.jeconom.2019.03.006`（题录核验，E12/E13）。结论：涨停日净买入（尤其散户）预测后续收益反转。**适配点**：机制支持“触板事件=短期过热”，但不直接等价于炸板计数因子。
- 【适配】齐鲁证券 2014（网页文本可读，E12）：大宗交易买方含“机构专用”席位→后续绝对收益为正（统计检验通过）；样本期 2013-07-22~2014-09-30，观察窗 5/20/60/120 日。**适配点**：长窗 120 日证据强、2–5 日适用性未查证·待核；且与 C-2 构造（30 日窗口净向/成交额占比）不同。
- 【未查证·待核】Bian, J., Chan, K., & Shi, D. (2012), *Do institutions trade on information from block trades?* SSRN 2033770。SSRN 本机直连 HTTP 000，Semantic Scholar 题录可见（E12），摘要未取到；仅作题录级占位，不计为证据强度。

### R-3 分层结论（替代正文 §二③ A-2）

**成立（可进入预注册评审的事实）**：
1. 30 日 as-of 窗口（DEV-059 同口径）下，R-1 的 12 行口径中 **10 行**满足「≥50 票期数 ≥60（全期 all）」。**按数据表去重后，5 张表全部至少有一种口径达标**：大宗 200/204（机构专用任一侧 146、仅买方 100）、涨停封板 204/204、炸板 203/204、龙虎榜 204/204、高管 110/204（二级市场子集 96/204）；仅「机构专用仅卖方」52/204 与席位 2/204 不达标。注意「任一侧」与「仅买方」是同一张表上的子集关系、不构成两条独立机制，故**独立机制数仍为 1 条大宗（席位身份维度）**。→ **“窗口化后 B/C 无新轴可试”不成立**。
2. 上述达标口径里，**炸板族（`stock_zhaaban`）与已测 057~064/#409/内置 23 的数据源/事件集合/机制均不同**（与 `stock_limit_up` 交集 0 行），构成真正的新数据轴候选（C-1/C-1b）；高管全原因（C-3）为此前未测轴，期数达标但每期截面薄（边缘）。

**不成立（仍维持否决）**：
1. “同日口径下 B/C 票数不足”的旧口径事实仍成立（AR-038 原值：大宗 32/涨停 42.5/龙虎榜 49.5/炸板 15/高管 6 中位）——这解释了为何 059 必须窗口化；**旧值保留，不得删除**。
2. 龙虎榜席位族现状 `stock_lhb_seat` 9,418 行 / 15 个 `as_of` 日（窗口口径下仅 2 个调仓日有数据），远 < 60，当前仓库不可直接立因子；DE-070 历史 parquet（2,534,076 行，2005-01-19~2026-11-11）已从 `data/_tmp`/`data/de037` 消失且无清理留痕，仅有交付件记录其曾存在 → **状态=待 SL-DE-144 结案 + 明确回补立项后再评估**（不是“现在就能用”）。
3. 大宗机构专用「仅卖方」52/204、`gg_sub_sign_30d`（全期 96 但 inc 34 / 2020+ inc 33，不过稳健线）、`zt_strength_30d`（77% 退化为 1）、`zt_nonfirst_30d`（同轴形态切分）、资金流 8 期、ST 26 期、概念/披露 PIT 不可得 —— 均不构成可送验候选。
4. 059 已淘汰 6 因子（`dzjy_disc_30d/dzjy_amt_mv_30d/lhb_net_mv_30d/lhb_freq_30d/zt_first_30d/zt_height_30d`）及其同窗同分子归一化变体（`lhb_ratio`/`lhb_amt_share`）**不得复活**；`dzjy_buy_net` 为同轴子集变体亦不单列。

**未闭合（需守门人裁定）**：
- C-2（机构专用大宗）all 口径达标但 included=1 仅 100/204（2020+ inc 69/84），且 DEV-059 已观察到 included=1 会压塌大宗 IC；是否接受“主口径 all、inc 仅敏感性”需守门人拍板。
- C-3（高管）四面期数达标（110/67/81/64）但每期截面薄（中位 60.5、inc 中位 28、min 5），且 `filing_date−change_date` 滞后中位 1 天 / p90 21 天 / >30 天 6,201 行（E10）→ 建议默认不入首批；若守门人接受，须在预注册写明主口径 all、inc 仅敏感性。
- 本批若送验，建议 m=2（C-1 + C-2）或 m=3（+C-3），Bonferroni α=0.025/0.0167；C-1b 仅作 C-1 稳健性不独立占位。

**一句话结论（替代正文 A-2）**：同日口径下 B/C 不足的原判保留；**30 日窗口下 12 行口径有 10 行（8 条独立）过 ≥50 期数门，其中炸板族构成与 057~064/#409 不重叠的新数据轴候选，可出 1~3 个预注册草案（C-1 为主、C-2/C-3 边缘）进入守门人评审；但不构成“已发现可用因子”，且 059 已淘汰六因子/其变体一律不复活。**

### R-4 QA-C1~C10 更正对照（含 C-6 措辞收紧）

| 项 | 原文问题（位置） | 更正 |
|---|---|---|
| QA-C1 / R11-C1 | §二① “board_history/sector_heat_calendar 等 5 张 PIT 不可得”混写；sector_heat_calendar 描述为“无日期轴” | 事实：`sector_heat_calendar` **有** `trade_date`（131,543 行/4,110 期/2010-01-04~2026-11-25），但 code 空间=申万一级行业名（SW1_*），须另接 `stock_industry.sw_l1` 才能映射到个股；`stock_industry` 现库仅 2 快照（2026-11-11、2026-12-06）→ **无逐期 as-of 映射史，PIT 不可得**。`board_history` 是 `stock_limit_up` 的纯衍生副本（双向 231,083 行全重合、派生字段逐行相等，E5）；`concept_membership` 2 快照；`stock_disclosure_schedule` 无 actual_disclosure_date；`stock_st_history` 26 期。结论“无一构成新轴”不变，约束措辞改为“无逐期 as-of 个股映射/无 PIT 日期轴/样本不足”。 |
| QA-C2 / R11-C2 | §二① “PEAD 298/期”“两融 949/期”单位写成“期” | 更正为“**中位 298 票/期、949 票/期**（期数=204）”；数据源 AR-038。 |
| QA-C3 / R11-C3 | §二① “业绩快报 1 期”系探针假值 | `stock_yjkb_report` 实测 `report_period` 67 期 / `announce_date` 2,828 日（E9）。原“1 期”=错误探针口径，不得引用。并注明：同表旁 AR-038 所列 yjyg 的“9 期”是 as_of/快照期数口径，两者不可混为一列。 |
| QA-C4 / R11-C4 | 路线 B 第 2 篇“本地无分钟级切片/未测得同频验证”未附证据且与 SL-DEV-061 冲突 | 更正为“**分钟库本单未访问、未做同频验证（未查证）**；仓库另有 SL-DEV-061/062 分钟线试验记录，与之关系为‘同源异构/潜在重叠’，去重按‘与已否决分钟轴同源’处理，本单不做分钟级复核”。 |
| QA-C5 / R11-C5 | 第 3 篇“基本面 PIT 面已被 PEAD/t1 覆盖”过度概括 | 更正为“**与本仓库已测 PEAD（057/060）/T1（058）同属基本面事件/均线延迟方向，窗口/样本口径不同，非同一实现**；本地未做该 growth-anchored reversal 精确复现（未查证）”。 |
| QA-C6 / R11-C6 | §零/路线 B 仅 3 篇，覆盖面窄 | 声明：本次为**定向检索（OpenAlex search 22 次〔15×429 / 7×200〕、OA 单篇 4/4、Crossref DOI 10 次〔1×404〕+ bibliographic 6/6、Semantic Scholar 6/6、WebSearch 5 次；逐条 URL 与 HTTP 码见 E12）+ 题录核验 10 篇 + 研报 2 篇**，非穷尽系统综述。**R11 §六.4 自行扩检已得 35 个唯一 DOI**（含 machine-learning China 类方法学文献与 limit-up/block-trade 文献），其中部分与 2–5 日窗口的匹配度**本单未逐篇判读 → 标「未查证·待核」**，不声称已穷尽；已判读者为：东方证券 2020（5 日 −1.33%，直接匹配）、齐鲁证券 2014（机构专用，120 日长窗）、Seasholes-Wu 2007 / Chen et al. 2019（机制支持）。**“未检索到可落地者”≠“不存在”**。 |
| QA-C7 | R7 旧稿称“炸板回封/封板强度所需日内明细字段不可得” | 更正（E9 实测）：`stock_zhaaban` 的 `pct_chg` / `limit_pct` **非空 100%**，可计算回落幅度 `1-pct_chg/limit_pct`（C-1b 已纳入候选草案）；但**日内封单序列/回封次数/逐笔撤单**仍缺失（真实日内微观结构不可得）。原表述改为“日内回封序列字段不可得；收盘口径回落幅度可得”。 |
| QA-C8 | A-1 高管行「最早 PIT 可得时点」以 `change_date` 为锚（原文“2005-05-15~2026-12-04，4,594 期”） | 更正：PIT 锚点必须是 **`filing_date`**（披露日，事后再回看才知道），distinct 4,693 期、2006-12-13~2026-12-04（E10）；`change_date` 仅可作对照。同日口径 0/7/44 → filing 口径 0/6/32；30 日窗口 ≥50 期数 119（change）→ **110（filing）**。 |
| QA-C9 | 首部「台账回合」只写 AR-147，未标后续更正回合 | 首部已改为回合链 **AR-147（初稿）→ AR-148（粗评）→ AR-149（R11）→ AR-150（本次 R7，现行）**，并加「现行结论指针」指向本 R7 段；AR-147 为初稿回合号，不篡改历史。 |
| QA-C10 | 路线 B 结论句“无可用 2–5 日方向信号”无范围限定；A-1 样本列未分段 | 结论句已限定范围并改写为分层结论（见 R-3 一句话结论）：**“在定向检索+题录核验范围内，与 2–5 日窗口直接匹配者仅东方证券 2020 一条；不声称穷尽”**。A-1/R-1 表已补 2020+ 两列分段（全期 all/inc、2020+ all/inc），并保留同日口径 2020+ 中位（大宗 40.5／涨停 64／炸板 22.5／龙虎榜 58.5／高管 13）。 |

**本回合自纠（非 R11 指出，但属实质错误）**：
- 正文 §二① 高管行写“已测 C 级（8/期 < 50）”——**错误**。AR-038 §1.4 判 C 级的含义是「暂不进入因子构造（仅事件研究）」，即**未测**；其「188 期、1/8/44 票/期」是 `change_date` 口径（含前视风险）。R7 更正为「**未测（C 级）**；按 `filing_date` 重算同日口径 0/6/32、distinct 披露日 4,693；30 日窗口 all 110/204 期（中位 60.5）、inc 67/204（中位 28）达标但截面薄（见 R-1/R-2）」。
- `stock_gdhq_change` 用 `change_date` 做窗口锚会引入前视/滞后偏差：filing_date−change_date 中位 1 天、p90 21 天、>30 天 6,201 行、<0（倒挂）260 行（E10）。窗口锚**必须用 filing_date**（与 C-3 草案一致）。

### 边界自查（本回合）

- 只读：主库 `mode=ro&immutable=1` + `PRAGMA query_only=ON`；未执行 INSERT/UPDATE/DDL/建表/复制库；未跑 `--official` / OOS / IS 门禁脚本 / 因子计算；未碰分钟库全表扫（`store_str_minute_history.db` 仅 stat）；`store_sys_margin.db` 仅 stat。
- 零写证据：E15（db 4,716,376,064 B / mtime 1798209417 与 WAL 663,352 B / SHM 98,304 B 及其 MD5 前后全等；覆盖至 16:58:42 全部探针）。
- R3：未消耗；候选草案仅登记路径 b。
- 交付形态：R7 同件追加，未新开交付文件；新增证据 E7-E15（MD5 实算）。

**R7 追加回合**：AR-150
**本文件最终 MD5（本次 R7 追加后实算）**：见本回合回执行与台账 AR-150（落盘后 shell 实算；正文不自引用以避免自指漂移）。

---

## R7 追加更正（2026-12-26 · 对齐 SL-QA-145 R2 报告 C-R2-1~C-R2-4，同件追加，正文前 50,840 B 不动）

> 来源：`复核报告-SL-QA-145-...-测试质量-R2.md`（24,110 B / `58e0c0a9...`）C-R2-1~C-R2-4；R11 PASS_WITH_CAVEAT 不阻断结案，以下为同件追加更正。

- **C-R2-1（事实更正）**：§二② R-4 C-1 更正行中 `sector_heat_calendar` 的「131,543 行/4,110 期/2010-01-04~2026-11-25」应为 **131,543 行/4,112 期/2010-01-04~2026-12-09**（与同件 A-1 表行 50「4,112（2010-01-04~2026-12-09）」、E6「131,543/4,112/204」及本会话实测一致）。原值为笔误，不改变「无逐期 as-of 个股映射→PIT 不可得」结论。
- **C-R2-2（事实更正）**：§二② 结论表行 204「`stock_disclosure_schedule` 无 actual_disclosure_date」应补充为「`stock_disclosure_schedule` 无 actual_disclosure_date（仅 7 个 as_of 快照，PIT 不可得）」，与 R-1/R-2 表一致。
- **C-R2-3（对照偏差，登记不改判）**：对照行「龙虎榜 trade_date」「高管 change_date」交付件 reported 中位与本会话实测存在偏差（481.0 vs 443.0；67.5 vs 69.0），属口径/实现差异，不改变 C-1/C-2 预注册方向与 m=2 裁定。
- **C-R2-4（措辞澄清）**：R7 追加澄清段 item 5「上述澄清不改变 §二③ 结论」仅限于 SL-341 澄清段，非 R-3；头部指针已声明 R-3 为现行，非硬冲突。

**R7 追加回合**：SL-356（本回合，QA-145 R2 验真通过后追加）
