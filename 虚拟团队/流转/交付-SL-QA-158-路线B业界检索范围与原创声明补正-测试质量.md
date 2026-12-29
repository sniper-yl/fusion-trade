# 交付：SL-QA-158 · G-7 路线 B 业界检索范围与【原创】声明补正 · 测试/质量

> **单号**：SL-QA-158（#5084，策略线）｜**承接角色**：测试/质量（QA）｜**日期**：2026-12-29（第 2 次领票）
> **派单**：`虚拟团队/流转/派单-SL-QA-158-G7路线B业界检索范围与原创声明补正-策略线.md`
> **被补正对象**：SL-AR-040（#5058）路线 B「业界 A 股中小盘信号检索」口径（`交付-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md` §② 路线 B）
> **任务性质**：口径补正（事后），不重开 SL-AR-040 已结案结论｜**R11**：适用

## 〇、结论（一句话）

**取 C1 路径**：路线 B 检索范围已按「检索库 / 检索式与日期窗 / 纳入排除标准」三要素补足，并完成可复现的系统性检索（Crossref + OpenAlex 各 6 式，日期窗 2015-01-01～2026-12-31；去重 208 条 → 纳入 53 条；原引 3 篇 3/3 被召回）。**不建议走 C2【原创】声明**；最终是否采用本补正件口径由守门人裁定（派单 §四）。

## 一、目标与背景

- 外部监督轮次 14 §G-7（`监督结论-20261227-轮次14-外部监督者.md` 第 106 行）：「复核 SL-AR-040 路线 B 的业界检索范围；若未附检索范围，补【原创】声明。」
- 触发事实：`复核报告-SL-QA-145-路线A_PIT候选审计与路线B_业界信号检索预注册规格-测试质量.md` QA-C6（第 178 行）「仅核验派单给定 3 篇的题录，未做独立扩检」。
- 原路线 B 状态：只列 3 篇文献（Liang & Hu 2024；Zhang, Zhang & Xue 2024；Jiang & Lao 2022），DOI 经 Crossref/OpenAlex 实际取回（6 次 GET 200），但**未附检索式、日期窗、纳入/排除标准**——即「检索范围三要素」缺失。
- 本单边界：不重开 SL-AR-040 结论（#5058），只做口径补正。

## 二、检索范围三要素（C1）

### 2.1 检索库

| 库 | 端点 | 用法 |
|---|---|---|
| Crossref | `api.crossref.org/works`（`query.bibliographic`） | 6 条检索式，每式按相关度取前 20 条 |
| OpenAlex | `api.openalex.org/works`（`search`） | 同 6 条检索式，每式取前 20 条 |
| OpenAlex DOI 端点（核验用） | `api.openalex.org/works/doi:<DOI>` | 原引 3 篇与边界条目题录/摘要/机构国别核验 |

### 2.2 检索式与日期窗

- 日期窗：出版日期 **2015-01-01 至 2026-12-31**（Crossref：`from-pub-date:2015-01-01,until-pub-date:2026-12-31`；OpenAlex：`from_publication_date:2015-01-01,to_publication_date:2026-12-31`）。
- 6 条检索式（两库同式）：

| 编号 | 检索式 | 目标子域 |
|---|---|---|
| Q1 | `Chinese stock market short-term reversal` | 短期反转 |
| Q2 | `China A-share overnight return` | 隔夜/日内收益 |
| Q3 | `Chinese stock price limit predictability` | 涨跌停制度/触板预测 |
| Q4 | `China limit-up stock return` | 涨停/触板后收益 |
| Q5 | `Chinese small-cap stock returns` | 小盘/规模效应 |
| Q6 | `A-share intraday overnight return reversal` | 日内-隔夜反转 |

### 2.3 纳入/排除标准

