# 交付：DS-DE-257 · 全量数据表新鲜度监控（基线扩围与告警实证）

- 线别：系统线 · 角色：数据工程 · 索引 #536 · 派单 PM-909 · 修订 §八 PM-909 · 续令 PM-912（§九 空报驳回重启）
- 执行范围：以派单 §一~§五 + §八 修订令为限；零 gate / 零 admission / 零 R3/R6 消耗
- 台账回合：**DE-263**（落盘前 `grep -c 'DE-263'`=0 自证；DE 段水位 DE-269）

## 〇、执行摘要

| 项目 | 结果 |
|---|---|
| 基线扩围 | `data_freshness_check.params.tables` 从 3 表 → **24 表**（21 新增 LIVE + 3 原存量），YAML 语法校验 OK |
| 扩围后 --once | **EXIT=0 · 0 崩溃**（0 Traceback/Exception）· 24 表全出状态：**5 CRITICAL / 16 WARNING / 3 INFO** |
| 两态告警实证（§二.3） | 收紧 daily_market_cap 容忍 3→1 → **CRITICAL**（滞后2>容忍1）→ 还原 3 → 回基线 **WARNING**（critical 清除）——两份输出落取证 |
| UI 贯通（§二.4） | in-process 调 `monitor_tasks()` / `monitor_data_freshness()`：data_freshness_check 条目 present（level_dist critical=271/warning=215/info=163），表级聚合 **26 条（24 表 + 2 rt 心跳）全可见** |
| 零写库（§二.5） | fusiontrader.db md5 `9d341f23…` **与 C 批交付后完全一致**（size 4,124,704,768 同），WAL checkpoint(0,0,0)、-wal=0 ——自 12-02 C 批后零字节变化，本单未写库 |
| 告警结论 | 真信号 5 CRITICAL（disclosure_schedule 232.9h / l4_fund_flow 滞后4 / dzjy_factor 滞后11 / gdhq_factor 滞后11 / industry 滞后16）+ 16 WARNING（多为滞后2 日线类 + 事件驱动自然滞后） |

## 一、路径与基线说明（§一 · 先看路）

- **检查器**：`scripts/monitor_tasks.py` `_table_freshness`（L584-657）。纯日期列（len 8/10）→ 工作日滞后判级（≤1=info / ≤容忍=warning / >容忍=critical）；datetime 列 → 小时龄判级（>容忍+24h=critical / >容忍=warning / ≤=info）。
- **配置**：`config/monitor_tasks.yaml` `data_freshness_check.params.tables`（§二.1 频率×缓冲，学 dsde118 192/216 教训）。
- **扩围口径**：仅 LIVE 全量进 params；DORMANT 13 不进（§八）；META 4 不进（改心跳口径，见 §六）；策略线/静态/排除表零越权不动（§二.5）。

## 二、基线表全量（§八 · 含消费方 + 状态列；本单实证值）

> 状态列：全部 24 表 = **LIVE**（§八.4 override：stock_l4_fund_flow_eastmoney 虽 R7 列 DORMANT，因 web 消费 + AR-068 悬置，**照常监控 = LIVE**）。
> 消费方列 = curated 判定（R7：固定脚本路径引用 src:11/scripts:146 不计真实消费者，按业务消费域给档）。
> 级别/滞后 = 2026-12-03 10:20 扩围后 `--once` 实测。

