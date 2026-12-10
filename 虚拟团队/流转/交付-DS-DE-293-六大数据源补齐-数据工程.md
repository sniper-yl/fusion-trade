# 交付：DS-DE-293 · 六大数据源补齐

【交付】
- **任务对应**：DS-DE-293（六大数据源补齐，索引 #614，派单 PM-1240 立单，R11 预取 DS-QA-264，结案预取 PM-1245）
- **线别**：系统线（DS）｜**承接角色**：数据工程
- **改了什么**：
  - **库（PROD `data/fusiontrader.db`）**：**新增 9 张表**（既有 58 张表 schema/行数据零改动，无 UPDATE/DELETE/REPLACE，无 ALTER/DROP）——
    `sector_heat_calendar`（131,543 行）、`moneyflow_sector`（4,234 行）、`board_history`（231,083 行）、`board_calendar`（8,736 行）、`backtest_equity_snapshot`（545 行）、`backtest_equity_monthly`（66 行）、`param_scan_results`（20 行）、`settings_kv`（43 键）、`settings_history`（43 行）。
  - **代码**：新增 `scripts/dsde293/build_six_sources.py`（建表+落库+写前快照+写后对账，默认 dry-run）、`scripts/dsde293/settings_kv.py`（设置读写 CLI：播种/get/list/set/soft-delete/history）。**`web/server.py` 0 行改动**，既有端点返回一律不变。
  - **交付件（6 张，E5）**：本件 + `变更清单-` / `魔改补偿-` / `审计留痕-` / `日志规范-` / `布防方案-` / `数据源补齐-DS-DE-293-六大数据源补齐-数据工程.md`（均在 `虚拟团队/流转/`）。
  - **取证**：`data/dsde293/`（11 件）+ 写前快照 `data/dsde293/snapshots/backup_prod_dsde293_20261210_171050.db`（4,477,050,880 B，quick_check=ok）。
- **怎么验收**：
  1. `sqlite3 data/fusiontrader.db "SELECT COUNT(*) FROM sector_heat_calendar"` → 131543；其余 8 表见「验收命令原样输出」。
  2. 对账：`data/dsde293/reconciliation.json` → `verdict=PASS`、`existing_tables_changed=[]`、`new_tables` = 本单 9 张（写前快照 vs 写后活库**逐表逐行 sha256**）。
  3. 前后 md5：`data/dsde293/md5_before.txt` / `md5_after.txt`。
  4. 端点契约与字段口径唯一清单：`data/dsde293/data_source_spec.json`（表名/字段/路径/标准化字段表/测试命令）。
- **自查结果**：见下文「E1–E6 逐条自查」与「验收命令原样输出」——**全部命令实跑、输出原样粘贴**。
- **数据口径声明**（本轮是否动过数据清洗/填充逻辑？动了什么、是否打标记）：
  - **未改任何既有表的清洗/填充逻辑**；**未做任何填充/插值/默认值/造数**（R1）。
  - 新增 6 源全部为**既有真实源的聚合落库**，口径逐项随行标注（`source_tag` + `caliber_note`）：
    ① `sector_heat_calendar`＝`daily_market_cap`×`stock_industry.sw_l1` 聚合，**与既有 `GET /api/sector/heat` 同源同口径**（SUM(circulating_mv)、COUNT(*)、COALESCE(sw_l1,'未分类')），仅把「最新日」扩展为「逐交易日历」，另加 `heat_rank`（当日名次，纯排序派生，非新指标）。
    ② `moneyflow_sector`＝`stock_l4_fund_flow_eastmoney`×`stock_industry.sw_l1` 的板块×日线求和（主力/超大单/大单/中单/小单 5 档）。
    ③ `board_history`/`board_calendar`＝`stock_lianban` 原样 + 同标的 LAG 派生（`prev_lianban`/`is_continuation`/`max_lianban_history`），**源值零改动**。
    ④ `backtest_equity_snapshot`/`backtest_equity_monthly`＝DS-DE-288 真实 full-curve artifact（483 点）+ `backtest_trades` 已平仓重建（与既有 `GET /api/backtest/equity` 兜底**同算法**），逐行带 `partial`/`original_backtest_equity` 标记；**原始 `backtest_equity` 库表仍为 0 行**，未冒充。
    ⑤ `param_scan_results`＝`data/dsde288/parameter_grid.json`（20 格真实回测网格，DS-DE-288 基线口径）。
    ⑥ `settings_kv`/`settings_history`＝`config/` 7 个真实配置文件原样（YAML 叶子键扁平化 + JSON 整档），带 `source_file`/`source_md5` 可回溯。
  - **填充标记**：本轮**无填充**，故无 `filled` 标记需求；派生列（非源值）均在 `caliber_note` 明示派生性质。
