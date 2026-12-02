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
