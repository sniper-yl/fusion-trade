# 裁定：SL-AR-044 · 业界因子候选清单与去重排序 · 架构

> **单号/索引/回合**：SL-AR-044（#5114，台账 SL-514，2027-01-02）｜**角色**：架构（SL-AR-*，票 role=ar / stage=check）
> **派单**：`虚拟团队/流转/派单-SL-AR-044-业界因子候选清单与去重排序-架构.md`
> **任务性质**：只读调研 / 文档单（零写库、零改码、零回测/OOS、不消耗试验格、不改 `data/trials_ledger.json`）
> **承接与必读**：`交付-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md`（含 R7 分层结论 R-1~R-4、QA-C1~C10 更正，现行结论指针）、`交付-SL-AR-041-龙虎榜席位历史回补口径裁定-架构.md`（seat_uid / seat_type / 伪码 NULL / 机构专用 S0 / 游资走标签层 / as_of=次一交易日）、三份冻结预注册与 473 格冻结名册
> **结论行**：见下方行首 `结论：`

**结论：PASS_WITH_CAVEAT（A1–A6 全 PASS；8 家族 × 3 构造 = 24 项经 m=731 逐项去重与只读可得性实测，Top 8 建议进入守门人预注册评审；24 项中 14 项因样本底不足/需补历史 fail-closed，近亲构造须 G7 相关性诊断，不构成本单已发现可用因子）**

---

## 〇、G-4 冻结指纹与开工核验（E3）

| 文件 | 派单 size / mtime / MD5 | 本单实测 | 判定 |
|---|---|---|---|
| `虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md` | 11432 / 1798770496 / `148870790940531266e8f62a6faa498f` | 全等 | PASS |
| `虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md` | 11248 / 1798819599 / `fd60d7898c51428db8e54665a0d6abbd` | 全等 | PASS |
| `虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md` | 10471 / 1798834098 / `f8e2c316a16ab4d4881376bcbee98987` | 全等 | PASS |
| `data/trials_ledger.json` | 4420 / 1798850546 / `a54e73e851c27a8443de14319318d3f8` | 全等（E2 复算一致） | PASS |

纲领指纹（`虚拟团队/纲领/*.md` 与 `VERSION.md` `v2027-01-01.2` 清单）逐行一致，零不一致。

## 一、口径与样本日历关键裁定（架构先行，避免下一批 pre-registration 踩坑）