**纳入（全部满足）**
- I1 市场：中国 A 股（沪深/创业板/科创板/北交所，全市场或中小盘样本）
- I2 主题：个股（或横截面组合）短期收益可预测性/交易信号（短期反转/动量、隔夜-日内收益、涨跌停/触板、规模/小盘效应、流动性/信息冲击/情绪等）
- I3 窗口：日频至周频（1–5 交易日）预测/持有期，或与 2–5 日持有期有明确交集
- I4 类型：期刊论文 / 会议论文 / 工作论文·预印本（标注）

**排除（任一命中即排除）**
- X1 非中国 A 股市场（题录级初筛）
- X2 非短周期收益预测主题（宏观/基本面/波动率/ESG/事件研究/崩盘风险/指数择时等）
- X3 高频/逐笔/纯算法方法论（LSTM/ML/GARCH 等）
- X4 重复版本（同文多版本，保留期刊版）
- X5 非论文类型（书章/报告等）

## 三、检索结果

- 原始取回：Crossref 6 式 × 20 = 120 条（6/6 HTTP 200，E2）；OpenAlex 6 式 × 20 = 120 条（6/6 HTTP 200，E1；匿名检索集群曾返回 429 限流，退避重试后全部成功，重试日志见 `openalex-retry.log`）。
- 去重合并：**208 条唯一记录**（按 DOI 去重）。
- 筛选：208 → **纳入 53 条** / 排除 155 条（X1 非 A 股 81；X2 非短周期收益预测主题 41；X3 方法论 21；X4 重复版本 3；X5 非论文 9）。逐条判定见 `_evidence/SL-QA-158/screening-208.csv`。
- 纳入清单（53 条）：