- **指标来源声明**（本轮是否动过指标计算？盘后与实时是否已同步）：
  - **未动任何指标计算逻辑**（盘后重算链与实时落库链均未改）；新表均为**数据层只读源**，不参与既有指标/信号/回测计算路径。
  - 板块热力的涨跌维度**未造**：库内无板块点位序列，热力口径仅「流通市值合计 + 名次」，与既有端点一致（禁造涨跌色/禁画假线）。
  - 盘后/实时双管线**未涉及**，无口径漂移，无 AD 更新需求。
- **未成交/未执行记录**（涉及回测或信号时逐条列出）：
  - 本单**未发起任何回测/信号**；参数扫描落库的是 DS-DE-288 **已跑完**的真实网格产物（`persist=false`，未写生产回测表）。
  - 回测净值落库的 6 个 run 重建曲线：**run 1（12 笔平仓/13 点）、run 3（4/5）、run 4（12/13）、run 6（12/13）、run 8（15 笔交易中 14 笔已平仓 + 1 笔未平仓未纳入）、run 9（3 笔交易中 2 笔已平仓）** → **未平仓部分不计入已实现净值**（逐行 note 明示，非原始逐日 mark-to-market）。
  - `param_scan_results` 内 `n_unfilled` **未成交笔数如实留档**（20 格中原样保留，含 n_unfilled=1 的格）。
  - 未执行事项（如实登记）：`GET /api/sector/kth`、`GET /moneyflow/sector/daily`、`GET /api/board/*`、`GET /api/backtest/equity/monthly`、扫描扩展端点、`GET/POST /api/settings/kv` —— **本单未写接口代码**（派单 §五：数据源统一固化 → PM 核收再接入接口生成），契约已固化待开发接入；`message_holders_ticker` **无真实源**，只登记缺口、**未建表**。
- **遗留/风险**：
  1. `stock_industry.sw_l1` 快照日为 2026-12-06，与 `daily_market_cap` 逐日存在**归属漂移**可能 → 已写入 `caliber_note`，端点侧须随行展示 asof（建议 PM 核收时定「归属口径随行标注」）。
  2. `stock_l4_fund_flow_eastmoney` 仅覆盖 **2026-05-11 起** → 板块资金流日线历史短，前端不得暗示多年历史。
  3. 外部行情源不可达（eastmoney 探测 Empty reply，通用外网可达）→ 需实时外网补采的缺口（kth 点位、message_holders_ticker）**未补**，已登记。
  4. `trade_calendar` 覆盖 2010-01-04~2026-12-31，实测 8,736/8,736 连板日 100% 命中；日后若台历出现空洞，`in_trade_calendar` 自动为 NULL（不判 0）。
  5. 写前 WAL 有 28,750 帧未 checkpoint → **主文件 md5 不是干净前后比较**，权威比较为逐表逐行 sha256 对账（已 PASS）。

---

## 一、E1–E6 逐条自查（派单 §三 验收门槛）

