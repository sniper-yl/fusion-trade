# 派单：DS-DE-256 · 停更数据回补至最新（xdxr/快照族/东财族，分三批交付）

- 线别：系统线 · 角色：数据工程 · 索引 #535 · 派发回合 PM-906 · 前置核查通过（256/257 双单，三源一致）
- 依据：用户 2026-12-02 裁定「停更的数据都要更新到最新日期」；范围事实源=PM-905 会话全库扫描（54 表实测，台账引用见本单 §一）
- 前言：PM-892 三硬自检 + PM-903 治理条款（拆批交付/锚点/实物）全适用

## §一 目标表清单（实测 max 为 2026-12-02 12:0x 现值，即"起点"非"预期"）

| 组 | 表 | 现 max | 停更 |
|---|---|---|---|
| **A（最高优先）** | stock_xdxr_event | 11-14 | 18 天·复权输入件 |
| **B 快照族** | concept_block / concept_membership / stock_industry / zs_index / stock_lhb_detail / stock_lhb_seat / stock_lhb_seat（11-11）+ stock_lhb_hm_map / stock_lhb_seat_label_dict（11-19） | 11-11~11-19 | 概念/行业/龙虎榜全家 |
| **C 东财族** | stock_dzjy_detail / stock_gdhq_change（11-18）、macro_indicator（11-18）、universe_snapshot（11-20）、share_capital（11-11）、stock_yjkb_report（11-06）、stock_yjyg_report（11-20）、stock_consensus_eps | 11-06~11-20 | 含机制待核项 |
| 附 | announcement_raw（15 行·max 04-30） | — | 查写入方：弃用实验表→报 PM 除名；有上游→一并回补 |

**明确排除**（勿动）：stock_l4_fund_flow_eastmoney（#529 R-23 今晚值守覆盖）、stock_disclosure_schedule（12-04 周五 scheduler 首触点自愈）、trade_calendar 2027（源未发布，retry 在盯）、backtest/signals/selection 族（策略线）、全部 12-01 绿表（stock_daily 等，今晚链自然刷新）。

## §二 执行要求

1. **先找路再回补**：每表先定位其更新上游（scripts/ 内既有脚本/端点，读码+小样本试拉），登记「路径登记表」：表名/上游脚本或端点/应有频率/最近成功证据——此表是 DS-DE-257 的基线输入，缺失即验收不过。
2. **share_capital 特别件**：先核设计（交易所官方单源、变动才写？）——若"11-11 后确无新披露"属正常，RED 改判 GREEN 注明依据；若有更新路径则回补。
3. **写库纪律（硬）**：只允许增量 INSERT/REPLACE 目标表；禁 DELETE、禁重建、禁 ALTER；每表回补前后各跑一次 `MAX(date列)+COUNT(*)` 留痕；全批完成后跑 `dsde125_integrity_guard.py --quiet` 须 exit 0。
4. **禁造数（R1）**：任何表上游端点不可达/源无数据 → 如实 RED+原因+错误输出，**不得用任何等价数据填充**。
5. **窗口**：写库动作最迟 **19:30 前完成**（避让 20:00~21:30 链与值守）；来不及则顺延至明日白天，本单无 deadline 压力但不得夜间写。
6. **拆批交付（PM-903 条款）**：A → B → C 三批，每批交齐（该批回补结果+路径登记+guard 通过）PM 确认后才发下一批。

## §三 取证与交付

- 交付件首行「# 交付：DS-DE-256」；每批取证 `data/dsde256/`：每表回补命令原样输出（含 `date +%s%N` 锚点、前后 max/行数对照、错误日志）——`wc -c` 全非零。
- 台账回合 **DE-262**（每批追加注记，落盘前 grep 自证=0）。
- 反例 C1：任一表出现"源无数据却变 GREEN"→ 整批驳回；C2：非目标表行数变动（逐表前后对照）→ 驳回。
- 边界：禁 sudo、禁改 unit/timer、禁碰 §一排除清单、禁 git add 生产数据；`data/` 不入 git。

R11 预取：PM-907。

*PM · 2026-12-02 · PM-906 · DS-DE-256 · 21 表三批 · 增量写库纪律 · 禁造数 · 19:30 窗口 · 待执行*

---

## §五 续令①（PM-912 · 2026-12-02）· A 批收口四件 + 登记表勘误

已认可：路径登记半对（de082 双段链/东财 fhps/11-18 PM-088 入库史均真实，非编造）。未收口项：

- **R-7 · 端点实证**：`data/de082/` 实测不存在（parquet 中间产物随迁移丢失，登记"源不可达"却**未试跑 fetch**——不实证不得下不可达结论）。实跑 `scripts/de082_fetch_xdxr.py` 的采集段或其单期等价（`ak.stock_fhps_em(date=...)` 一期试拉），输出行数/列名/报错原文。
- **R-8 · 回补实施**：源可达则增量回补——**严禁沿用 de082_ingest L169 的 `to_sql(if_exists="replace")`（删表重建，违 §二.3 且会砸掉 5.1 万历史行）**，另走 INSERT OR REPLACE 增量路径；前后 `MAX+COUNT` 对照留痕；源不可达则如实 RED（带错误原文），禁等价填充。
- **R-9 · 登记表勘误**：补两条 PM 代查发现（路径=fetch→parquet→ingest 双段、中间件丢失史、replace 陷阱），勘误注记入 data/dsde256/。
- **R-10 · 交付件与 DE-262**：A 批做完再谈交付；B/C 批在 A 批确认前不得启动。