1. **PIT 调仓日历实测**：`universe_snapshot_pit(included=1)` 共 **204 个 distinct `rebalance_date`**（2010-01-29~2026-11-20，月末节奏，17 年 × 12），与 `universe_tradable_pit` 的 204 个日期完全重合；其中 **2020+ = 84 期**，而派单 IS 窗 `2024-11-01 ~ 2026-11-20` 内**仅 26 期**（E6/E5）。
2. **裁定（fail-closed）**：任何以「IS 窗内 PIT 调仓期数 ≥60」为样本底的预注册在现行日历下**直接不成立**（26 < 60）。下一批若沿用 IS 窗做数据截止，必须把评估日历声明为 **2020+ 84 期**（或全史 204 期），并逐期以 `included=1 ∩ tradable=1` + `stock_tradability` 过滤；事件型候选另须有效事件数 ≥60（SL-4 §三.4）。本单全部 24 项的样本可行性均按「全期 204 / 2020+ 84 中 `≥50 票` 期数」与「IS 窗事件数」双列给出。
3. **截面厚度口径**：优先报 `included=1`（inc）与 all 两列；凡 2020+ inc ≥50 期数 <60 者一律标 `边缘/fail-closed`，不得以 all 口径掩盖。
4. **数据源唯一口径**：只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1` + `PRAGMA query_only=ON`；**分钟线库本单未访问**（无全表扫/count/integrity_check）；复权只用 `stock_daily.adj_factor` 比值、核 `level_tag`，禁第三套复权。

## 二、业界成熟因子家族梳理（8 家族 × 3 构造，出处经 Crossref 实检 2027-01-02）

检索方法（05 §九）：Crossref REST `api.crossref.org/works`（题录 + DOI 实检，E10 留痕 20 条查询全 HTTP 200）＋ WebSearch（2027-01-02）＋承接 SL-AR-040 路线 B 已核文献与研报。**本单为定向检索、非穷尽系统综述**；窗口未与 2–5 日直接匹配者标【未查证·待核】。

| 家族 | 学界/业界通行构造（≥3 条） | 出处（题名/DOI/年份，检索日 2027-01-02） | 与本项目的适配/窗口说明 |
|---|---|---|---|
| F1 龙虎榜席位身份与资金结构 | ①券商营业部集中度（份额/top-k）②北向/陆股通席位净买 ③机构专用席位净买延续天数 | Seasholes & Wu (2007), *Predictable behavior, profits, and attention*, `10.1016/j.jempfin.2007.03.002`；Chen, Gao, He, Jiang & Xiong (2019), *Daily price limits and destructive market behavior*, NBER `10.3386/w24014`；齐鲁证券(2014) 机构专用大宗研报（承接 AR-040 E12/E14） | 【适配】席位身份轴来自本库 2005–2026 回补史（SL-AR-041 口径）；身份名册 `hm_map`/`label_dict` 为 2026-11-11 事后盘点，禁判史期 |
| F2 连板梯队与涨跌停微观结构 | ①连板接力/梯队延续 ②触板失败率（炸板/(炸板+封板)）③跌停封死/跌停打开压力 | 东方证券(2020-11-16)《因子选股系列研究之七十一》5 日 −1.33%（AR-040 E14）；Liang & Hu (2024), `10.1002/for.3197`；"Investor attention, aggregate limit-hits, and stock returns", `10.1016/j.irfa.2022.102265`；"Could increasing price limits reduce up limit herding?", `10.1016/j.frl.2020.101909` | 【适配】5 日窗与项目 H=5 一致；触板概率分类与收益方向错配，仅取事件压力轴 |
| F3 大宗交易身份与折溢价 | ①机构买方单边占比 ②折价持续性频次 ③供应商因子与原始折价背离 | 齐鲁证券(2014) 机构专用买方后续正收益（5/20/60/120 日；2–5 日**未查证·待核**）；Bian, Chan & Shi (2012) SSRN `10.2139/ssrn.5256653`（题录级，摘要未取到，标「未查证·待核」）；Barber & Odean (2008) SSRN `10.2139/ssrn.460660` 注意力买压框架 | 【适配】用 `buyer_dept`/`seller_dept` 字面匹配「机构专用」规避部门映射，与 C-2 同口径源 |
| F4 资金流与板块热度 | ①主力净流入占比 ②超大单−小单分歧 ③板块热度排名变化 | Barber & Odean (2008) `10.2139/ssrn.460660`；Lou (2014) 散户资金流与股东情绪（承接 AR-040 R-2）；"Investor attention, aggregate limit-hits, and stock returns" `10.1016/j.irfa.2022.102265` 注意力→资金压力机制 | 【适配+需补】L4 仅 2026-05 起、板块→个股无 PIT 映射史，样本当前 fail-closed |
| F5 业绩预告/快报与披露时点 | ①预告类型×变动幅度符号一致 ②快报收入-利润增速背离 ③预约披露变更次数 | Ball & Brown (1968) `10.2308/tar-9312211785`；Bernard & Thomas (1989), `10.2307/2491062`；Jiang & Lao (2022), `10.1080/13504851.2022.2115445`；Hirshleifer, Lim & Teoh 有限注意力（SSRN `10.2139/ssrn.687461`） | 【适配】PEAD 线 P-1~P-4+060 已全灭；本族须过去重与样本双重门 |
| F6 股东/高管/股本与分红事件 | ①股权激励净变动 ②现金分红收益率 ③股本扩张/回购注销稀释 | Lou (2014) 股东情绪与资金流；Hou, Xue & Zhang (2014), `10.1093/rfs/hhu068` 异常收益投资框架；Fama-French 分红/质量传统（Barber & Odean 2008 对照） | 【适配】事件锚严格用 `filing_date`/`plan_announce_date` 而非 `change_date`/`ex_date` |
| F7 隔夜跳空/波动率/彩票效应 | ①5 日累计隔夜收益 ②去涨停截断 MAX ③市场模型残差 IVOL | Zhang, Zhang & Xue (2024), `10.1080/00036846.2024.2387365`（窗口=开盘后 30 分钟，与本单 2–5 日错配）；Bali, Cakici & Whitelaw (2011), NBER `10.3386/w14804`；Hung (2019) 涨跌停市场 MAX 修正 `10.1016/j.finmar.2018.07.003`；Ang, Hodrick, Xing & Zhang (2006), NBER `10.3386/w10852`；Amihud (2002), SSRN `10.2139/ssrn.3139180`；Jegadeesh (1990), `10.1111/j.1540-6261.1990.tb05110.x` | 【适配】日线收盘定稿→t+1 开盘可执行；与 450 库因子高度近亲（E9 检得 F7-1 命中 41 条库公式） |
| F8 制度/交易摩擦与事件风险 | ①跌停次日打开 ②新增 ST 标签 ③解禁比例冲击 | Chen et al. (2019) `10.3386/w24014` 价格限制阻滞/磁吸；Seasholes & Wu (2007) `10.1016/j.jempfin.2007.03.002`；AR-040 R-4 对 ST/解禁 PIT 期数不足的登记 | 【适配】ST/解禁历史起点晚，当前 fail-closed；跌停打开可用全史 |

> 未查证·待核：Bian et al. (2012) 摘要、齐鲁证券(2014) 2–5 日窗口匹配度、Zhang et al. (2024) 30 分钟窗口与 H=5 的等价性、R11 SL-QA-145 扩检的 35 个 DOI 逐篇判读（承接 AR-040 QA-C6，不声称穷尽）。

## 三、与已试 m=731 逐项去重与候选清单（A1–A4）

### 三.1 去重基线与可复算核对方法（A2）

- **基线 m = 731**（`data/trials_ledger.json` `trial_cells=731`，MD5 `a54e73e851c27a8443de14319318d3f8`）：170 基线 + 473（`SL2-IS-FULL-01` = Alpha101 101 + Alpha158 158 + GTJA191 191 + 23 内置指标，473 格全 0 通过含 7 不可计算）+ 84（SL-DEV-062 组合层补计）+ 1（C-1 `zb_cnt_30d`）+ 1（C-2 `dzjy_inst_net_30d`）+ 2（SL-4 `lhb_inst_net_ratio`/`lhb_hotseat_follow`）。
- **可复算方法（QA 抽 ≥10 条复算一致）**：运行 `_evidence/SL-514-SL-AR-044-候选清单/dedup_audit.py`（E9，只读），脚本做三层判定：①候选 id/name 与 473 格冻结名册 + 39 个具名已试因子（489 个确切 id）做**精确命中**——命中即 `已试`，不得保留；②每条候选声明核心关键词组，在 450 条库公式（Alpha101 101 + Alpha158 158 + GTJA191 191）上做「组内全含、组间任一」扫描，输出近亲命中数与样例 factor_id；③`近亲` 必须显式写出近亲锚点与差异（窗口/构造/方向/样本）。E9 实测 **24/24 精确命中已试为 0、近亲锚点齐备、retained=24/24**，并给出 F7-1 命中 41 条库公式、F7-2 命中 1 条、F7-3 命中 2 条的客观证据。
- **已试剔除清单（不作为候选保留）**：473 格全部库因子与 23 内置指标；`m_amihud_20d`/`m_intraday_rev_20d`（SL-1 校准例 F-6/F-1）；DEV-059 六因子 `dzjy_disc_30d`/`dzjy_amt_mv_30d`/`lhb_net_mv_30d`/`lhb_freq_30d`/`zt_first_30d`/`zt_height_30d` 及同分子归一化变体 `lhb_ratio`/`lhb_amt_share`、`dzjy_buy_net`（AR-040 R-2 判同轴变体）；PEAD P-1~P-4 + 060 全部；两融 M-1~M-5；C-1 `zb_cnt_30d`、C-2 `dzjy_inst_net_30d`、C-3a `lhb_inst_net_ratio`、C-3b `lhb_hotseat_follow`；分钟线 13 构造与 `#409` OOS 三因子。

