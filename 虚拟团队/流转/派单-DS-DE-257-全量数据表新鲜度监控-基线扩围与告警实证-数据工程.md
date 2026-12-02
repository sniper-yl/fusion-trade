# 派单：DS-DE-257 · 全量数据表新鲜度监控（基线表 + data_freshness 扩围 + 告警实证）

- 线别：系统线 · 角色：数据工程 · 索引 #536 · 派发回合 PM-906 · 前置核查通过
- 依据：用户 2026-12-02 裁定「所有数据表的新鲜度都要监控起来，如有过时的需要及时提醒更新」
- 现状缺口（PM 实测）：`data_freshness_check` 仅覆盖 4-5 表（stock_daily/fund_flow/disclosure/realtime），全库 54 表绝大多数裸奔——停更 21 天的 lhb 族、18 天的 xdxr 均无告警即为实证。
- 前言：PM-892 三硬自检 + PM-903 治理条款全适用

## §一 范围

fusiontrader.db 全部**业务表**（约 40 张）：排除 0 行空表（backtest_equity/custom_factor_registry/strategy_iteration_count/trade_abandoned/stock_lhb_seat_alias 等）、纯静态/维表（industry_tree、data_source_registry、ft_column_comment 等，判定并登记理由）、策略线表（backtest/signals/selection/trade_log 列"不监控"并注明）。`etl_run_log/etl_state/quality_ledger/dirty_data_ledger` 属元数据表，监控其 updated_at 即可。

## §二 要求

1. **基线表**（核心交付物）：每表三列——应有更新频率（日/周/月/事件驱动）+ 依据（上游脚本/timer/链 step/DS-AR 裁定文档，引用编号）+ 告警阈值（频率周期 × 缓冲，**学 dsde118 的 192/216 教训：周频表裸 26h 阈值必假警**）。频率依据可参考 DS-DE-256 路径登记表，但**不得因 256 未完而停工**——先做有依据的表，256 交一批补一批。
2. **yaml 扩围**：`config/monitor_tasks.yaml` `data_freshness_check.params.tables` 按基线表全量补齐（date_column 注意各族列名差异：trade_date/change_date/snapshot_date/as_of/ann_date/plan_announce_date/rebalance_date/ipo_date…）。checker 若不支持某类列（int 日期/混合精度），允许**最小代码修改且仅限 data_freshness 检查器函数**，其余 monitor 逻辑禁动。
3. **告警行为实证（两态留痕）**：临时收紧任一表阈值 → `--once` 出 critical（含表名/滞后量）→ 还原正常阈值 → 复跑恢复绿——两份输出都落取证。
4. **UI 贯通**：`/api/monitor/tasks` 聚合中 data_freshness_check 条目须能看到新表告警（in-process 调用端点函数验证即可，禁改前端）。
5. **零写库**：全程 `mode=ro`；写库动作本单一个没有。

## §三 取证与交付

- 交付件首行「# 交付：DS-DE-257」；基线表全量入交付件正文（不只引文件）；取证 `data/dsde257/`（两态告警、--once 全量复跑、UI 输出、`wc -c` 非零+锚点）。
- 台账回合 **DE-263**（grep 自证）。
- 验收：E1 基线表覆盖 §一全部应监控表 · E2 yaml diff 仅动 freshness params（代码改动则附最小 diff）· E3 两态告警实证 · E4 `--once` 复跑 0 崩溃且存量告警不误伤 · E5 UI 可见 · E6 库 md5 不变 · E7 三必答。
- 反例：C1 任一已停更表（如 lhb 11-11）阈值设到监控后仍不告警 → 驳回；C2 基线表出现"无依据的频率拍脑袋" → 该表剔除重报。
- 边界：禁 sudo、禁改 unit/timer、禁 git add 数据、禁碰 256 的写库表（只读）。

R11 预取：PM-908。

*PM · 2026-12-02 · PM-906 · DS-DE-257 · ~40 表基线 · 扩围+两态实证 · 零写库 · 待执行*

---

## §八 修订令（PM-909 · 2026-12-02）· 基线表增加"消费面"列（用户指令「257改」）

背景：PM 全库读写引用扫描（54 表 × src/web/scripts 三池）发现两类表——**活表**（有真实消费者）与**死表**（零消费者或仅取数脚本自读自写）。新鲜度监控的目标是"保障消费"，对无消费者表设回补告警是伪需求。

修订内容（追加进 §二.1 基线表要求）：

1. **基线表新增两列**：
   - `消费方`：分三档统计读写引用（src=N / web=N / scripts=N），**须排除"唯一读者=写入脚本自身"** 的伪引用（判法：读点文件与写点文件相同或同族归档脚本）——PM 初核矩阵可作起点，执行时自行复核修正，与初核不符处列差异表。
   - `状态`：LIVE（有外部消费者）/ DORMANT（零或伪消费）/ META（元数据表）。
2. **DORMANT 表处置**：**不进** `data_freshness_check` params（不设新鲜度告警），基线表中登记并逐张给去向建议（drop / 归档导出 / 留给策略线待用——只建议，裁定归 PM/用户）。已知 DORMANT 候选（PM 初核，须复核）：announcement_raw、stock_dzjy_detail、stock_gdhq_change、stock_lhb_hm_map、stock_lhb_inst_portrait_daily、stock_lhb_seat_alias、stock_lhb_seat_label_dict、industry_tree、zs_index、stock_consensus_eps、concept_block、concept_membership、stock_industry。
3. **LIVE 全量进监控**：含 6 张停更活表（universe_snapshot、share_capital、stock_xdxr_event、stock_lhb_detail、stock_yjyg_report、stock_st_period 待核）与全部 12-01 绿表——停更中的 LIVE 表按应有频率设阈值，**允许告警现红**（真信号，与 stock_daily 注释里"保留告警交 PM 裁定"同口径）。
4. **特别注记**：stock_l4_fund_flow_eastmoney＝LIVE（web 消费）但写路径 slde094 无 timer（AR-068 悬置）——照常监控；etl_run_log/etl_state/quality_ledger/dirty_data_ledger＝META，监控 updated_at 类列即可。
5. 验收追加：E7 修订为**基线表含消费面两列且 DORMANT 判定逐张有依据**；E9=与 PM 初核矩阵的差异表（无差异写"零差异"）。

（原 §一~§三 其余条款不变；台账 DE-263、R11 预取 PM-908 不变。）

---

## §九 空报驳回（PM-912）：本次"已执行"零产出——交付、取证（data/dsqa→dsde257 空）、DE-263 全无。按原单 §一自 restart，与 256 解耦可先行（基线调研只读，不等 256）。无交付件不落"已派发→执行中"状态变更。