| # | 表名 | 日期列 | 阈值 | 状态 | 消费方 | 最新 | 滞后/age | 级别 |
|---|---|---|---|---|---|---|---|---|
| 1 | stock_disclosure_schedule | as_of | 192h | LIVE | scripts(DSDE118)+监控自身 | 2026-11-23 17:27:09 | 232.9h | **CRITICAL** |
| 2 | stock_l4_fund_flow_eastmoney | trade_date | 3日 | LIVE | web(AR-068)+scripts | 2026-11-27 | 滞后4 | **CRITICAL** |
| 3 | stock_dzjy_factor | trade_date | 3日 | LIVE | src(因子)+监控自身 | 2026-11-18 | 滞后11 | **CRITICAL** |
| 4 | stock_gdhq_factor | change_date | 3日 | LIVE | src(因子)+监控自身 | 2026-11-18 | 滞后11 | **CRITICAL** |
| 5 | stock_industry | snapshot_date | 9日 | LIVE | scripts(行业)+src(行业中性) | 2026-11-11 | 滞后16 | **CRITICAL** |
| 6 | stock_daily | trade_date | 2日 | LIVE | src(复权/选股/因子)+scripts+监控自身 | 2026-12-01 | 滞后2 | WARNING |
| 7 | daily_market_cap | trade_date | 3日 | LIVE | scripts(市值)+src(因子) | 2026-12-01 | 滞后2 | WARNING |
| 8 | market_judgement | trade_date | 3日 | LIVE | src(判断模型)+scripts | 2026-12-01 | 滞后2 | WARNING |
| 9 | market_snapshot | trade_date | 3日 | LIVE | scripts(盘中快照)+src | 2026-12-01 | 滞后2 | WARNING |
| 10 | stock_lhb_detail | trade_date | 3日 | LIVE | scripts(龙虎榜)+src | 2026-12-01 | 滞后2 | WARNING |
| 11 | stock_lhb_seat | trade_date | 3日 | LIVE | scripts+src | 2026-12-01 | 滞后2 | WARNING |
| 12 | stock_lianban | trade_date | 3日 | LIVE | scripts(连板)+src | 2026-12-01 | 滞后2 | WARNING |
| 13 | stock_limit_up | trade_date | 3日 | LIVE | scripts(涨停)+src | 2026-12-01 | 滞后2 | WARNING |
| 14 | stock_zhaaban | trade_date | 3日 | LIVE | scripts(炸板)+src | 2026-12-01 | 滞后2 | WARNING |
| 15 | stock_st_history | trade_date | 3日 | LIVE | scripts(ST)+src | 2026-12-01 | 滞后2 | WARNING |
| 16 | stock_pead_factor | announce_date | 15日 | LIVE | src(因子)+监控自身 | 2026-11-18 | 滞后11 | WARNING |
| 17 | stock_yjkb_report | announce_date | 60日 | LIVE | scripts(快报)+src | 2026-11-06 | 滞后19 | WARNING |
| 18 | universe_snapshot | rebalance_date | 30日 | LIVE | scripts+guard+src(实时管线) | 2026-11-20 | 滞后9 | WARNING |
| 19 | share_capital | change_date | 100日 | LIVE | scripts+src(复权/admission) | 2026-11-11 | 滞后16 | WARNING |
| 20 | stock_st_period | ann_date | 30日 | LIVE | scripts(事件)+src | 2026-11-03 | 滞后22 | WARNING |
| 21 | factor_validation_results | decision_date | 30日 | LIVE | src(因子验证)+监控自身 | 2026-11-20 | 滞后9 | WARNING |
| 22 | macro_indicator | as_of | 3日 | LIVE | scripts(宏观)+监控 | 2026-12-02 | 滞后1 | INFO |
| 23 | stock_xdxr_event | latest_announce_date | 15日 | LIVE | scripts(除权)+src(复权) | 2026-12-02 | 滞后1 | INFO |
| 24 | stock_yjyg_report | announce_date | 30日 | LIVE | scripts(预告)+src | 2026-12-02 | 滞后1 | INFO |

## 三、告警行为实证（§二.3 · 两态留痕）

- **受试表**：`daily_market_cap`（基线 WARNING，滞后 2 工作日）。
- **第一态·收紧**（`max_age_days` 3→1）：`--once` → **CRITICAL** `表 daily_market_cap.trade_date 最新=2026-12-01（滞后 2 个工作日，容忍 1）`（含表名+滞后量）✅
- **第二态·还原**（1→3）：`--once` → 回基线 **WARNING** `…（滞后 2 个工作日，容忍 3）`，**critical 已清除**，全表状态与基线完全一致 ✅
- 两份输出：`data/dsde257/twostate_tighten_critical.md`（8,837 B）/ `twostate_restore_baseline.md`（8,845 B），均 0 崩溃。
- **实证后配置已还原**：yaml 临时改动残留检查 = 0，24 表条目，daily_market_cap/macro_indicator 阈值回 3。
- **技术发现（如实）**：检查器对纯日期列硬置 info 下限 `lag≤1`（L633-634，DS-DE-154 去噪音）——**健康表（滞后1）仅收紧阈值不会误报 critical**，此为防伪告警正确行为；故两态实证选择基线 WARNING 表（滞后2）作为受试，收紧→critical→还原→基线全程留痕。

## 四、UI 贯通（§二.4 · in-process 验证，禁改前端）

- 端点函数调用（`web/server.py` `monitor_tasks()` + `monitor_data_freshness()`，in-process，无前端改动）：
  - `/api/monitor/tasks` 聚合中 **data_freshness_check 条目 present**：`passed_count=163 / failed_count=486 / level_dist={critical:271, warning:215, info:163} / latest_status=false`（当日多轮 --once 累计）——**新表告警在聚合条目可见** ✅
  - `/api/monitor/data_freshness` 表级聚合：**26 条**（24 表 + rt:trade_date + rt:write_delta），级别分布 `{warning:16, info:5, critical:5}`，24 表全部可见且级别与 --once 一致 ✅
- 取证：`data/dsde257/ui_inprocess_verify.md`（2,129 B）。

## 五、零写库自证（§二.5 · 全程 mode=ro）

| 时点 | md5 | size |
|---|---|---|
| C 批交付后（2026-12-02） | `9d341f23e43186352200bb5f31a0d11d` | 4,124,704,768 |
| 本单取证时（2026-12-03 10:31） | `9d341f23e43186352200bb5f31a0d11d` | 4,124,704,768 |