### 三.2 候选主表（8 家族 × 3 = 24 项；四要素齐全）

> 表中 `all/inc` 为 30 日 as-of 窗下 `universe_snapshot_pit` 内 `≥50 票` 的 PIT 期数（全期 / 2020+，分母 204 / 84）；所有数字来自 E4–E11 只读实测。`可得性`：已有/需补/缺；`难度`：低/中/高；`样本底`：可行/边缘/不可行 fail-closed。

| ID | 构造名 | 去重结论 · 与已试差异/近亲锚 | ①数据依赖（表.字段 + 实测行数/日期/覆盖） | 可得性 · 难度 | ②预期信号逻辑（方向 + 机理） | ③过拟合风险 + 理由 | ④样本可行性（事件数/截面估计 + ≥60 初判） |
|---|---|---|---|---|---|---|---|
| F1-1 | `lhb_broker_conc_30d` | **近亲**（锚 C-3b `lhb_hotseat_follow`）：C-3b 单日热席位买盘占比；本条 30 日全部券商 `seat_uid` 买盘 top-3 集中度（份额分布，无事后身份名册） | `stock_lhb_seat_history(seat_uid,seat_type,buy_amt,as_of,code)`：2,561,462 行 / 2005-01-19..2026-12-25 / 5,490 票；IS brokerage 268,167 行 / 8,322 uid / 4,183 票；as_of=次一交易日 372,086/372,086 | 已有 · 低 | **负**：少数营业部集中买盘=游资注意力买压，2–5 日回落 | 中：与 C-3b 共享 seat_uid/买盘，须 G7 \|ρ\| 诊断；分仓噪声 | IS 268,167 行；30日窗 all 204/204、inc 201/204，2020+ all 84/84、inc 84/84，中位 446/179 → **可行（all+inc）** |
| F1-2 | `lhb_northbound_net_30d` | **新**：C-3a 仅 institution(S0)、C-3b 仅 brokerage；本条首用 `seat_type='northbound'` 30 日净买额/个股成交额 | `stock_lhb_seat_history(seat_type,net_amt,as_of,code)` + `stock_daily(amount)`；northbound IS 29,620 行 / 2 uid / 2,631 票 | 已有 · 低 | **正**：陆股通席位信息优势与配置买压短期延续 | 中：仅 2 个 uid 集中度高、披露规则结构断点；inc 中位仅 32 票 | IS 29,620 行；2020+ all 84/84、inc 71/84，中位 62/32 → **可行（inc 边缘）** |
| F1-3 | `lhb_inst_persist_60d` | **近亲**（锚 C-3a `lhb_inst_net_ratio`）：C-3a 单日机构净买额占比；本条 60 日机构连续净买上榜天数占比（频次持续性、无金额） | `stock_lhb_seat_history(seat_type,net_amt,as_of,code)`；institution IS 70,950 行 / S0 / 3,669 票 | 已有 · 低 | **正**：机构反复净买上榜=持续建仓而非单日冲高 | 中：与 C-3a 同 seat_type/净买符号，须 G7；S0 掩盖席位异质性 | IS 70,950 行；30日 institution 窗 all 204/204、inc 177/204，2020+ 84/84 both，中位 244/103（60 日更密）→ **可行（all+inc）** |
| F2-1 | `board_lianban2_flow_30d` | **近亲**（锚 `zt_height_30d`）：已试用 `stock_limit_up.lianban` 高度；本条用 `board_history.is_continuation`+`prev_lianban` 梯队接力加权计数 | `board_history(board,lianban,prev_lianban,is_continuation,trade_date,code)`：231,083 行 / 2010-01-05..2026-12-09 / 5,357 票；IS 38,501 行 / 4,404 票，接力 8,655 | 已有 · 低 | **负**：高位接力频繁=情绪拥挤，2–5 日兑现压力 | 高：`board_history` 为 `stock_limit_up` 衍生副本（AR-040 E5），同轴变体风险高 | IS 8,655 接力行；lianban≥2 窗 all 166/204、inc 89/204，2020+ all 84/84、inc 68/84，中位 117/40 → **可行（inc 边缘）** |
| F2-2 | `zhaaban_fail_share_30d` | **近亲**（锚 C-1 `zb_cnt_30d`）：C-1 炸板绝对次数；本条 = 炸板/(炸板+封板成功)，分母引入 `stock_limit_up`（两表交集 0 行） | `stock_zhaaban(code,trade_date,pct_chg,limit_pct)` 74,645 行 / 2010-01-05..2026-12-25 / 5,000 票；IS 12,122 行 / 3,395 票；`stock_limit_up` IS 38,501 行 | 已有 · 低 | **负**：触板失败率越高=封板承接越弱（东方证券 2020，5 日 −1.33%） | 中：与 C-1 共享事件源须 G7；两表按 code+trade_date 判重 | IS 12,122+38,501 事件；zhaaban 窗 all 203/204、inc 162/204，2020+ 84/84 both，中位 285/113 → **可行（all+inc）** |
| F2-3 | `limit_down_stress_30d` | **新**：已试族集中涨停/炸板买侧；本条首用 `is_limit_down` 跌停封死天数（卖压/流动性枯竭，事件集互斥） | `stock_tradability(code,trade_date,is_limit_down,limit_pct)`：15,075,959 行 / 2010-01-04..2026-12-25 / 5,861 票；`is_limit_down=1` 90,275 行 / 5,128 票，IS 17,341 行 / 3,760 票 | 已有 · 低 | **负**：跌停阻滞止损出清，后续补跌与流动性折价 | 低：与 450 库及已试涨停族数据源/事件集均不同；须按 limit_pct 分档 | IS 17,341 跌停日；30日窗 all 192/204、inc 126/204，2020+ all 83/84、inc 74/84，中位 171/66 → **可行（all+inc）** |
| F3-1 | `dzjy_inst_buy_share_30d` | **近亲**（锚 C-2 `dzjy_inst_net_30d`）：C-2 机构买−卖净额（[-1,1]）且截面限机构票；本条仅机构买方成交额/全部大宗额（[0,1]），全大宗票入截面 | `stock_dzjy_detail(code,trade_date,deal_amount,buyer_dept,seller_dept)`：221,239 行 / 2010-01-04..2026-12-25 / 4,834 票；IS 33,084 行 / 19,166 事件 / 2,978 票；买方机构 12,201 行、卖方 2,994 行 | 已有 · 低 | **正**：机构专用单边折价接货=信息优势与低位吸筹（齐鲁证券 2014，短窗未查证） | 中：与 C-2 同表同字面匹配且 C-2 已 0/1 淘汰，须 G7 | IS 12,201 机构买方行；大宗全量窗 all 200/204、inc 175/204，2020+ 84/84 both，中位 369/170；机构任一侧 84/84 all、69/84 inc → **可行（all+inc）** |
| F3-2 | `dzjy_disc_persist_60d` | **近亲**（锚 `dzjy_disc_30d`）：已试 30 日折价率水平；本条 60 日折价低于个股阈值的持续天数占比（频次而非水平） | `stock_dzjy_detail(code,trade_date,premium_rate,deal_amount)`；IS 33,084 行 / 2,978 票，premium_rate 均值 −7.39% | 已有 · 低 | **正**：持续折价而非单日折价反映机构低位收集常态化 | 高：同表同字段窗口/函数变体，DEV-059 6/6 已淘汰，按 AR-040 属同轴变体 | IS 19,166 事件；dzjy 窗 2020+ all 84/84、inc 84/84，中位 369/170 → **可行（去重风险高）** |
| F3-3 | `dzjy_factor_divergence_30d` | **新**：首用 `stock_dzjy_factor.as_of` 供应商因子值与原始 `premium_rate` 之背离（两套已入库口径差），非任一单侧水平 | `stock_dzjy_factor(factor_value,as_of,code)` 219,576 行 / 2010-01-04..2026-12-04 / 4,795 票 / 4,106 as_of；IS 33,129 行 / 2,981 票，factor_value 均值 0.5075；join `stock_dzjy_detail` | 已有 · 中 | **负**：供应商调整口径与原始折价背离指示异常大宗定价与口径分歧 | 中：factor_value 供应商黑盒须 PIT 审 as_of；与 `dzjy_disc_30d` 同源但信号为差值 | IS 33,129 行；dzjy_factor as_of 窗 all 201/204、inc 176/204，2020+ 84/84 both，中位 371/172 → **可行（all+inc）** |
| F4-1 | `l4_main_pct_5d` | **新**：450 库仅用 OHLCV 代理 `flow_proxy`；本条首用东财 L4 真实主力净流入占比 5 日均值 | `stock_l4_fund_flow_eastmoney(code,trade_date,main_net_inflow_pct,as_of)`：340,325 行 / 2026-05-11..2026-12-30 / 5,305 票 / 161 日；IS 166,534 行 / 1,390 票 | 需补 · 中 | **正**：主力净流入占比高=大单买压延续 | 中：供应商分档口径不透明、as_of 时间戳晚于收盘须核；历史缺失结构断点 | PIT 对齐仅 **8/204**（2020+ 8/84）→ **不可行·fail-closed（需数据工程补 2020+ 历史）** |
| F4-2 | `l4_super_small_spread_5d` | **新**：超大单占比 − 小单占比度量机构/散户方向分歧，非单一主力水平 | 同 F4-1（`super_large_net_inflow_pct`, `small_net_inflow_pct`） | 需补 · 中 | **正**：超大单买/小单卖=知情资金吸筹 | 中：与 F4-1 高相关须 G7；分档阈值供应商定义不明 | PIT 对齐 8/204 → **不可行·fail-closed（需补历史）** |
| F4-3 | `sector_heat_turn_5d` | **新**：首用 `heat_rank` 5 日变化（拥挤度回落）+ PIT 行业映射；AR-040 判原水平无个股映射 | `sector_heat_calendar(trade_date,sector_code,heat_rank)` 131,543 行 / 2010-01-04..2026-12-09 / 32 板块；`stock_industry` 仅 4 快照 2026-11-11..12-29 / 5,674 票 | 需补 · 高 | **负**：板块热度回落=资金撤离拥挤赛道，个股承压 | 高：无逐期 as-of 个股→板块映射（AR-040 QA-C1），用现快照回填历史构成前视 | 板块层 204/204 对齐，个股层历史 as_of 映射 0 → **不可行·fail-closed（需补 PIT 行业映射）** |
| F5-1 | `yjyg_sign_consist_ann` | **近亲**（锚 PEAD P-1~P-4）：已试 SUE/预告链；本条 `forecast_type` 与 `change_pct` 符号一致性单日事件 | `stock_yjyg_report(code,announce_date,forecast_type,change_pct)`：105,263 行 / 2007-10-30..2026-12-24 / 5,655 票；IS 10,453 行 / 4,221 票 | 已有 · 低 | **正**：预告方向确认一致降低不确定性，PEAD 短期漂移 | 高：PEAD 线全灭且结构重叠；2020+ inc 仅 38/84 | IS 10,453 事件；all 126/204、inc 101/204，2020+ all 50/84、inc 38/84；预增子集 42/34 → **不可行·fail-closed（2020+ <60 且重叠）** |
| F5-2 | `yjkb_rev_profit_div_ann` | **新**：PEAD 只用预告/SUE；本条首用快报 `revenue_yoy − net_profit_yoy` 盈利质量背离 | `stock_yjkb_report(code,announce_date,revenue_yoy,net_profit_yoy)`：34,916 行 / 2010-04-07..2026-11-06 / 4,515 票；IS 3,502 行 / 1,169 票 | 已有 · 低 | **正**：利润增速高于收入增速=毛利/费用改善漂移 | 中：快报频率低、截面薄；与 PEAD 基本面事件同族须 G7 | IS 3,502 事件；2020+ all 36/84、inc 21/84，中位 21/8 → **不可行·fail-closed** |
| F5-3 | `disclosure_change_cnt_ann` | **新**：首用预约披露变更 `change_count` 作披露不确定性事件，与 PEAD 业绩数值不同维度 | `stock_disclosure_schedule(code,first_scheduled_date,change_count,as_of)`：242,124 行 / 5,222 票，但 as_of 仅 7 快照 2026-11-19..12-25 | 缺 · 中 | **负**：频繁变更预约披露日=治理与业绩不确定性 | 高：as_of 仅 1.5 个月构成前视（AR-040 已判 PIT 不可得） | PIT 对齐 0/204 → **不可行·fail-closed（缺 PIT 历史）** |
| F6-1 | `gdhq_incentive_net_30d` | **近亲**（锚 C-3 `gg_net_sign_30d`）：C-3 全原因符号；本条仅 `change_reason='股权激励实施'` 净股数/流通股本，锚 `filing_date` | `stock_gdhq_change(code,filing_date,change_reason,change_shares)` 71,472 行 / 2006-12-13..2026-12-04 / 2,014 票；IS 16,057 行 / 1,139 票，激励 3,788 行 | 已有 · 中 | **正**：股权激励实施=管理层利益对齐 | 高：同表原因子集，filing−change 滞后 p90 21 天（AR-040 E10），截面极薄 | 激励子集 30日窗 all **8/204**、inc **0/204**，2020+ 8/0 → **不可行·fail-closed** |
| F6-2 | `xdxr_div_yield_60d` | **新**：首用 `dividend_yield` 60 日累计现金分红收益率，PIT 锚 `plan_announce_date` | `stock_xdxr_event(code,dividend_yield,plan_announce_date,ex_date)`：51,405 行 / 71 report_period / 5,408 票；IS ex_date 9,910 行 / 4,177 票 | 已有 · 中 | **正**：稳定分红收益率=现金流质量与防御溢价 | 中：plan_announce_date 非空率/滞后须先 PIT 核 | IS 9,910 除权行；ex_date 30日窗 all 111/204、inc 86/204，2020+ all 56/84、inc 46/84 → **边缘·fail-closed（换 PIT 锚后须复算）** |
| F6-3 | `share_dilution_90d` | **新**：首用 `total_shares` 90 日相对变化（股本扩张/回购注销）度量稀释 | `share_capital(code,change_date,total_shares,circulating_shares,change_reason)`：205,775 行 / 1988-09-16..2026-12-04 / 5,498 票 / 6,043 日；IS 35,761 行 / 5,340 票 | 已有 · 中 | **负**：股本扩张/转债转股稀释 EPS 与筹码供给；回购注销反向 | 中：change_date 与公告可得日 lag 须 PIT 核；定期报告行须去重 | IS 35,761 行；90日窗 all 204/204、inc 203/204，2020+ 84/84 both，中位 1,622；有效稀释事件数待按 reason 复算 → **可行（截面足，事件子集待复算）** |
| F7-1 | `overnight_gap_rev_5d` | **近亲**（锚 450 库 open/close 跳空类、Zhang et al. 2024 窗口错配）：日线 5 日累计 `open_t/close_{t−1}−1` 对齐 H=5 | `stock_daily(code,trade_date,open,close,adj_factor)`：14,694,282 行 / 2010-01-04..2026-12-31 / 5,861 票；IS 2,718,813 行 / 5,635 票 / 499 日 | 已有 · 低 | **负**：隔夜高开=过度关注与隔夜溢价，开盘后短期反转 | 高：E9 命中 41 条库公式，须 G7 与 450 库诊断；唯一复权口径 | 20日窗 all 204/204、inc 203/204，2020+ 84/84 both，中位 3,356/1,504 → **可行（近亲风险高）** |
| F7-2 | `max_ret_20d_exlimit` | **近亲**（锚 450 库 ts_max 极值类、Bali et al. 2011 MAX）：A 股涨跌停截断 MAX，本条剔除封死涨跌停日后取最大日收益 | `stock_daily(close,adj_factor)` + `stock_tradability(is_limit_up,is_limit_down,limit_pct)`；IS 2,718,813 行 + 涨停 42,232/跌停 17,341 行 | 已有 · 中 | **负**：彩票型极端正收益吸引投机定价，后续收益低 | 中：E9 命中 1 条库公式；剔除涨停日引入选择偏差，须披露未剔除版对照但不另占格 | 20日窗 2020+ 84/84 both，中位 3,356/1,504 → **可行（all+inc）** |
| F7-3 | `ivol_resid_20d` | **近亲**（锚 450 库波动率类、Ang et al. 2006 IVOL）：等权市场模型 20 日残差波动率（非总波动率） | `stock_daily(code,trade_date,close,adj_factor)`；同 F7-1 实测 | 已有 · 中 | **负**：高特质波动小盘股套利限制与投机溢价 | 高：E9 命中 2 条库公式；A 股 IVOL 方向跨期不稳 | 20日窗 2020+ 84/84 both，中位 3,356/1,504 → **可行（近亲风险高）** |
| F8-1 | `limit_down_open_20d` | **新**：跌停次日打开事件（is_limit_down=1 且次交易日=0）20 日频次，与 F2-3 封死天数区分承接状态 | `stock_tradability(is_limit_down)` + `trade_calendar(is_open)`；IS 跌停 17,341 行，次日打开 **13,678 事件 / 3,759 票** | 已有 · 中 | **负**：跌停打开=卖压未出清/承接不足，短期继续承压 | 低：事件集与 450 库及涨停族互斥；须按 limit_pct/ST 分档 | IS 13,678 事件；limit_down 窗 all 192/204、inc 126/204，2020+ all 83/84、inc 74/84 → **可行（all+inc）** |
| F8-2 | `st_new_tag_60d` | **新**：首用 `stock_st_period.start_date/ann_date` 新增 ST 事件标签（非 is_st 过滤谓词） | `stock_st_period(code,start_date,end_date,ann_date,status)`：1,359 行 / 818 票 / 2006-05..2026-11；IS ann_date 297 行 / 261 票；`stock_st_history` 仅 2024-11 起 523 日 | 需补 · 低 | **负**：新增 ST 触发风险厌恶与被动资金卖出 | 中：ann_date 非空率/PIT 滞后须核，AR-040 判 26 PIT 期不足 | 30日窗 all 6/204、inc 0/204，2020+ all 5/84 → **不可行·fail-closed（需补 2020+ ST 公告史）** |
| F8-3 | `unlock_ratio_30d` | **新**：首用 `stock_unlock.unlock_ratio` 30 日合计解禁比例；AR-040 仅筛查登记 | `stock_unlock(code,trade_date,unlock_type,unlock_ratio)`：2,013 行 / 1,328 票 / 2025-12-04..2027-06-04 / 358 日；IS 1,328 行 / 1,035 票 | 需补 · 低 | **负**：限售解禁增加流通供给与减持预期 | 中：trade_date 为解禁日非提前公告日（PIT 须提前公告），历史仅 1 年 | 30日窗 all 13/204、inc 10/204，2020+ 13/10 → **不可行·fail-closed（需补 2020+ 解禁预告史）** |

