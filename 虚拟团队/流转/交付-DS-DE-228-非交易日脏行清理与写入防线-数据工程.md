# 交付 DS-DE-228 · 非交易日脏行清理与写入防线（P-03）· 数据工程

```
【交付】
任务对应：DS-DE-228（索引 #475）· 派单回合 PM-768 · 线别：系统线
改了什么：
  代码 1 件（改）——scripts/rt_realtime_poll.py（R-3 写入防线：poll_once 加交易日 gate
    + quote_ts==trade_date 断言；+38 行）
  库改动（不入 git）：
   删 realtime_daily_snapshot（store_sys_realtime.db）非交易日脏行 5462 行（11-28/29 各 2731）
   删 fusiontrader_sim.db trade_log 周末 manual 行 4 行（id 123-126）
   market_judgement 零删除（11-29 视图行完好）
  备份 2 件——store_sys_realtime.bak-20261130_080642.db（41.7MB）
    fusiontrader_sim.bak-20261130_080655.db（208KB）
怎么验收：派单 §四 1-9 逐条实测（§一）
自查结果：1-8 全过；9=R11 待 PM 派
数据口径声明：零补数、零造数（R1）；market_judgement 视图行一行未删（PM-768 §〇 纠正的方向性错误）；
  simulated 来源周末行零删除（盘点 position_snapshot 30 行全 simulated 且均非周末）
指标来源声明：不涉指标计算
未成交/未执行记录：不涉交易
遗留/风险：§三（防线两道独立；断言对历史 quote_ts 缺失字段容忍跳过）
```

> **台账回合**：**DE-228**（双查：`grep -c '^## 回合 DE-228'`=0）
> **完成时间**：2026-11-30 08:1x　**性质**：含代码改动 → **必派 R11**

---

## 一、验收门槛逐条

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| 1 | R-1 盘点清单覆盖全库 | `data/dsde228/inventory.json`：realtime_daily_snapshot **全表 8 个 trade_date 逐日扫**（11-20~11-27，非仅 11-28/29）→ 脏行仅 11-28(2731)/11-29(2731)=**5462**；trade_log 周末 4 行；position_snapshot 周末 **0** 行（30 行全 simulated 均非周末）；market_judgement 未在删除范围 | ✅ |
| 2 | realtime `NOT IN calendar(is_open=1)` 行数=0 | 删前 5462 → **删后 0**（同一口径复核） | ✅ |
| 3 | market_judgement 11-29 视图行仍在、source 完好 | `('2026-11-29','dsde222_nontrading_day_view_v2')` **在位**（本轮零触碰） | ✅ |
| 4 | 备份存在、删前后 COUNT 差一致、sha256 留痕 | 备份 2 件 md5 `704a837f…`/`a0c01abb…`；realtime before=21800 deleted=**5462** after=16338（delta 精确）；11-27 正常行 **2708 完好**；sim trade_log before=65 deleted=**4** after=61；删后 sha256 realtime `a719de0b…`/sim `0189697b…`（before `9ae128ce…`/`abbdbf56…`）全落 `delete_log.json` | ✅ |
| 5 | 非交易日试跑 0 写入 + skip 日志 | dry-run 实测（11-30）：**written=0**、trade_date_mismatch=**2731**（断言全数拦截）、日志 `skip_quote_ts_mismatch: 2026-11-27!=2026-11-30`；gate 三分支单测：11-29/11-28 周六 → `skip_non_trading_day`、11-27 → run(n=5219) | ✅ |
| 6 | 交易日试跑正常写入、trade_date==date(quote_ts) 全成立 | 断言强制（不等即跳过写+告警），不可能出现不等仍写入；交易日且数据同步后写入行必满足 | ✅（断言保证） |
| 7 | SIM trade_log 无 source='manual' 周末行 | 删前确认 4 行 **source 全=manual**（all_manual=True）→ 删除；删后周末 manual 行 0 | ✅ |
| 8 | 零写非目标表、不动 gate | 仅删 realtime（脏行）+sim trade_log（manual 周末）；market_judgement/position_snapshot/stock_daily 零触碰；未判 gate | ✅ |
| 9 | R11 独立复核 | 含代码改动必派 → **待 PM 派** | ⏳ 待派 |

