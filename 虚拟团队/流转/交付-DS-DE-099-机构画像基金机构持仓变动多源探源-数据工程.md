# 交付：DS-DE-099 · 机构画像-基金/机构持仓变动（DA-BASE-11 / DATA-038）多源探源（数据工程·只读）

> **单号**：DS-DE-099（系统线数据工程段）
> **承接角色**：数据工程（真独立会话，非子代理，不起子代理、不代写复核）
> **交付时间**：2026-11-19 15:2x
> **台账回合**：DE-109（派单指定取号；落盘前 `grep -c "^## 回合 DE-109"`=0，DE 段实查最大 DE-104，本号未撞）
> **对应索引**：#268
> **状态**：✅ **已交付·三问事实结论齐备（有源可取 / as-of 可构造 / 双源对拍一致）**
> **裁定提示**：本单只出**事实 + 建议 + 证据链**，**不判"是否入库/准入/放弃"**——归架构+守门人+用户（派单 §六）。

---

## 〇、三必答字段

| 字段 | 内容 |
|---|---|
| **数据口径** | 本单为**事实型探源**（非指标非交易）。目标＝DA-BASE-11「基金/机构持仓变动」所需两类信息：① 基金/机构持仓截面（谁、持多少、占多少）；② 持仓变动（较上期增减）。逐源记录「免费度/门槛、覆盖期、行数、字段、as-of 时点结构、命名稳定性」。**未灌库、未改 registry、未升 admission、未判 gate**（只读探源，派单 §六）。 |
| **指标来源** | 全部实测抓取，原始响应落盘 `data/de099/`：① akshare 1.18.97 东财封装 `stock_report_fund_hold`/`fund_portfolio_hold_em`/`fund_portfolio_change_em`；② akshare 东财 F10 `stock_circulate_stock_holder`；③ akshare 同花顺封装 `stock_institute_hold`；④ MCP neodata `fund_portfolio`（腾讯金融科技 NeoData 官方结构化）；⑤ CNINFO 官方 `hisAnnouncement/query`（`announcementTime`→真实公告日）。来源均标注 as-of＝2026-11-19。 |
| **未成交记录** | ① 本单只读，**不写库/不改 registry**，无入库动作；② 同花顺机构持股明细 `stock_institute_hold_detail` 各季度格式均 0 行（如实登记，非数据不存在）；③ `stock_report_fund_hold_detail` 调用返回 NoneType 错（如实登记）；④ 东财 F10 emweb 直连返回非 JSON（风控/页面，未走通）；⑤ 付费源（Tushare/Wind 等）未实调，本环境无 token，如实登记门槛而非谎称不可用。 |

---

## 一、核心结论（先说结果）

**一句话**：DA-BASE-11 不是"无源"——**至少 4 类公开源实测可取，且 as-of 可构造、双源对拍一致**；真正的坑只有一个：基金持股截面源（akshare/东财）**只带报告期、不带公告日**，必须接 CNINFO 真实公告日才能满足 L23 前视红线。

| 维度 | 实测结论 |
|---|---|
| **① 是否有源可取** | ✅ **有，且 ≥2 类**。A 股基金重仓截面（akshare `stock_report_fund_hold` 3369 行/2024Q3，历史覆盖到 2003）、基金视角重仓+变动（`fund_portfolio_hold_em`/`fund_portfolio_change_em`）、十大流通股东（`stock_circulate_stock_holder` 910 行）、机构持股汇总（同花顺 `stock_institute_hold` 605 行）、MCP 官方结构化（`fund_portfolio`）、CNINFO 官方公告日。 |
| **② as-of 能否满足** | ✅ **能**。两条路径：(a) 十大流通股东/MCP `fund_portfolio` **原生双时点**（截止日期+公告日期 / report_date+info_publish_date），无前视；(b) 基金持股截面源只有报告期，须按「报告期→CNINFO announcementTime」映射补公告日（已实测：600519 2024Q3→2024-10-26）。 |
| **③ 加工型能否双源** | ✅ **能**。MCP vs akshare 对拍：110011.OF 2024Q4 重仓股占净值比逐条一致（五粮液 9.45/阿里 8.73/洋河 7.66/腾讯 9.77/茅台 8.9），差异 0。 |
| **④ 可否落地** | 事实层面**可落地**（多源+as-of 可构造+双源一致）。是否入库/双源口径/加工型定级，归架构+守门人另单裁定，本单只出事实。 |