> 统计：24 项中 **10 项可行（all+inc，含 2 项 inc 边缘）**、**1 项可行但事件子集待复算**、**13 项边缘/不可行 fail-closed**（均如实标出需补内容，不得降门槛凑数）。

## 四、候选排序表（A3；排序依据 + Top 12）

**排序依据（按权重降序）**：①本项目自攒数据优势（龙虎榜席位史 2,561,462 行 / 连板涨停炸板 / 大宗 / 跌停微结构优先，通用日线量价因与 450 库高度重合后置）；② `≥60 样本底` 双口径通过强度（2020+ inc ≥50 期数优先）；③去重距离（新 > 需 G7 诊断的近亲 > 同轴变体风险高者）；④构造难度（低 > 中 > 高）；⑤信号机理与 2–5 日持有期匹配度。

| 排名 | ID | 构造名 | 去重 · 可得性 · 难度 | 样本底（2020+ all/inc） | 排序理由 |
|---:|---|---|---|---|---|
| 1 | F1-1 | `lhb_broker_conc_30d` | 近亲 · 已有 · 低 | 84/84 | 自攒席位史独有字段维度、券商份额分布与 C-3b 差异明确、截面最厚（中位 446/179） |
| 2 | F1-3 | `lhb_inst_persist_60d` | 近亲 · 已有 · 低 | 84/84 | 机构持续性频次与 C-3a 单日金额比差异明确、截面厚（244/103） |
| 3 | F2-2 | `zhaaban_fail_share_30d` | 近亲 · 已有 · 低 | 84/84 | 触板失败率引入封板成功分母，直接匹配东方证券 5 日证据，截面厚（285/113） |
| 4 | F2-3 | `limit_down_stress_30d` | **新** · 已有 · 低 | 83/74 | 与已试涨停/炸板事件集互斥、低风险新轴、构造最简 |
| 5 | F3-3 | `dzjy_factor_divergence_30d` | **新** · 已有 · 中 | 84/84 | 两套已入库大宗口径之差，独有信息、截面厚（371/172），须先核 as_of |
| 6 | F3-1 | `dzjy_inst_buy_share_30d` | 近亲 · 已有 · 低 | 84/84（机构子集 84/69） | 机构买方单边与 C-2 净额有方向差异，截面厚；须 G7 防与 C-2 高相关 |
| 7 | F1-2 | `lhb_northbound_net_30d` | **新** · 已有 · 低 | 84/71 | 首个北向席位轴，inc 中位 32 票偏薄故列第 7 |
| 8 | F8-1 | `limit_down_open_20d` | **新** · 已有 · 中 | 83/74 | 跌停次日打开事件 13,678 例、机制与 F2-3 互补，构造难度中 |
| 9 | F2-1 | `board_lianban2_flow_30d` | 近亲 · 已有 · 低 | 84/68 | 与 `zt_height_30d` 同源衍生风险高，降序 |
| 10 | F6-3 | `share_dilution_90d` | **新** · 已有 · 中 | 84/84 | 股本轴全新，但有效稀释事件子集待按 change_reason 复算，列观察位 |
| 11 | F7-1 | `overnight_gap_rev_5d` | 近亲 · 已有 · 低 | 84/84 | E9 命中 41 条库公式，过拟合/高相关风险显著后置 |
| 12 | F7-2 | `max_ret_20d_exlimit` | 近亲 · 已有 · 中 | 84/84 | MAX 效应有强文献支撑，但与库因子近亲且涨停截断调整须严审 |