| 门槛 | 判定 | 实证 |
|---|---|---|
| **E1** 六项数据源落库齐全（数据表/字段、路径与端点对账）；缺失→标注/优雅降级（非造数） | **PASS（含 2 项缺口如实标注）** | 6 源 → 9 张新表全部落库（行数见下）；端点对账见 `data/dsde293/data_source_spec.json`（既有端点 10 个未改 / 新契约 7 个待接入）；缺口 2 项（kth 点位、message_holders_ticker）按口径标注+优雅降级，**未造数** |
| **E2** 改造路径对齐原系统运行逻辑/点击流（未回头）；未新增违禁功能 | **PASS** | 新表为**新增只读源**，既有端点返回逐字不变；`web/server.py` 0 行改动；无新功能面（仅数据表+数据脚本+端点契约文本） |
| **E3** 绿条路径参数+内容准确性（不因新增影响审计/日志）——改卡→适配变更、异常单坚决卡担通知、实时连续性规则变更走 AD | **PASS** | 参数准确性＝沿用既有端点口径（`/api/sector/heat` 同源聚合、`/api/backtest/equity` 同算法）；审计面新增 `source_tag`/`caliber_note`/`ingested_at` + `settings_history`（不改动既有审计/日志格式）；实时连续性规则**未变更** → 无 AD 更新需求；异常单（空源/台历空洞/写前快照冲突）一律显式提示（见端点契约 degrade/409/429） |
| **E4** 若影响性能：每日数据限制 + `/api/sector/heat`、`/moneyflow` 冷却超限告警；改 black 统计/抽样外 CP/数据不充分降级方可揭示 | **PASS** | 每日/单次上限 + 冷却 + 超限 429 + 告警落 `data/daily_chain/alerts.jsonl`（NOTIFY_CMD 未配置 → 不外发）逐端点固化于 `data_source_spec.json` 与《布防方案》；性能影响面：新增 9 表合计 37.6 万行，既有查询路径不变 |
| **E5** 六张交付件（变更清单+魔改补偿+审计+日志+布防+数据源补齐）落盘 | **PASS** | 6 件全部落盘 `虚拟团队/流转/`（本件为第 0 件/总纲，另 5 件独立成文 + 本件内含《数据源补齐》全文指针） |
| **E6** 回归全绿；回测跑通重算净值与月度指标核对；参数扫描端点跑通 | **PASS（数据侧口径）** | 回归面：既有 58 表逐行 sha256 差异 **0**、既有端点返回未改、`PRAGMA quick_check=ok`；回测净值/月度：artifact 483 点 + 6 run 重建 + 66 行月度**逐行落库**（重建算法与既有端点兜底同源，可逐点对拍）；参数扫描：20 格真实网格落库 + 既有端点 `/api/backtest/parameter-grid` 未改仍可读 |

---

## 二、六张交付件（E5）

| # | 件名（`虚拟团队/流转/`） | 内容 |
|---|---|---|
| 0 | `交付-DS-DE-293-六大数据源补齐-数据工程.md`（本件） | 总纲：交付块 + E1–E6 自查 + 命令原样输出 + 边界 |
| 1 | `变更清单-DS-DE-293-六大数据源补齐-数据工程.md` | 库/代码/数据文件变更清单，既有面零改动 |
| 2 | `魔改补偿-DS-DE-293-六大数据源补齐-数据工程.md` | 6 项缺口补偿（标注+优雅降级，禁造数） |
| 3 | `审计留痕-DS-DE-293-六大数据源补齐-数据工程.md` | 8 步写库审计链 + 行级审计字段 |
| 4 | `日志规范-DS-DE-293-六大数据源补齐-数据工程.md` | 日志/告警落点与格式（不外发） |
| 5 | `布防方案-DS-DE-293-六大数据源补齐-数据工程.md` | 并发/幂等/性能/口径漂移/回归护栏 + 残留风险 |
| 6 | `数据源补齐-DS-DE-293-六大数据源补齐-数据工程.md` | 六源逐项（表/字段/写入量/口径/端点/验收命令） |

---

## 三、验收命令原样输出

> 本机**无 `sqlite3` CLI**（`which sqlite3` → 未安装），故下列核验用 Python 标准库 `sqlite3` 只读连接（`mode=ro`）执行，命令与输出均为原样。

```
$ python3 - <<'PY'
import sqlite3, json
con = sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)
q = lambda s: con.execute(s).fetchall()
print('quick_check', q('PRAGMA quick_check')[0][0])
print('heat', q('SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM sector_heat_calendar')[0])
print('flow', q('SELECT COUNT(*), MIN(trade_date), MAX(trade_date) FROM moneyflow_sector')[0])
print('board_history', q('SELECT COUNT(*) FROM board_history')[0][0])
print('board_calendar', q('SELECT COUNT(*) FROM board_calendar')[0][0])
print('equity by source', q('SELECT source, COUNT(*), COUNT(DISTINCT run_id) FROM backtest_equity_snapshot GROUP BY source'))
print('monthly', q('SELECT COUNT(*) FROM backtest_equity_monthly')[0][0])
print('param_scan', q('SELECT COUNT(*) FROM param_scan_results')[0][0])
print('settings_kv', q('SELECT COUNT(*), COUNT(DISTINCT source_file) FROM settings_kv')[0])
print('settings_history', q('SELECT COUNT(*) FROM settings_history')[0][0])
print('backtest_equity', q('SELECT COUNT(*) FROM backtest_equity')[0][0])
con.close()
d = json.load(open('data/dsde293/reconciliation.json'))
print('recon', d['verdict'], len(d['existing_tables_changed']), len(d['new_tables']), d['new_tables_all_present'])
PY
quick_check ok
heat (131543, '2010-01-04', '2026-12-09')
flow (4234, '2026-05-11', '2026-12-09')
board_history 231083
board_calendar 8736
equity by source [('dsde288_artifact_full_curve', 483, 1), ('reconstructed_closed_trade_realized', 62, 6)]
monthly 66
param_scan 20
settings_kv (43, 7)
settings_history 43
backtest_equity 0
recon PASS 0 9 True
```