---

## 二、业界参考与本项目处置（派单必填栏回填）

| 项 | 内容 |
|---|---|
| **【照搬】** | 基金定期报告十大重仓股 / 机构持股明细（基金、社保、QFII、保险）；业界通用东财 `stock_fund_hold_em`、基金定期报告披露、交易所/基金公司公告。本项目实测对应 akshare 封装 + MCP 官方结构化 + CNINFO 原文。 |
| **【适配】** | ① 逐个实测可用源，记录行/列/覆盖期；② 披露型数据按**报告期+公告日**双时点，as-of 取公告披露日（L23 前视红线，禁按报告期回填）；③ 加工型衍生指标（持仓变动/集中度）须双源或标派生估算（PM-088/AD-023）；④ 与相邻 DataID 逐一比对防重复。 |
| **【不采纳】** | 把股东户数/增减持/北向/龙虎榜席位当机构持仓（不同物）；无 as-of 的快照冒充历史序列；基金持股截面源只有报告期就当"无前视"用（必须接公告日）。 |

---

## 三、各源实测明细（≥2 类公开源 + as-of 取证，可复跑）

> 所有原始响应/字段/覆盖落盘 `data/de099/`。as-of＝2026-11-19。通道＝akshare 1.18.97（本环境解释器全路径）+ MCP neodata + CNINFO 直连（代理 127.0.0.1:30885）。

### 3.1 源 A · akshare `stock_report_fund_hold`（东财封装·股票视角基金持股截面）★核心

| 项 | 实测 |
|---|---|
| 门槛 | 免费·无 token |
| 覆盖 | 全市场截面；20240930=3369 行；历史 20031231=592 / 20050630=1213 / 20101231=1678 / 20150630=2729 |
| 字段 | `序号/股票代码/股票简称/持有基金家数/持股总数/持股市值/持股变化/持股变动数值/持股变动比例` |
| as-of | ⚠️ **仅报告期（季度隐含），无公告日列** → 须外部接 CNINFO 构造 as-of |
| 证据 | `probe_b_stockview.json`、`probe_c_coverage.json`、`probe_j_asof_construct.json` |

### 3.2 源 B · akshare `fund_portfolio_hold_em` / `fund_portfolio_change_em`（基金视角重仓股/变动）

| 项 | 实测 |
|---|---|
| 门槛 | 免费·无 token |
| 覆盖 | 单基金×年；005827 2024 重仓 125 行、累计买入变动 40 行 |
| 字段 | 重仓：`序号/股票代码/股票名称/占净值比例/持股数/持仓市值/季度`；变动：`+本期累计买入金额/占期初基金资产净值比例` |
| as-of | ⚠️ 仅季度字段，无公告日 |
| 证据 | `probe_a_out.json` |

### 3.3 源 C · akshare `stock_circulate_stock_holder`（东财 F10 十大流通股东）

| 项 | 实测 |
|---|---|
| 门槛 | 免费·无 token |
| 覆盖 | 600000 样本 910 行、27 个报告期、2019-08-24~2026-10-31 |
| 字段 | `截止日期/公告日期/编号/股东名称/持股数量/占流通股比例/股本性质` |
| as-of | ✅ **原生双时点（截止日期+公告日期），无须外部接即无前视** |
| 证据 | `probe_h_circulate.json`、`probe_j_asof_construct.json` |