**不可入 Top（fail-closed）13 项**：F4-1/F4-2/F4-3、F5-1/F5-2/F5-3、F6-1/F6-2、F7-3（近亲高，列备选）、F8-2/F8-3、F3-2（同轴变体风险高，列备选）。

## 五、下一批 ≤8 格预注册建议切片（R3，只建议不冻结）

若守门人采纳 Top 8（每格 1 构造 × 1 持有期 H=5 × 1 预注册方向、不翻向、`flip_allowed=false`），建议顺序为 F1-1、F1-3、F2-2、F2-3、F3-3、F3-1、F1-2、F8-1；并附三条硬前提：

1. **G7 相关门禁**：F1-1/F1-3 须与 C-3a/C-3b、F2-2 与 C-1、F3-1 与 C-2 做 `|ρ|>0.8` 诊断；高相关者只作稳健性伴生输出，不独立计格（按 SL-4 §五 G7 规则）。
2. **日历声明**：评估日历用 2020+ 84 期（或全史 204 期），IS 数据截止仍守 `2024-11-01 ~ 2026-11-20` 锚点，不得把 26 期当 ≥60。
3. **m 与 α 由守门人另批冻结**：本单**不冻结**任何 m/α/门槛，现行 `m=731`、`α_Bonf=6.83994528e-05` 不动。