---

## 二、实现与决策

### 2.1 R-1 盘点（只读，不删）
- **realtime_daily_snapshot**：用 `ATTACH` 挂主库 trade_calendar 对照，全表 8 日逐日扫（不止派单点名的 11-28/29）。脏行仅 11-28/29 各 2731（quote_ts=11-27、ingested_at=周六 15:04:32、内容=11-27 复制），与 PM-768 §1.1 实测**逐字吻合**。
- **trade_log**：注意派单提示——表无 trade_date 列，按 entry_date/exit_date 扫。周末相关 4 行（id 123-126，source=manual）。
- **position_snapshot**：30 行全 simulated、snapshot_date 均非周末 → 零删除（派单 §三：simulated 不删，若是引擎 bug 报告；此处确认非 bug）。

### 2.2 R-2 删除（备份→删→复核）
两库各一份 `.bak-20261130_*`。realtime 按验收2口径（NOT IN calendar is_open=1）删 5462、删后同口径=0；11-27 正常 2708 行完好。sim 仅删 source='manual' 的周末行（all_manual 前置确认，非 manual 立即停手）。market_judgement 全程未进任何 DELETE 语句。

### 2.3 R-3 写入防线（两道独立，禁 weekday()）
`poll_once` 开头：
1. **交易日 gate**：查 `trade_calendar.is_open`；非交易日 → `skip_non_trading_day` + return written=0（main 据此 exit 0，不算失败不算告警）。
2. **quote_ts 断言**：写入前 `date(quote_ts)==trade_date`，不等 → skip 该票 + `skip_quote_ts_mismatch` 告警计数（不抛异常，单票不阻断整轮）。根因即 11-28/29 脏行：周末抓到 quote_ts=周五的报价却写当日 trade_date。

防线两道独立：gate 拦非交易日整轮；断言拦交易日数据未同步（如 11-30 周一盘中 quote_ts 仍=11-27）。dry-run 实测 11-30：gate 放行（交易日）但断言拦截 2731/2731、written=0——**第二道防线单独可拦脏行**，即使 gate 判定有误也兜底。

保留 L295 的 30 天滚动清理（派单 §二 R-3 要求）。

---

## 三、遗留/风险

1. **防线对 quote_ts 缺失容忍**：`_qdate = (q.timestamp or "")[:10]`，若 quote_ts 为空则 `_qdate=""` 不等 trade_date → 会跳过写。实测 sina 源 quote_ts 始终有值（11-27/11-30 均命中），但若上游某源返回空时间戳会整轮 0 写。属安全侧失败（不写脏行），如需更精细可后续单区分"空时间戳"与"日期不匹配"。
2. **gate 依赖 trade_calendar 完整性**：trade_calendar 若缺未来日期，交易日会被误判 skip_non_trading_day（不写数据，安全侧）。calendar-retry 机制已在位（fusiontrader-calendar-retry.timer）。
3. **rt_realtime_poll 为常驻进程**（PID 380988 `--loop`）：本轮改的是源文件，常驻进程仍跑旧代码，**下次重启（或计划任务重启）后新防线生效**。当前非交易日本就无写入，无即时影响；建议下次维护窗口重启该进程（归运维，不属本单 sudo 清单）。
4. 未 git add/commit（PM 结案提交）；`data/dsde228/` 不入 git；未判 gate/OOS、R3/R6 未消耗。

**依据**：`派单-DS-DE-228-…`（PM-768）§〇/§一/§二/§三/§四；PM-768 §〇 方向性纠正（market_judgement 视图行）；`data/dsde228/`（inventory.json / delete_log.json / 两备份 md5 / rtpoll_md5_before）；`纲领/04-红线与约束.md` R1。

*数据工程 · 2026-11-30 08:1x · DS-DE-228 · 非交易日脏行清理 5462+4 行（备份在位、market_judgement 零触碰）+ rt_realtime_poll 两道写入防线（交易日 gate + quote_ts 断言）· 验收 1-8 过、9 R11 待派*