### 3.4 源 D · akshare `stock_institute_hold`（同花顺机构持股汇总）

| 项 | 实测 |
|---|---|
| 门槛 | 免费·无 token |
| 覆盖 | 605 行单期截面 |
| 字段 | `证券代码/证券简称/机构数/机构数变化/持股比例/持股比例增幅/占流通股比例/占流通股比例增幅` |
| as-of | ⚠️ 无日期列，仅当前快照 |
| 证据 | `probe_e_institution.json` |

### 3.5 源 E · MCP neodata `fund_portfolio`（腾讯金融科技 NeoData 官方结构化）★最优

| 项 | 实测 |
|---|---|
| 门槛 | MCP 连接器（本会话已连） |
| 覆盖 | 报告期区间查询实测通过（20240331~20241231）；110011.OF/000001.OF 各 5 重仓股样本 |
| 字段 | `stock_code/stock_name/shares_holding/shares_change/market_value/ratio_in_net_value/ratio_in_stock_market_value/sw1_industry_name/report_date/info_publish_date` |
| as-of | ✅ **原生双时点（report_date+info_publish_date）+ shares_change 变动字段** |
| 对拍 | 与 akshare `fund_portfolio_hold_em` 110011.OF 2024Q4 占净值比**逐条一致**（五粮液 9.45/阿里 8.73/洋河 7.66/腾讯 9.77/茅台 8.9），差异 0 |
| 证据 | MCP 实调原始响应（本报告 §三.5 引）+ `probe_k_pair_akshare.json` |

### 3.6 源 F · CNINFO 官方定期报告公告日（`hisAnnouncement/query` announcementTime）

| 项 | 实测 |
|---|---|
| 门槛 | 免费·官方一手 |
| 覆盖 | 600519 2024Q3 命中 1 条；历史年份可翻页（DS-DE-094 已证 2014~2018 可取） |
| 字段 | `secCode/announcementTitle/announcementTime(Unix ms)` |
| as-of | ✅ **真实公告日（AR-009 口径）**，如 600519 2024Q3→2024-10-26 |
| 证据 | `probe_d2_cninfo_stock.json`、`probe_j_asof_construct.json` |

### 3.7 失败/缺口如实登记（G4/T5 改口纪律）

| 项 | 现象 | 证据 |
|---|---|---|
| `stock_institute_hold_detail` | quarter 20201/202011/20203/202403 均 0 行 | `probe_f_inst_detail.json` |
| `stock_report_fund_hold_detail` | TypeError: 'NoneType' object is not subscriptable | `probe_a_out.json` |
| `stock_fund_stock_holder` | 997 行但仅 2 个截止日期（2026-09-30/2026-11-16），当前快照，历史回补弱 | `probe_a_out.json` |
| 东财 F10 emweb 直连 | 返回非 JSON（风控/页面），未走通 | `probe_g_em_f10_asof.json` |
| 代理 18107 | 已失效（ProxyError），改用当前代理 30885 后 CNINFO 通 | `probe_d_cninfo_asof.json` |

---

## 四、as-of 取证（L23 前视红线）

- **风险点**：源 A/B 只带报告期、不带公告日。若按报告期回填（如 2024Q3 数据在 2024-09-30 即视为可知），即前视。
- **构造路径（已验证）**：
  1. 原生双时点源（C 十大流通股东、E MCP）**直接可用**，`公告日期`/`info_publish_date` 即 as-of。
  2. 仅报告期源（A/B）按「报告期→CNINFO announcementTime」映射补公告日：实测 600519 2024Q3→**2024-10-26**（真实披露日），持仓仅在公告日后可见 → 无前视。
- **风险登记**：映射表本身须留证（每期每票的公告日须可复跑），不可用"抓取日"或"报告期"冒充公告日。

---

## 五、相邻去重核对（与 DA-STR-14/16/17、DS-DE-098 逐一比对）