| # | DOI | 年份 | 题名 | 方向与窗口 | 与 2–5 日持有期关系 | 标记 |
|---|---|---|---|---|---|---|
| 1 | `10.5220/0006018200110014` | 2015 | Daily Equity Returns and Price Limit in China's Stock Market | 日频收益与涨跌停（价格限制）关系，中国 | 日频；直接相关 | 会议论文 |
| 2 | `10.1016/j.physa.2016.08.048` | 2016 | Post-hit dynamics of price limit hits in the Chinese stock markets | 涨跌停触板后收益/成交动态，中国 | 触板后 1–数日；直接相关 | 期刊 |
| 3 | `10.2991/febm-16.2016.36` | 2016 | The Study of the Momentum Effect and the Reversal Effect On the Chinese Stock Market--Based on the Data of Chinese A-Share Market | A 股动量与反转效应 | 日/周频；直接相关 | 会议论文 |
| 4 | `10.31203/aepa.2016.13.3.004` | 2016 | An Empirical Study on the Performance of Contrarian Strategy in Chinese Stock Market | 中国股市逆向（反转）策略 | 日/周频；直接相关 | 期刊 |
| 5 | `10.1016/j.econmod.2017.09.003` | 2017 | Profitability of reversal strategies: A modified version of the Carhart model in China | 反转策略盈利性（修正 Carhart，中国） | 周频；直接相关 | 期刊 |
| 6 | `10.1016/j.frl.2017.07.009` | 2017 | Idiosyncratic tail risk and expected stock returns: Evidence from the Chinese stock markets | 特质尾部风险与预期收益（中国横截面） | 日/月频；部分相关 | 期刊 |
| 7 | `10.1016/j.pacfin.2017.10.003` | 2017 | The high-volume return premium: Does it exist in the Chinese stock market? | 高成交量收益溢价（中国） | 日/周频；直接相关 | 期刊 |
| 8 | `10.1108/cfri-12-2016-0130` | 2017 | Does a unique “T+1 trading rule” in China incur return difference between daytime and overnight periods? | T+1 下日间/隔夜收益差（中国） | 日频隔夜；直接相关 | 期刊 |
| 9 | `10.2139/ssrn.2919772` | 2017 | Preventing Crashes: Enhanced Reversal Strategy in Chinese Stock Market | 增强反转策略（中国） | 日/周频；直接相关 | 预印本 |
| 10 | `10.2139/ssrn.3109548` | 2018 | Trend Factor and Cross Sectional Stock Return: Evidence from China | 趋势因子横截面收益（中国） | 日/周频；直接相关 | 预印本 |
| 11 | `10.1016/j.irfa.2019.101394` | 2019 | Overnight momentum, informational shocks, and late informed trading in China | 隔夜动量、信息冲击与知情交易（中国） | 日频隔夜；直接相关 | 期刊 |
| 12 | `10.1108/mf-04-2018-0140` | 2019 | Return reversal effect in Shanghai A share market | 上海 A 股收益反转效应 | 日/周频；直接相关 | 期刊 |
| 13 | `10.2139/ssrn.3468275` | 2019 | Two-side CVaRs and Cross-sectional Expected Stock Returns: Evidence from the Chinese Stock Market | 双侧 CVaR 与横截面预期收益（中国） | 月频；部分相关 | 预印本 |
| 14 | `10.2139/ssrn.3724761` | 2020 | Stock Return Asymmetry in China | 收益不对称性（中国横截面） | 日/月频；部分相关 | 预印本 |
| 15 | `10.1016/j.finmar.2020.100534` | 2020 | The overnight return puzzle and the “T+1” trading rule in Chinese stock markets | 隔夜收益之谜与 T+1 交易规则（中国） | 日频隔夜；直接相关 | 期刊 |
| 16 | `10.1145/3481127.3481132` | 2021 | An Aumann-Serrano Index Explanation of Short-Term Reversal: Evidence from China | Aumann-Serrano 指数解释短期反转（中国） | 日/周频；直接相关 | 会议论文 |
| 17 | `10.1016/j.frl.2022.103220` | 2022 | Is short-term reversal driven by liquidity provision in emerging markets? Evidence from China | 流动性供给驱动的短期反转（中国） | 日/周频；直接相关 | 期刊 |
| 18 | `10.1016/j.irfa.2022.102147` | 2022 | The five-factor asset pricing model, short-term reversal, and ownership structure – the case of China | 五因子模型、短期反转与股权结构（中国） | 日/周频；直接相关 | 期刊 |
| 19 | `10.1016/j.pacfin.2022.101920` | 2022 | Does short-term momentum exist in China? | 中国是否存在短期动量 | 日/周频；直接相关 | 期刊 |
| 20 | `10.1080/00036846.2022.2103080` | 2022 | Does a firm’s geographic feature matter for stock returns? Evidence from the Chinese A-share market | 上市公司地理特征与股票收益（中国 A 股） | 月频；部分相关 | 期刊 |
| 21 | `10.1080/13504851.2022.2115445` | 2022 | Identifying inconsistency in short-term reversal: evidence from the Chinese stock market | 短期反转的不一致性（中国） | 日/周频；直接相关 | 原引 3 篇之一 |
| 22 | `10.2139/ssrn.4019883` | 2022 | Price Limit and Stock Market Quality: Evidence from a Quasi-Natural Experiment in the Chinese Stock Market | 涨跌停制度与市场质量：准自然实验（中国） | 事件窗口数日；直接相关 | 预印本 |
| 23 | `10.2991/aebmr.k.220603.070` | 2022 | Research on Long-lasting Momentum Factor in Weekly Returns of the Chinese Stock Market | 周频收益的长期动量因子（中国） | 周频；直接相关 | 会议论文 |
| 24 | `10.3389/fenrg.2021.807881` | 2022 | Overnight-Intraday Mispricing of Chinese Energy Stocks: A View from Financial Anomalies | 中国能源股隔夜-日内错价 | 日频隔夜；行业限定 | 期刊 |
| 25 | `10.3390/jrfm15110534` | 2022 | The Asymmetric Overnight Return Anomaly in the Chinese Stock Market | 中国股市隔夜收益非对称异象 | 日频隔夜；直接相关 | 期刊 |
| 26 | `10.54691/bcpbm.v21i.1175` | 2022 | Gossip on Stock Return: Evidence from China | 传闻/八卦与股票收益（中国） | 日频；部分相关 | 会议论文 |
| 27 | `10.1016/j.jempfin.2023.01.001` | 2023 | Coreversal: The booms and busts of arbitrage activities in China | Coreversal：中国套利活动的共反转 | 日/周频；直接相关 | 期刊 |
| 28 | `10.1016/j.pacfin.2023.102026` | 2023 | Can convertible bond trading predict stock returns? Evidence from China | 可转债交易能否预测股票收益（中国） | 日/周频；直接相关 | 期刊 |
| 29 | `10.2139/ssrn.4617071` | 2023 | Stock Return Direction Forecasting Based on Good and Bad Information Spillover Networks: Evidence from China | 基于好坏信息溢出网络的收益方向预测（中国） | 日频方向预测；直接相关 | 预印本 |
| 30 | `10.2139/ssrn.4657204` | 2023 | Do Short Sales Reduce Post-Shock Anomalies in Stock Price? Evidence from the Chinese Stock Market | 卖空是否削弱冲击后异象（中国） | 日/周频；直接相关 | 预印本 |
| 31 | `10.47260/jafb/1365` | 2023 | Research on Small-Cap Value Rotation Investment Strategy Based on "Size Effect" - Evidence from the Chinese Stock Market | 小盘价值轮动投资策略（规模效应，中国） | 日/周频；直接相关 | 期刊 |
| 32 | `10.1002/for.3197` | 2024 | Stock Price Limit and Its Predictability in the Chinese Stock Market | 涨跌停触板概率预测（中国） | 触板概率，非收益方向 | 原引 3 篇之一 |
| 33 | `10.1002/ise3.86` | 2024 | Factor timing in the Chinese stock market | 中国股市因子择时 | 因子择时；相邻 | 期刊 |
| 34 | `10.1016/j.iref.2024.103653` | 2024 | Only strong short-term contrarian effect exists in Chinese stock market: The role of the T+1 trading mechanism | 中国仅存在强短期反转：T+1 机制作用 | 日/周频；直接相关 | 期刊 |
| 35 | `10.1016/j.jedc.2024.104997` | 2024 | The nexus of overnight trend and asset prices in China | 隔夜趋势与资产价格（中国） | 日频隔夜；直接相关 | 期刊 |
| 36 | `10.1016/j.pacfin.2023.102219` | 2024 | The asymmetric effect of information shock on overnight and intraday expected returns: Evidence from Chinese A-share stock market | 信息冲击对隔夜/日内预期收益的非对称影响（中国 A 股） | 日频隔夜；直接相关 | 期刊 |
| 37 | `10.1016/j.pacfin.2024.102391` | 2024 | Return seasonalities in the Chinese stock market | 中国股市收益季节性 | 日/周频；直接相关 | 期刊 |
| 38 | `10.1080/00036846.2024.2387365` | 2024 | Overnight return reversal in the Chinese stock market | 中国股市隔夜收益反转 | 日频隔夜；直接相关 | 原引 3 篇之一 |
| 39 | `10.1111/acfi.13354` | 2024 | Dissecting the lottery‐like anomaly: Evidence from China | 中国彩票型股票异象 | 日/周频；直接相关 | 期刊 |
| 40 | `10.2139/ssrn.5076567` | 2024 | Prospect Theory and Return Predictability: Evidence from the Chinese Stock Market | 前景理论与收益可预测性（中国） | 日/周频；直接相关 | 预印本 |
| 41 | `10.2139/ssrn.5067839` | 2025 | Price Limit Expansion and Stock Price Divergence: Evidence from Growth Enterprise Market of Shenzhen Stock Exchange | 涨跌幅扩板与股价分化（创业板） | 事件窗口数日；直接相关 | 预印本 |
| 42 | `10.2139/ssrn.5098817` | 2025 | Short-Term Anchoring Effects on Stock Returns: Empirical Evidence from the China Market | 短期锚定效应与股票收益（中国） | 日/周频；直接相关 | 预印本 |
| 43 | `10.2139/ssrn.5116084` | 2025 | Price Limit Expansion and Stock Market Quality: Evidence from Growth Enterprise Market of Shenzhen Stock Exchange | 涨跌幅扩板与市场质量（创业板） | 事件窗口数日；直接相关 | 预印本 |
| 44 | `10.2139/ssrn.5417347` | 2025 | On Cross-Stock Predictability of Peer Return Gaps in China | 同业收益缺口的跨股票可预测性（中国） | 日/周频；直接相关 | 预印本 |
| 45 | `10.54254/2754-1169/2025.23263` | 2025 | Behavioral Finance Perspective on the Size Effect in China's Stock Market | 行为金融视角下的规模效应（中国） | 日/周频；直接相关 | 期刊 |
| 46 | `10.54254/2754-1169/2025.bj24836` | 2025 | The Comparison on the Momentum Effect and Reversal Effect in China’s Stock Market—An Empirical Research Based on Whether the Industry Is Cyclical | 中国股市动量与反转效应比较 | 日/周频；直接相关 | 期刊 |
| 47 | `10.1080/13504851.2026.2613078` | 2026 | Upper price limit, lottery preference, and cross-section of stock returns: evidence from the Chinese stock market | 涨停、彩票偏好与收益横截面（中国） | 日/周频；直接相关 | 期刊 |
| 48 | `10.1080/1540496x.2026.2777597` | 2026 | Left-Tail Risk and Individual Stock Expected Cross-Sectional Returns: Evidence from China | 左尾风险与个股横截面预期收益（中国） | 月频；部分相关 | 期刊 |
| 49 | `10.2139/ssrn.6199399` | 2026 | Overnight Returns, Trading Constraints, and Future Stock Returns: Evidence from the Chinese A-Share Market | 隔夜收益、交易约束与未来股票收益（中国 A 股） | 日频隔夜；直接相关 | 预印本 |
| 50 | `10.2139/ssrn.6872158` | 2026 | Short-term Reversal in Chinese A-Shares: Statistical Predictability, Economic Tradability, and Multiple Testing | 中国 A 股短期反转：统计可预测性、经济可交易性与多重检验 | 日/周频；直接相关 | 预印本 |
| 51 | `10.2139/ssrn.6924639` | 2026 | When Manager-Revealed Anchors Break: Deep Price Breaches of Completed Repurchase Prices and the Returns of Chinese Small-Cap Stocks | 回购价深度跌破与中小盘收益（中国） | 日/周频；直接相关 | 预印本 |
| 52 | `10.2139/ssrn.7439067` | 2026 | Queueing for a lottery: limit-up gaming, retail coordination, and the registration-based listing reform in China | 排队打板：涨停博弈与散户协同（中国） | 日频；直接相关 | 预印本 |
| 53 | `10.71113/jmss.v3i1.596` | 2026 | Market Effects of Price Limits in the Chinese Stock Market: Evidence from the Shanghai, Shenzhen, and Beijing Stock Exchanges | 涨跌停制度市场效应（沪/深/北交所） | 事件窗口数日；直接相关 | 期刊 |