## 六、已知弱项规避建议（R2，逐项落到具体候选）

| SL-4 观察项 | 规避动作 | 落到具体候选 |
|---|---|---|
| `_collect_events` 缺 `stock_tradability` PIT 过滤 | 事件集与 PIT 双表 `universe_snapshot_pit(included=1) ∩ universe_tradable_pit(tradable=1)` 取交，并逐日 `stock_tradability` 过滤停牌/涨跌停限制方向；不补零、不足 `MIN_N=30` 不入截面 | F1-1/F1-2/F1-3（用 `as_of`=次一交易日，IS 372,086/372,086 对拍）、F2-2/F2-3/F8-1（`trade_date` 信号 t 收盘定稿→t+1 开盘进） |
| G7 的 C-2 口径取自龙虎榜席位表而非 `stock_dzjy_detail` | C-2 类大宗信号**必须**取 `stock_dzjy_detail`（`deal_amount`, `buyer_dept`, `seller_dept`）；机构席位轴取自 `stock_lhb_seat_history` 时须显式声明与 C-2 不是同一口径，禁止互替 | F3-1/F3-2/F3-3 全部锚 `stock_dzjy_detail`/`stock_dzjy_factor`；F1-3 显式声明为 LHB `seat_type='institution'` 频次轴、非 C-2 |
| `decay` 数据不足静默默认 0.5 | 每格必须实跑 decay(1/5/10/20) 与有效期计数；有效期 <186 交易日判 `pending` 不放行，禁止静默默认 0.5；不可计算即 fail-closed | 全部 Top 8 与 F4/F5/F6/F8 fail-closed 标注均按此执行；特别约束 F1-2（inc 中位 32）、F2-1（inc 40） |

