# 复核报告 · DS-QA-264 · 独立复核 DS-DE-293（六大数据源补齐）

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 18:33 +0800
复核对象：DS-DE-293（索引 #614）交付件 + 取证 `data/dsde293/` + 写前快照 + 库内只读实测
对应复核单：派单-DS-QA-264-独立复核-DS-DE-293-六大数据源补齐-测试质量.md（mtime 2026-12-10 18:16:04 +0800）
本报告 mtime：写入时刻 2026-12-10 18:33 +0800（晚于复核单，满足 R11.1 时序）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发/PM 自述；PM-1263 亲核基线仅作对照。所有数字均由 QA 只读 URI 独立复算或自写脚本得到。

---

## 三层结论

**事实（独立实测可证）**
1. **E1 九表落库（QA 只读复算）**：`QUICK_CHECK=ok`、`query_only=1`；9 表行数 `sector_heat_calendar=131543 / moneyflow_sector=4234 / board_history=231083 / board_calendar=8736 / backtest_equity_snapshot=545 / backtest_equity_monthly=66 / param_scan_results=20 / settings_kv=43 / settings_history=43`，与交付/PM 基线逐表一致；原始 `backtest_equity` 仍为 **0 行**（未冒充）。
2. **E6 既有 58 表零改动（QA 独立全量复算）**：对写前快照 `data/dsde293/snapshots/backup_prod_dsde293_20261210_171050.db` 与当前活库逐表按 rowid 序逐行 sha256（与开发同算法：`repr(tuple(row))` + `0x1e`）比对 → `CHECKED 58 DIFF_COUNT 0 DIFF_SAMPLE [] PRE_DIGEST_MATCH 58`；即 58 张既有表行数与逐行摘要全部一致，写后 67 表 = 58 + 新 9。
3. **只读纪律**：QA 复核前后 `md5sum data/fusiontrader.db` 均 `2bfe5705c132037b8e90a7044e86991a`（未写）；复核期间 `PRAGMA query_only=1`。
4. **E3 审计字段**：QA 查新表列——`sector_heat_calendar` / `moneyflow_sector` / `board_history` / `board_calendar` 均含 `source_tag`/`caliber_note`/`ingested_at`；`backtest_equity_snapshot`/`_monthly` 含 `ingested_at`、`param_scan_results` 含 `source_tag`/`ingested_at`（与 spec 声明一致，部分为附加）；`settings_kv`/`settings_history` 无该三列但 spec 未声明——与端点契约 `data_source_spec.json` 的字段清单一致。
5. **E2 端点未改**：`git status --short -- web/server.py` **零输出**（工作区无改动）；QA 实跑既有端点返回与先前基线一致：`/api/market/stocks?group=up` total=993、`/api/live/trades` count=433、`/api/sector/quad` count=31、`/api/backtest/parameter-grid` count=20。
6. **E4 限流/告警**：`data_source_spec.json` 含 `429`(2)、`冷却/cooldown`(各 6)、`alerts.jsonl`、`degrade`(14)、`limit`(12)、`每日`(2) 等契约；`data/daily_chain/alerts.jsonl` 244 行；`env | grep NOTIFY_CMD` = 0（不外发，仅文件）。
7. **E5 六件非拷贝**：`交付-` / `变更清单-` / `魔改补偿-` / `审计留痕-` / `日志规范-` / `布防方案-` / `数据源补齐-` 各首行为独立标题（非派单件拷贝），全部在位。
8. **E6 回测重算**：`data/dsde288/s3_threshold_equity.json` 483 点，首点 `2024-11-04/100000.0`、末点 `2026-10-30/110945.7957`；QA 只读查 `backtest_equity_snapshot` 中 `source='dsde288_artifact_full_curve'` **483 行**、首行同点位，逐点对拍一致。
9. **缺口未造数**：QA 查 `sqlite_master` 中 `message_holders_ticker` / `kth` 相关表均 **0 张**；spec 的 `gaps` 段逐项登记二者为「缺失 / 外部源不可达 / 显式空态、禁画假线禁填 0」，符合派单 §三「缺口标注 + 优雅降级、不因缺口本身判 FAIL」。未发现造数 / 静默填 0 / 改动既有表 / 篡改既有端点返回。

**推断（基于事实的分析，非实测结论）**
1. 主库 md5 写前 `e7303825…`（WAL 未 checkpoint）与写后 `2bfe5705…`（checkpoint 后）差异属 WAL 状态差异；派单 §三已明确以「写前快照 vs 写后活库逐表逐行 sha256」为权威比较，QA 独立全量复算差异 0，故不判 FAIL。
2. 部分新表审计字段少于三列系 spec 声明范围不同，非契约违背；`settings_kv` 有自己的 `source_file`/`source_md5` 血缘字段。
3. 新表仅供只读消费，既有指标/信号/回测计算路径未改；本单未写接口代码（7 个契约待开发接入），属派单 §五既定边界。

**未知（未实测/不在本单范围）**
1. 7 个新端点契约尚未接入（`kth`、`moneyflow/sector/daily`、`board/*`、`backtest/equity/monthly`、扫描扩展、`settings/kv` 等）——本单按派单只固化数据源，接入归后续开发单。
2. `stock_industry.sw_l1` 快照 12-06 与 `daily_market_cap` 逐日的归属漂移、`stock_l4_fund_flow_eastmoney` 仅 05-11 起覆盖——交付已写入 `caliber_note`，端点侧展示归后续接入。
3. 用户视觉确认 / PM 结案签字属结案判据，非 R11 范围；本复核不代签 PM close。