- **局限（据实）**：
  1. 每库每式只取前 20 条（按相关度排序），未做全量分页（OpenAlex 各式 count 814–168,674；Crossref total-results 130,008–1,634,437）——属「有限深度系统检索」，非全库穷举。
  2. 仅英文题录；中文期刊未覆盖。
  3. 摘要级筛选基于 Crossref/OpenAlex 题录与摘要（部分预印本无摘要，按题录初筛并在筛选表 note 标注）。
  4. OpenAlex 检索集群在本单执行时段匿名限流（429），已退避重试成功；原始响应全部留存，结果可复现。

## 四、与原引 3 篇的关系（E5）

| 原引 | DOI | 是否被本检索召回 | 来源检索式 |
|---|---|---|---|
| #1 Liang & Hu (2024) | `10.1002/for.3197` | 是 | CR:Q3；OA:Q3、Q4 |
| #2 Zhang, Zhang & Xue (2024) | `10.1080/00036846.2024.2387365` | 是 | CR:Q6 |
| #3 Jiang & Lao (2022) | `10.1080/13504851.2022.2115445` | 是 | CR:Q1；OA:Q1 |

- 3/3 被召回 → 原引 3 篇属本检索协议下的真子集；原 3 篇更接近「便利样本」，不是系统性检索的结果。
- 纳入 53 条 = 原引 3 篇 + 新增 50 条（覆盖日/周频短期反转、隔夜-日内、涨跌停/触板、小盘/规模等子域）。