- **md5 完全一致 / size 完全一致** → 自 C 批后 fusiontrader.db 零字节变化，**本单未写库**（且此期间无其他进程写 fusiontrader.db）。WAL checkpoint(TRUNCATE)=(0,0,0)，-wal=0。
- 唯一配置变更：`config/monitor_tasks.yaml`（监控参数，非库写，属本单扩围目标）。
- 取证：`data/dsde257/md5_zero_write.md`。

## 六、分类对账（§八 · DORMANT/META/策略线/排除 不进 params）

- **DORMANT 13**（R7 判定·零/伪消费者·不进 params）：announcement_raw / stock_lhb_hm_map / stock_lhb_inst_portrait_daily / stock_lhb_seat_alias / stock_lhb_seat_label_dict / industry_tree / zs_index / stock_consensus_eps / concept_block / concept_membership（+ R7 列表含 stock_l4_fund_flow_eastmoney 但 **§八.4 override 转 LIVE**，见 §二 #2）。
- **META 4**（改心跳口径·不设 max_age）：data_source_registry(updated_at) / ft_column_comment(as_of) / dirty_data_ledger(ts/trade_date) / etl_state(updated_at)。
- **策略线排除**（§二.5 零越权·本单不动）：selection_results / signals / backtest_results / backtest_trades / backtest_equity / backtest_unfilled / custom_factor_registry 等。
- **静态/结构**：zs_index / industry_tree / concept_block / concept_membership / stock_lhb_seat_label_dict / stock_lhb_hm_map（纯结构表，无业务时效性）。

## 七、三必答

- **数据口径声明**：未动——本单零写库（md5 证明），仅监控参数配置变更（24 表扩围 + 阈值），无任何表数据写入/删除/重建/ALTER。
- **指标来源声明**：未动——`src/indicators/` 与盘后/实时管线零改动；本单不触及 R4/R5 口径。
- **未成交/未执行记录**：不涉及——无回测/信号/交易。

## 八、交付硬自检三行（PM-892 定版）

1. **交付件**：`虚拟团队/流转/交付-DS-DE-257-…-数据工程.md`，首行「# 交付：DS-DE-257」✅；stat mtime 晚于派单/续令 ✅
2. **取证**：`data/dsde257/` 追加 `baseline_expanded_once.md`(8,844) + `twostate_tighten_critical.md`(8,837) + `twostate_restore_baseline.md`(8,845) + `ui_inprocess_verify.md`(2,129) + `md5_zero_write.md`(672)——**逐文件非零**（0 字节文件=0）；库 md5 前后对照（§五）✅
3. **关键验收命令原样输出**：`完成: 31/53 通过`（退出码 0）· 0 Traceback/Exception · `表 daily_market_cap.trade_date 最新=2026-12-01（滞后 2 个工作日，容忍 1）`(CRITICAL) / `…容忍 3`(WARNING) · md5 `9d341f23…`(前后一致) ✅

## 九、遗留与风险

1. **5 张 CRITICAL 真信号**（disclosure_schedule 232.9h / l4_fund_flow 滞后4 / dzjy_factor 滞后11 / gdhq_factor 滞后11 / industry 滞后16）：非本单写库范围（本单零写库），**交 PM 裁定**是否派补数单（如 l4_fund_flow 滞后4 为 AR-068 悬置所致，industry 滞后16 为周频 11-11 后未刷新）。
2. **16 WARNING**：多为滞后 2 工作日（12-01 日线类，12-02/12-03 落库待跑）与事件驱动自然滞后（yjkb 19 日/快报季、st_period 22 日）——属正常节奏，非停更；持续观察。
3. **R7 勘误**：consumer_matrix 固定脚本引用（src:11/scripts:146）不计真实消费者，LIVE/DORMANT 判定以业务消费域为准（详见 `data/dsde257/consumer_scan_summary.md`）。
4. **检查器 info 下限**（纯日期列 lag≤1）：健康表不会因阈值收紧误报 critical（DS-DE-154 去噪音设计）——两态实证受试表选基线 WARNING 的原因，已留痕。

## 十、边界

- 状态：**交付件已落盘，待 PM 受理检查→粗评**。本单零写库零代码改动 → 公共条款 §四 无写库变更（不触发 R11）；配置改动（monitor_tasks.yaml 扩围）为监控参数，属本单目标。索引 #536 状态行与变更流水由 PM 本线追加，数据工程不改主表。
- 代码改动：无（未新增/修改脚本）；`config/monitor_tasks.yaml` 扩围（监控参数，已跟踪文件）。
- 未碰：派单文件、unit/timer、sudo、§二.5 排除清单、git add 生产数据、256 写库表（全程只读）。

*数据工程 · 2026-12-03 · DE-263 · DS-DE-257 · 待 PM 受理*