---

## Evidence Matrix

<!-- evidence_gen:v1 rows=11 fp=a326fc8a6e21ad511a69e52894a4e512 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | Python 3.14.10 | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E1_python.txt | 1798875829 | 72 | e7b5af17318853f8de8047fa7d836412 |
| E1 | .venv/bin/python -V | [E1_python] rc=0，0.0s，首行：Python 3.14.10 | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E1_python.txt | 1798875829 | 72 | e7b5af17318853f8de8047fa7d836412 |
| E2 | md5sum data/trials_ledger.json | [E2_ledger] rc=0，0.0s，首行：a54e73e851c27a8443de14319318d3f8 data/trials_ledger.json | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E2_ledger.txt | 1798875829 | 126 | 149a24a556f7184b2b0d3c7bc2eccabb |
| E3 | sha256sum 虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md 虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md 虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md data/trials_ledger.json && stat -c '%s %Y %n' 虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md 虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md 虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md data/trials_ledger.json | [E3_g4_fingerprints] rc=0，0.0s，首行：3ddf184b20746ff9d5a8208aeb38d36a0ae7a849fc3d3641e682d758ca45cbac 虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E3_g4_fingerprints.txt | 1798875829 | 1300 | a1931df4d83c0fc08e181f81c244dd0b |
| E4 | .venv/bin/python -u 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/probe_availability.py | [E4_availability] rc=0，22.2s，首行：db=file:data/fusiontrader.db?mode=ro&immutable=1 query_only=ON | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E4_availability.txt | 1798875852 | 11386 | 417aaa42d030839719b78b69dd8423da |
| E5 | .venv/bin/python -u 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/probe_feasibility.py | [E5_feasibility] rc=0，36.9s，首行：IS=2024-11-01..2026-11-20 db=file:data/fusiontrader.db?mode=ro&immutable=1 query_only=ON | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E5_feasibility.txt | 1798875889 | 3881 | a75d57cb42d8c9dc9e56be1aca2bdad4 |
| E6 | .venv/bin/python -u 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/probe_window_samples.py | [E6_window_samples] rc=0，10.1s，首行：PIT dates=204 [2010-01-29..2026-11-20] 2020+=84 | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E6_window_samples.txt | 1798875899 | 2557 | 7160ae6e682999d5e95d412b0ecb3a5b |
| E7 | .venv/bin/python -u 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/probe_extra.py | [E7_extra_probes] rc=0，61.6s，首行：[limit_down_all] [(90275, 5128, '2010-01-20', '2026-12-25')] | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E7_extra_probes.txt | 1798875960 | 854 | 6d015e9fe53126d09a5baa21bea4ae5a |
| E8 | .venv/bin/python -u 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/probe_subsets.py | [E8_subset_windows] rc=0，4.4s，首行：[limit_down_30d] all>=50=172/204 inc>=50=126/204 2020+all=83/84 2020+inc=74/84 med_all=171 med_inc=66 | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E8_subset_windows.txt | 1798875965 | 543 | c1a25a1fd8a794ba1ba070e4c20f9ba5 |
| E9 | .venv/bin/python 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/dedup_audit.py | [E9_dedup_audit] rc=0，1.1s，首行：baseline tried factor_ids=489 (473 roster + 39 named) | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E9_dedup_audit.txt | 1798875966 | 4518 | fa394ee540b40122a60f0639fe2eb088 |
| E10 | cat 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/literature_crossref.txt | [E10_literature] rc=0，0.0s，首行：OK Maxing out Stocks as lotteries and the cross-section of expe -> 10.3386/w14804 Maxing Out: Stocks as Lotteries and th | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E10_literature.txt | 1798875966 | 3074 | 872628425f8ebef1e2ac83faee550c55 |
| E11 | cat 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/daily_window_samples.txt | [E11_daily_window_cached] rc=0，0.0s，首行：daily_20d all>=50 204 inc>=50 203 2020+all 84 2020+inc 84 med_all 3356 med_inc 1504 | 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/evidence/E11_daily_window_cached.txt | 1798875966 | 210 | 17fb6474a6a1bf042512a1e2d287271f |

