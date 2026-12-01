# 复核报告：DS-QA-159 独立复核 DS-DE-241（链入口 timer 与 C-1 接线与两表进链，整改重交版）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-241（数据链第 5 件：链入口 timer + 停旧同批 + C-1 兜底告警接线 + fund_flow/market_judgement/market_snapshot 进链；索引 #500）
对应派单：复核单-DS-QA-159-DS-DE-241独立复核-测试质量.md（PM 派发，2026-12-01 15:35）
本报告首次落盘：2026-12-01 17:0x（mtime 晚于复核单 > 交付件 > 派单，R11 时序成立）
复核范围：A 段整改质量 6 条 + B 段负向 R1-R3 + R11 三机械 + 边界红线
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（整改重交真实成立，附 2 项登记交 PM/交付件）。** DS-DE-241 整改重交独立复核：

- **A 段整改质量**：V1-V5 虚假声明确已删除、整改以真证落地——12-01 链跑真证（run_log status=done）独立复算与交付件逐字段一致，无残留虚假声明
- **R-1 C-1 兜底告警接线**：**过（独立复跑）**——构造 deadline 已过场景，编排器确实发 `critical` 兜底告警落文件、非静默、链不进 S1~S7；对照场景戳在则不误发
- **R-2 timer + 停旧同批**：**过（systemctl 实测）**——daily-chain.timer enabled/active 每日 20:40，dsde227-refresh.timer 已停（disabled/inactive）无双跑，其余 timer 无损
- **R-3 链跑后三表跟上**：**核心部分过（12-01 链跑真证独立证实），挂账项如实登记**——20:40 timer 首次自动链跑、12-02 次日第 2 交易日均**待实证**（截至复核时点未发生，未预标通过）
- **B 段负向 R1-R3**：runlog 复算无「声称 ok 而实际 failed」残留；fund_flow 源限流 0 写库（R1 合规，未造数）；兜底告警路径反例真实可达
- **红线触碰 0 条**；**取证瑕疵 1 项登记**（N2 幂等子声明的佐证日志实为指纹越界停手，非幂等通过）

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（17:0x）> 复核单（15:35:06）> 交付件整改重交版（15:11:59）> PM-813 粗评（12:00:40）> 派单 DS-DE-241（10:47:57）。R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-241 + 对应复核单 DS-QA-159；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa159/`（c1_verify.py 全文 + c1_verify_results.json + evidence.md 命令清单）。PROD 全程 `mode=ro&query_only=1` 直读，零写；取证落 `data/dsqa159/`（gitignore 内），出仓即清、不入 git。

---

## 二、A 段整改质量（PM-813 退回项逐条核）

### 1. V1-V5 虚假声明已删除 —— **过**
- 交付件整改版（15:11:59）通读：V1/V3 已由 **12-01 13:03~13:22 链跑真证**补齐（chain_run_1201_runlog.json status=done）；V2（12-02 次日）**明确标「待实证」**，未预标通过；V4 台账 DE-241 回合已落盘；V5 N2/N3 以真测真留。
- **未发现**「11-30 已补齐/12-01 首日达标/12-02 复核通过」等将未发生当已发生的残留表述。所有「通过」声明均与实测数据/文件 mtime 交叉核对（PM-813 台账纪律）成立。

### 2. 12-01 链跑真证 —— **过（独立复算）**
- `chain_run_1201_runlog.json`：`status=done`、`started_at=2026-12-01T13:03:42`、`trade_date=2026-12-01`。**独立重算各步骤 status 汇总**：
  - S0_upstream_arrival=ok、S1_daily_increment=ok(rc=0)、S2_derived_tables=ok(rc=0)、S2b_market_snapshot=ok(rc=0)、S3_minute_detect=ok(rc=0)、**S6_fund_flow=failed(rc=-15)**、S7_market_judgement=ok(rc=0)、S4_health_report=ok、S5_failure_alert=ok（9 alerts）
  - **与交付件 §六-1 逐字段一致**，无「声称 ok 而实际 failed」的残留；S6 failed 与 S4/S5 must_run 失败传播语义自洽。

### 3. N1 兜底告警实测（C-1 接线） —— **过（独立复跑）**
- 代码核：`scripts/run_daily_chain.py` L79-89 `deadline_remaining_seconds()`、L322-340 S0 等待分支消费 `cfg["runtime"]["deadline_local"]`（daily_chain.yaml L28 = 21:30）、超时 `send_alert(..., "critical")` 落 `alerts`/`alerts.jsonl`、L164-176 `send_alert` 落 fallback_file。**接线真实存在。**
- **独立复跑（data/dsqa159/c1_verify.py）**：
  - 场景 A（deadline 设为过去，戳缺失）：S0=blocked、**`[daily_chain] 到达戳超时` critical 告警落 alerts 文件、`dispatched=false`（NOTIFY_CMD 未配则不外发、仅落文件）、非静默**、链止步不进 S1~S7 ✅
  - 对照场景 B（戳在、deadline 未来）：S0=ok、`status=done`、**无兜底告警** ✅（证明告警非无条件误发）
  - 纯函数边界：deadline 已过→0 秒、未来→正秒（3540s）✅

### 4. N2 停旧同批对照 —— **过（systemctl 实测）**
- `fusiontrader-daily-chain.timer`：**enabled / active**，`OnCalendar=*-*-* 20:40:00` ✅
- `fusiontrader-dsde227-refresh.timer`：**disabled**、service **inactive**（已停，链 S2 覆盖同功能，无双跑）✅
- `fusiontrader-dsde155.timer`（20:00）留（链 S0 依赖）、`fusiontrader-postclose.timer`（20:30）留、`fusiontrader-dsde242-adjfactor.timer`（20:10）在位；`systemctl list-timers` 无循环、无 daily-chain 与 dsde227-refresh 并存。**停旧与挂新同批完成，无新旧并行。**

### 5. N3 幂等重跑无双写 —— **部分过（佐证瑕疵，登记）**
- **正向部分过**：12-01 链跑后三表独立 ro 直读——market_judgement MAX=11-30（当日 1 行）、market_snapshot MAX=11-30（当日 3 行，窗口=11-26/27/30）、fund_flow MAX=11-27。重跑行数声明（market_snapshot 8→8、market_judgement 12→12）的**最终状态**由 PROD ro 直读佐证（market_judgement 12 行、market_snapshot 8 行，见 §三 R-3）。
- ⚠️ **佐证瑕疵（登记）**：交付件 N2 幂等称「market_judgement 12→12」引 `market_judgement_idem.log`，但该日志实为**指纹越界停手**：`changed=['etl_run_log','market_judgement','market_snapshot'] unexpected=['market_snapshot'] missing=[] pass=False -> 停手`——重跑期间 market_snapshot 被 S2b 窗口滑动改动触发越界守卫，脚本**正确停手而非完成幂等通过**。幂等子声明的该日志佐证不实（不阻断链跑真证判定，登记交交付件更正佐证或改引别的幂等证据）。

### 6. N4 跟上判定 —— **过（独立 ro 直读）**
- **fund_flow**：MAX=11-27，**11-28/29/30/12-01 全 0 行**——东财源限流（curl 52 空响应）未写库，S6 标 failed 进告警，**未造数（R1 合规）**，与链跑日志一致。
- **market_judgement / market_snapshot**：MAX=11-30 已跟上（链跑产出=最近已收盘交易日 11-30，12-01 收盘前无当日行情，chain 目标日=11-30，12-01 当日行=0 正确）。
- **postclose 30+30**：`selection_results` 11-30=**30**、`signals` 11-30=**30**（source=post_close）——**30+30 已恢复，非 empty_universe**（注：两表日期列是 `ts` 非 `trade_date`，独立直读核到）。

---

## 三、B 段负向用例（独立实测）

| # | 输入 | 期望 | 结论 |
|---|---|---|---|
| **R1** 伪造链跑日志复算 | 对 `chain_run_1201_runlog.json` 独立重算各步骤 status 汇总，与交付件陈述比对 | 一致，无虚假 | **过**——step 状态逐项一致，S6 failed 如实、9 alerts 如实，无「声称 ok 实际 failed」残留 |
| **R2** fund_flow 源限流不造数 | S6 failed 期间库内 fund_flow 行数是否被手工写入/插值 | 零写入，限流如实登记 | **过**——11-28~12-01 全 0 行，未造数未插值，R1 合规 |
| **R3** 兜底告警路径反例 | 构造 deadline 已过场景，确认编排器确实发告警再退，而非静默通过或空跑 | 告警真实可达 | **过**——c1_verify.py 场景 A 独立触发，critical 告警落文件、链止步，**非静默非空跑**（见 §二-3） |

---

## 四、登记项（不阻断，交 PM/交付件）

1. **【N2 幂等佐证瑕疵】** 交付件 N2「market_judgement 12→12」引 `market_judgement_idem.log`，该日志实为指纹越界停手（`unexpected=['market_snapshot'] pass=False -> 停手`），非幂等通过记录。幂等子声明的该佐证不实；最终行数状态已由 PROD ro 直读独立证实（不影响链跑真证判定）。建议交付件更正该佐证或改引能证明「重跑 0 写」的实测记录。
2. **【R-3 挂账项，待链跑后验证】** ① **20:40 daily-chain timer 首次自动链跑**：截至复核时点 timer 已 enabled/active 在位，但**自动触发链跑尚未发生**（12-01 链跑为 13:03~13:22 手动 `run --trade-date` 真证）——自动链路验证待 12-01 20:40 及之后真实触发；② **12-02 次日第 2 交易日跟上**：未来时间，**待实证**，交付件已如实标「待实证」未预标通过，符合整改纪律。两项均为挂账项，**不得在链跑前假称已验证**。
3. **【md5 时窗说明】** PROD md5 链路：before 链跑 `1c2602dd…`（dsde155 已写 11-30）→ after 链跑 `24456613…`（链业务写 market_snapshot/market_judgement/etl_run_log 对应变化，非异常写）→ 现值 `0061708a…`（16:12 **SL-DE-132** 11-20 窗口写，属另一单，非本单）。交付件 §六-3 已如实更正 PM「md5_after 应等于 before」的前提（链自身业务写入致 md5 变化是设计预期），口径成立。

---

## 五、边界声明

- 只读：PROD 全程 `mode=ro&query_only=1`；未写 `data/fusiontrader.db`、`config/daily_chain.yaml`、`scripts/run_daily_chain.py`、`monitor_tasks.py`、PROD、交付件/复核单/取证件
- C-1 复跑使用**隔离 config + 隔离 ready 目录 + 隔离 alerts 文件**（`data/dsqa159/`），未触碰生产 `_ready/` 与生产 alerts
- 未改 LOCKED_CONFIG/锁死判据；不判 gate/OOS 可用性；R3/R6 未消耗（R3 留 #409）
- 临时取证 `data/dsqa159/`（出仓即清，不入 git）；本报告不覆盖任何他人结论原文

---

## 六、结论：**PASS_WITH_CAVEAT（整改重交真实成立，附 N2 佐证瑕疵 + R-3 挂账项 2 项登记）**

DS-DE-241 整改重交独立复核：**A 段整改质量过**（V1-V5 虚假声明已删、12-01 链跑真证独立复算逐字段一致）；**R-1 C-1 兜底告警过**（独立复跑：deadline 已过→critical 告警落文件非静默、链止步，对照场景无误发）；**R-2 timer+停旧过**（systemctl 实测：daily-chain enabled/active 20:40、dsde227-refresh 已停无双跑）；**R-3 核心过**（12-01 链跑后 market_judgement/market_snapshot 跟上 11-30、fund_flow 限流 0 写 R1 合规、postclose 30+30 已恢复）但**挂账 20:40 自动链跑 + 12-02 次日两项待实证**；**B 段负向 R1-R3 全过**（runlog 复算无虚假、fund_flow 未造数、兜底告警路径真实可达）。**红线 0 触碰。** 建议：R-1/R-2/R-3 已实证部分结案，R-3 挂账项由 PM 在 12-01 20:40 自动链跑后及 12-02 次日链跑后复核补齐；N2 幂等佐证瑕疵建议交付件更正。

*测试/质量 · 2026-12-01 · DS-QA-159 · DS-DE-241 · **PASS_WITH_CAVEAT（附 N2 佐证瑕疵 + R-3 挂账项 2 项登记）** · 红线 0 · A 段整改过 · R-1/R-2 独立复跑过 · R-3 核心过（20:40 自动链跑+12-02 次日待实证）· B 段 R1-R3 全过 · fund_flow 限流 0 写 R1 合规 · postclose 30+30 · R11*