## 五、【原创】声明裁定建议（C2）

- **建议不标【原创】**：路线 B 并非「未做检索、工程自研口径」——原 3 篇 DOI 有真实取回记录，本补正件又完成 12 式（两库各 6 式）系统性检索并留存原始 JSON 与筛选表。
- 补正后路线 B 口径建议写为：「已做有限深度系统性检索（协议与结果见本件与 `_evidence/SL-QA-158/`）；纳入 53 篇；原引 3 篇保留」。
- 若守门人裁定不采用本检索范围、维持原 3 篇便利样本口径，则按 C2 在路线 B 规格中写明「未做系统性检索，属工程自研口径」并标注【原创】——**最终裁定归守门人（策略线）**（派单 §四）。

## 六、边界与声明

- 未重开 SL-AR-040 已结案结论（#5058）；未改 `data/`、未写生产库、未改任何现役源码；未跑回测/OOS。
- 证据：`虚拟团队/流转/_evidence/SL-QA-158/`（21 个文件：两库检索原始 JSON 12 份 + DOI 元数据 2 份 + 合并题录 + 筛选表 + 纳入清单 + 召回核验 + 重试日志）。
- **数据口径声明**：本单只读，未写库、未改 data/、未复制生产库。
- **指标来源声明**：检索证据来自 Crossref / OpenAlex API 原始 JSON（见 `虚拟团队/流转/_evidence/SL-QA-158/`）。
- **未成交·未执行记录声明**：未执行任何交易、未跑回测/OOS、未消耗 R3。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | Crossref / OpenAlex API 检索与本地落盘 | E5-cited3-check.txt | 虚拟团队/流转/_evidence/SL-QA-158/E5-cited3-check.txt | 1798515061 | 683 | 03102213bbb6f9207bea5bc9e9d30dcb |
| E2 | Crossref / OpenAlex API 检索与本地落盘 | crossref-Q1.json | 虚拟团队/流转/_evidence/SL-QA-158/crossref-Q1.json | 1798515061 | 11362 | e1094d9f6293e9415f033d3a623d194e |
| E3 | Crossref / OpenAlex API 检索与本地落盘 | crossref-Q2.json | 虚拟团队/流转/_evidence/SL-QA-158/crossref-Q2.json | 1798515061 | 11432 | f4c6b35c48f054bcd00b001aec66ddf1 |
| E4 | Crossref / OpenAlex API 检索与本地落盘 | crossref-Q3.json | 虚拟团队/流转/_evidence/SL-QA-158/crossref-Q3.json | 1798515061 | 10307 | 552adff5eb168f863b5e9f56f1e02b33 |
| E5 | Crossref / OpenAlex API 检索与本地落盘 | crossref-Q4.json | 虚拟团队/流转/_evidence/SL-QA-158/crossref-Q4.json | 1798515061 | 10494 | d1f37b801a82d192baa734c544845bed |
| E6 | Crossref / OpenAlex API 检索与本地落盘 | crossref-Q5.json | 虚拟团队/流转/_evidence/SL-QA-158/crossref-Q5.json | 1798515061 | 10438 | d5c25c95ebab41fdc4930743daa39c32 |
| E7 | Crossref / OpenAlex API 检索与本地落盘 | crossref-Q6.json | 虚拟团队/流转/_evidence/SL-QA-158/crossref-Q6.json | 1798515061 | 12496 | 11597d42471741af1c02cd917145e8ae |
| E8 | Crossref / OpenAlex API 检索与本地落盘 | crossref-doi-metadata.json | 虚拟团队/流转/_evidence/SL-QA-158/crossref-doi-metadata.json | 1798515061 | 102152 | 41cf1c2b95e55b06b856b5aa67fa077a |
| E9 | Crossref / OpenAlex API 检索与本地落盘 | crossref-search-summary.json | 虚拟团队/流转/_evidence/SL-QA-158/crossref-search-summary.json | 1798515061 | 1452 | dddef949de70a33e14f02df187e49be0 |
| E10 | Crossref / OpenAlex API 检索与本地落盘 | included-studies.json | 虚拟团队/流转/_evidence/SL-QA-158/included-studies.json | 1798515061 | 18566 | fd5313e80f9f1a547fd73c01a102e83b |
| E11 | Crossref / OpenAlex API 检索与本地落盘 | openalex-Q1.json | 虚拟团队/流转/_evidence/SL-QA-158/openalex-Q1.json | 1798515061 | 334645 | f9887ce58d91340aebf33f2fea6de9d5 |
| E12 | Crossref / OpenAlex API 检索与本地落盘 | openalex-Q2.json | 虚拟团队/流转/_evidence/SL-QA-158/openalex-Q2.json | 1798515061 | 367587 | 693cf12288ad969ce6380f2f20663cf2 |
| E13 | Crossref / OpenAlex API 检索与本地落盘 | openalex-Q3.json | 虚拟团队/流转/_evidence/SL-QA-158/openalex-Q3.json | 1798515061 | 366789 | cf188491e442cd55acb65b4f9a096caf |
| E14 | Crossref / OpenAlex API 检索与本地落盘 | openalex-Q4.json | 虚拟团队/流转/_evidence/SL-QA-158/openalex-Q4.json | 1798515061 | 367270 | e57e7842d6ee500cb6fd76e769398a6c |
| E15 | Crossref / OpenAlex API 检索与本地落盘 | openalex-Q5.json | 虚拟团队/流转/_evidence/SL-QA-158/openalex-Q5.json | 1798515061 | 332522 | 8470060cc586948766da05276ee9bd0e |
| E16 | Crossref / OpenAlex API 检索与本地落盘 | openalex-Q6.json | 虚拟团队/流转/_evidence/SL-QA-158/openalex-Q6.json | 1798515061 | 370334 | d28c96a0c50b037205a9349c57326116 |
| E17 | Crossref / OpenAlex API 检索与本地落盘 | openalex-doi-metadata.json | 虚拟团队/流转/_evidence/SL-QA-158/openalex-doi-metadata.json | 1798515061 | 10596 | 9502877112b2fe93f227054d6537e526 |
| E18 | Crossref / OpenAlex API 检索与本地落盘 | openalex-retry.log | 虚拟团队/流转/_evidence/SL-QA-158/openalex-retry.log | 1798515061 | 1959 | 54e81c62d50cc193699687d9a8811ff4 |
| E19 | Crossref / OpenAlex API 检索与本地落盘 | openalex-search-summary.json | 虚拟团队/流转/_evidence/SL-QA-158/openalex-search-summary.json | 1798515061 | 1399 | cc83eb6c0638fdfe427333c49c3edad4 |
| E20 | Crossref / OpenAlex API 检索与本地落盘 | pooled-records.json | 虚拟团队/流转/_evidence/SL-QA-158/pooled-records.json | 1798515061 | 49683 | 71a29086daca80bf1b0ac8b547110dca |
| E21 | Crossref / OpenAlex API 检索与本地落盘 | screening-208.csv | 虚拟团队/流转/_evidence/SL-QA-158/screening-208.csv | 1798515061 | 37745 | a74d57fad0ca7b7fc199ef7253477899 |