## 三必答（字面字段）

- **数据口径声明**：全单只读，主库 URI `file:data/fusiontrader.db?mode=ro&immutable=1` + `PRAGMA query_only=ON`；分钟线库 `data/store_str_minute_history.db` **本单未访问**（无全表扫/`count(*)`/`integrity_check`）；全部表行数、日期区间、股票覆盖、PIT 窗期数均来自 E4–E11 实跑输出；复权口径只用 `stock_daily.adj_factor` 比值、核 `level_tag`，未引入第三套复权；`data/trials_ledger.json` MD5 前后全等（E2）。
- **指标来源声明**：家族构造与文献出处来自 Crossref REST 实检（E10，检索日期 2027-01-02，20 条查询全 HTTP 200）与 WebSearch（2027-01-02），并承接 SL-AR-040 路线 B 已核文献/研报与 SL-AR-041 席位口径裁定；已试格基线来自 473 格冻结名册与三份冻结预注册（E3），去重映射由 E9 可复算产出；检索未取得摘要或未匹配窗口者标「未查证·待核」，本单为定向检索、非穷尽系统综述。
- **未成交·未执行记录声明**：本单零写库、零改码、零构造因子数值、零跑 `screen`/`--official`/回测/OOS、零消耗 R3、零改 G1–G7/`LOCKED_CONFIG`/`m`/门槛、零复活已淘汰因子、零输出评分或买卖指令；候选清单与排序表仅为架构只读裁定，不构成预注册冻结或成交执行记录。

## 边界自查（A6）

- 红线：R1 禁前视（全部事件锚用 `as_of`/`filing_date`/`plan_announce_date`，禁 `hm_map` 判史期身份、禁 `change_date` 作 PIT 锚）；R2 只读生产库；R3 复权口径唯一；R6 冻结口径/`m`/门槛零改；R7 禁 `git add .` / `-A`；R11 本单适用，由派单人另取 `SL-QA-*` 独立复核。
- 交付格式：首行 `# 裁定：`、行首 `结论：`；`## Evidence Matrix` 七列 + `解释器` 行 + `evidence_gen:v1` 标记（E3/E5/E9 验真）；三必答三字段齐；零回测、零写库、零试验格消耗。

*架构 · 2027-01-02 · SL-AR-044 · 承接 SL-AR-040/041，只读调研与裁定*