---

## 一、判据逐条（E1~E6）

| 判据 | 结论 | 关键独立实证 |
|---|---|---|
| E1 六源九表落库 | PASS（含 2 缺口如实） | 9 表行数逐表复算一致；spec 对账；kth/message_holders_ticker 缺口登记、未造表 |
| E2 改造路径不回头 | PASS | `web/server.py` git status 零改动；既有端点 993/433/31/20 与基线一致 |
| E3 参数与内容准确 | PASS | 审计字段与 spec 一致；source_tag/caliber_note 随行；既有审计/日志格式未改 |
| E4 性能与降级 | PASS | spec 含 429/冷却/限额/degrade；alerts.jsonl 244 行；NOTIFY_CMD 未配置不外发 |
| E5 六件交付落盘 | PASS | 7 件首行独立标题、非拷贝、全部在位 |
| E6 回归与重算 | PASS | 58 既有表逐行 sha256 差异 0；quick_check=ok；483 点 artifact 逐点一致；参数扫描端点可读 20 格 |

**功能缺陷**：无阻断级缺陷。

---

## 二、红线与约束（独立复核）

**红线逐条（R1–R12 + R11.1）**：R1 通过（无造数/无填充；缺口如实标注、原始 backtest_equity 0 行）/ R2 通过（N/A，无滑点配置改动）/ R3 通过（N/A）/ R4 通过（未动 `indicators/`）/ R5 通过（口径未漂移，逐行 sha256 零差异；无第三套复权口径）/ R6 通过（N/A）/ R7 通过（取证齐全、可复跑）/ R8 通过（N/A）/ R9 通过（N/A，未发起回测/信号；已平仓重建与 n_unfilled 如实）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 18:33 > 派单 18:16:04）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀正确）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合（未改技术栈/存储口径/指标模块；来源标记齐；未引入规范外依赖）。**约束违反：0 条。**

**数据抽查**：QA 独立复算 9 表行数 + 58 表逐行 sha256（全量）+ 审计列 + 写前/活库对照 + md5（6+ 项），未发现填充/造数/既有表改动。
**指标抽查**：新表均为数据层只读聚合，未动指标计算；`src/indicators/`、`src/factors/` 零改动。
**口径校验抽查**：483 点 artifact 与落库逐点一致；20 格参数网格与既有端点一致；58 表摘要零差异。

**产品视角评审**：是否符合产品定义：是（六大数据源按契约固化落库，缺口标注+优雅降级）；业界最佳实现对照：【适配】写前一致性快照 + 逐表逐行 sha256 对账 + 行级血缘字段；易用性/可用性：达标（审计可回溯、缺口不静默、既有端点零回归）。

---

## 结论

**PASS（放行）** —— E1~E6 全过；9 表行数与契约一致，既有 58 表逐行摘要零差异，缺口 2 项按派单标注不判 FAIL；红线 0 触碰、约束 0 违反；未发现造数 / 静默填 0 / 既有表改动 / 端点返回篡改。

**登记项（不阻断）**：
1. 主库 md5 前后差异系 WAL checkpoint 状态差异，权威比较为逐表逐行 sha256（QA 独立复算差异 0）。
2. 7 个新端点契约待后续开发接入；kth 点位 / message_holders_ticker 外部源不可达，已登记缺口。
3. `sw_l1` 归属漂移与资金流 05-11 起覆盖已写入 `caliber_note`，端点侧须随行展示 asof。
4. 新表审计字段范围以 spec 声明为准（部分表仅 ingested_at / source_tag）。

本复核**不代签 PM close**、不改索引/流水/台账主表；QA 仅自落回执与本报告、追加 QA-256 回合。

---

## 附录：命令与输出（独立复跑原文摘录）

```
$ md5sum data/fusiontrader.db   # QA 复核前后
2bfe5705c132037b8e90a7044e86991a  data/fusiontrader.db   (前)
2bfe5705c132037b8e90a7044e86991a  data/fusiontrader.db   (后)

$ .venv/bin/python -c "…只读 URI 9 表复算…"
QUICK_CHECK ok / query_only 1
sector_heat_calendar 131543   moneyflow_sector 4234   board_history 231083
board_calendar 8736   backtest_equity_snapshot 545   backtest_equity_monthly 66
param_scan_results 20   settings_kv 43   settings_history 43   backtest_equity 0

$ .venv/bin/python -c "…写前快照 vs 活库 58 表逐行 sha256…"
CHECKED 58 DIFF_COUNT 0 DIFF_SAMPLE []
PRE_DIGEST_MATCH 58

$ git status --short -- web/server.py → (零输出)
$ curl 各端点 → market/stocks up total=993 / live/trades 433 / sector/quad 31 / parameter-grid 20
$ spec 关键字计数 → 429:2 冷却:6 cooldown:6 alerts.jsonl:1 degrade:14 limit:12 每日:2
$ env | grep -c NOTIFY_CMD → 0 ;  data/daily_chain/alerts.jsonl 244 行
$ sqlite_master like '%message_holder%' / '%kth%' → 0 / 0
$ artifact 483 点首/末：2024-11-04/100000.0 → 2026-10-30/110945.7957；DB artifact 行 483，首行同点位
```

**QA 改动文件清单**：新增本报告；`orchestrator/v1/sessions/qa/DONE_DS-DE-293.md`；台账 QA-256 回合；`data/dsqa264_existing_digest.txt`（QA 独立 58 表摘要复算输出）。未改代码/交付件/索引/流水；未 commit/push（归 PM 结案人统一提交）。