| 相邻项 | 差异 | 结论 |
|---|---|---|
| DA-STR-14 股东增减持/回购 | 产业资本行为事件型 | 非基金持仓截面，不重叠 |
| DA-STR-16 大宗交易 | 交易事件 | 非持仓，不重叠 |
| DA-STR-17 北向持股 | 北向资金维度（2024-08 起个股每日停发） | 不重叠 |
| DS-DE-098 龙虎榜机构席位 | 席位维度画像 | 非持仓，不重叠 |
| **DA-BASE-11 本项** | 基金/机构持仓截面+变动 | **独立边界成立** |

---

## 六、三问结论 + 建议档位（裁定权在用户/架构/守门人）

| 问 | 结论 |
|---|---|
| ① 是否有源可取 | ✅ 是。4 类通道实测可用（akshare/东财封装、同花顺封装、官方 CNINFO、MCP 数据平台） |
| ② as-of 能否满足、加工型能否双源 | ✅ 能。C/E 原生双时点；A/B 接 CNINFO 映射（已验证）；MCP vs akshare 对拍一致（差异 0） |
| ③ 可否作为机构画像持仓线落地 | 事实层面可落地。是否入库/双源口径/加工型定级，归架构+守门人另单裁定 |

**建议档位（PM-341 澄清单 §三规矩，只出事实+建议，不自判）**：DA-BASE-11 属「有源·as-of 可构造·双源可对拍」，建议走**档①可落地**路径（与游资名录档②不同：本项有官方一手源+原生双时点源，独立性可核验）。最终定档请用户/架构/守门人裁定。

---

## 七、边界自证（零越权）

- **只读**：未写生产库、未改 registry、未升 admission、未判 gate、未解锁 DA-SYS-05、未恢复策略线、未触 OOS。
- 未改他人证据目录/回合原文；未代写复核；未起子代理。
- 派单提示词仅正文给，本文件未落盘提示词全文（附二/PM-225）。
- 失败/缺口如实登记（§3.7），未谎称"无源"（PM-083 禁令：未试变体不得写"源不可达"）。

---

## 八、交付物清单（`data/de099/`）

| 文件 | 内容 |
|---|---|
| `probe_a_akshare_fundhold.py` / `probe_a_out.json` | akshare 基金持仓族首轮实测（重仓/变动/股票视角/基金股东） |
| `probe_b_stockview.json` | `stock_report_fund_hold` 3369 行字段+样本 |
| `probe_c_coverage.json` | 历史覆盖期（2003~2024）+ 基金股东快照 |
| `probe_d_cninfo_asof.py` / `probe_d_cninfo_asof.json` | CNINFO 首探（代理 18107 失败记录） |
| `probe_d2_cninfo_stock.json` | CNINFO 个股定期报告公告日（正确 stock 格式） |
| `probe_e_institution.json` | 同花顺机构持股汇总 605 行 |
| `probe_f_inst_detail.json` | 同花顺机构持股明细 0 行（如实登记） |
| `probe_g_em_f10_asof.py` / `probe_g_em_f10_asof.json` | 东财 F10 直连失败+as-of 字段核验 |
| `probe_h_circulate.json` | 十大流通股东 910 行（原生双时点） |
| `probe_i_asof_fields.json` | 各源 as-of 字段确认 |
| `probe_j_asof_construct.py` / `probe_j_asof_construct.json` | as-of 构造验证（核心 L23 证据） |
| `probe_k_pair_akshare.json` | MCP vs akshare 对拍侧取样 |
| `verdict.json` | 汇总证据（三问/源清单/失败登记/去重/边界） |

> 依据：派单 DS-DE-099 §三/§四；澄清 §一.4b/§三；SL-010 §二 D 块/§10.4；AR-009（真公告日口径）；AD-023（双源独立性）；PM-083/088/098；G4+T5；`01-红线与约束.md` R1/R7/L23。