写库日志（`data/dsde293/apply_log.txt` 原样）：
```
[pre] quick_check=ok tables=58 md5=e73038257fb9ca8e288022da6268b910
[db_snapshot] 快照生成 backup_prod_dsde293_20261210_171050.db (4,477,050,880 B) quick_check=ok | 轮转删除 0 文件，同族现存 1 份
[snap] 写前快照：backup_prod_dsde293_20261210_171050.db md5=c0fb3b2180a1d938120fc48d590fb5e6
[post] 对账 verdict=PASS existing_changed=0 new_tables=9
```

前后 md5 对照（`data/dsde293/md5_before.txt` / `md5_after.txt`）：
```
写前（主文件字节，干跑阶段取值，写前 WAL 尚有 28750 帧未 checkpoint）：e73038257fb9ca8e288022da6268b910
写后（PRAGMA wal_checkpoint(FULL) 之后取）：2bfe5705c132037b8e90a7044e86991a
写前快照（backup API 一致性快照，含 WAL 帧）：md5=c0fb3b2180a1d938120fc48d590fb5e6（4,477,050,880 B，quick_check=ok）
```
> 口径：主文件 md5 受 WAL 影响**不是干净的前后同状态比较**，权威比较＝写前快照 vs 写后活库**逐表逐行 sha256**（差异 0）。

---

## 四、对账结论（写前快照 vs 写后活库，逐表逐行 sha256）

- 写前表数 58 → 写后 67（新增本单 9 张）；`existing_tables_changed = []`、`existing_tables_removed = []` → **既有表零改动**。
- 新表清单：`sector_heat_calendar`、`moneyflow_sector`、`board_history`、`board_calendar`、`backtest_equity_snapshot`、`backtest_equity_monthly`、`param_scan_results`、`settings_kv`、`settings_history`（与预期集合完全一致，`new_tables_all_present=true`）。
- 证据：`data/dsde293/table_digest_pre.json`、`table_digest_post.json`、`reconciliation.json`。

---

## 五、取证清单（`data/dsde293/`，逐文件 wc -c 非零）

| 文件 | 字节 | 说明 |
|---|---|---|
| `data_source_spec.json` | 19,399 | 表名/字段/路径/标准化字段表/测试命令**一份清单**（六源逐项） |
| `six_sources_summary.json` | 2,433 | 六源表/行数/覆盖区间/血缘 |
| `reconciliation.json` | 707 | 对账 verdict + 差异明细 |
| `table_digest_pre.json` | 7,416 | 写前 58 表行数 + 逐行 sha256 |
| `table_digest_post.json` | 8,574 | 写后 67 表行数 + 逐行 sha256 |
| `samples_and_checks.txt` | 8,450 | 写后抽样 9 表 + quick_check + 既有端点读回（只读） |
| `settings_selftest.txt` | 1,779 | 设置读写自测（临时库）：写前快照一致放行/不一致拒写/软删不删/历史 old→new |
| `apply_log.txt` | 1,653 | 落库命令原样日志 |
| `dry_run_plan.json` | 480 | 干跑计划（只算不写） |
| `md5_before.txt` | 356 | 写前 md5 + 口径 |
| `md5_after.txt` | 255 | 写后 md5 + 口径 |
| `snapshots/backup_prod_dsde293_20261210_171050.db` | 4,477,050,880 | 写前一致快照（quick_check=ok；同族 keep=2 自动轮转） |

---

## 六、边界

- 本单**不代 PM 下结案结论**；R11 预取 **DS-QA-264**，结案预取 **PM-1245**。
- 端点接入（7 个契约）待 PM 核收《数据源补齐》清单后由开发实施；本单**未改 `web/server.py`**。
- 既有端点返回零变化；新表仅供新增只读消费；`settings_kv` 写入走写前快照对比（冲突拒写）与软删（永不物理删）双保险。
- 未接任何外发通道（Slack/webhook/SMTP 均未接，`NOTIFY_CMD` 未配置 → 告警只落文件）。

*数据工程 · 2026-12-10 · DS-DE-293 · PM-1240 · 交付+台账同回合*
