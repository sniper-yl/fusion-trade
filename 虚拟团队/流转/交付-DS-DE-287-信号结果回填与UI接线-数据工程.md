# 交付：DS-DE-287

**任务名**：信号结果回填 + siglib UI 接线（原型 bt:siglib 图 + pill 条 + 命中率 KPI + 8 列台账，PM-1117 派单，索引 #590）
**线别**：系统线（单号 `DS-DE-287`，角色段 `DE` 与数据工程匹配；未收他线单）
**交付日期**：2026-12-07
**交付人**：数据工程

---

## 【交付】三必答

### 改了什么

**代码/脚本（git 改动文件清单，仅本单新增/修改；不含他单在办改动）**

| # | 文件 | 改动 |
|---|---|---|
| 1 | `src/data/storage.py` | signals 表 `CREATE` 扩列 7 列 + `migrate_schema` 幂等 `ALTER TABLE`（仅扩列，**不动既有 8 列**）；新增列：`outcome` / `fwd_ret_5d` / `fwd_ret_10d` / `signal_price` / `cur_price` / `batch` / `data_date` |
| 2 | `scripts/dsde287/backfill_signal_outcomes.py`（新增） | 幂等回填脚本：复用 `src/trades/logger.py` 既有 `_calc_subsequent_returns` + `_signal_price`（前复权 `apply_hfq`，R5 同基准，**不新造口径**）；写库前 `db_snapshot.snapshot(keep=2)`；**数据不足→NULL（R1 不造数）**；outcome 按原型 SG2 口径；取证落 `data/dsde287/` |
| 3 | `scripts/dsde287/siglib_shot.mjs`（新增） | Playwright 实测脚本（siglib 子页截图 + 文案 + console + R-C1 + KPI/表格结构检查） |
| 4 | `web/server.py` | `/api/signals` 补返回回填字段（`outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch`；`data_date` 既有）+ `summary`（5日命中率 `hit_rate_5d` / 平均5日收益 `avg_fwd_ret_5d` / 卖出正确率 `sell_correct_rate` / 卖飞率 `sell_fly_rate` + `n_total/n_judged/n_fwd5`，**NULL 不参统计**）；既有字段不动 |
| 5 | `web/src/components/BacktestView.tsx`（siglib 分支） | 原型对齐：**pill 条**（累计信号 · 买入/卖出/持有方向 chips 点击筛选 · 导出 CSV；原型「关联龙虎榜/批次 LGB-T5」chips 无对应库内数据，如实不展示）；**命中率 KPI**（4 项实算 + 口径脚注 + 已判定/全表 N + 数据日期）；**信号台账 8 列**（日期/代码名称/方向/依据批次/信号价/现价/5日收益/结果；行点击→个股抽屉）；**bt:siglib fwdhist** ECharts 5日前向收益分布直方图；缺失显示「—」/「数据不足」不填 0；**R-C1：`confidence` / `trigger_factor` / `position_suggestion` 研究结论字段不上前台** |
| 6 | `config/daily_chain.yaml` | 新增 `S_backfill_signal_outcomes` step（`type=command`，`cmd=python scripts/dsde287/backfill_signal_outcomes.py`，`depends_on=[S1_daily_increment]`，`must_run=false`）——**裁定挂 daily-chain**（派单 §一.3 授权数据工程裁定；幂等；避让窗口与顺序由链调度；**本单不装/不改 systemd timer，sudo 不可用**；仓库配置已改、生产链部署待 PM） |
| 7 | **数据库 `data/fusiontrader.db` signals 表** | `ALTER TABLE` +7 列；**存量 345 条**（派单撰写时登记 315，立单后实际 345；全表处理无遗漏）回填。**库改动不入 git**；写库前快照 `data/dsde287/fusiontrader_before_dsde287_*.db`（`db_snapshot.py` sqlite backup API 在线一致快照，`keep=2` 轮转，`quick_check=ok`，每份约 4.48 GB；派单要求 `.bak` 备份流程，按仓库硬规矩 3 走 `db_snapshot.py` 而非 cp/shutil） |

### 怎么验收

```bash
# 1. 扩列 + 回填（幂等，可重跑）
.venv/bin/python scripts/dsde287/backfill_signal_outcomes.py
#    快照 → schema_after / backfill_stats / sample_rows / md5_before_after

# 2. 代码
cd web && npm run build            # tsc --noEmit && vite build → EXIT=0

# 3. 端点（uvicorn web.server:app）
curl -s http://127.0.0.1:8789/api/signals | python3 -m json.tool | head -60
curl -s "http://127.0.0.1:8789/api/signals?date=2026-11-02"

# 4. siglib UI（Playwright）
node scripts/dsde287/siglib_shot.mjs   # → data/dsde287/siglib.png + siglib_text.txt

# 5. 取证逐文件非零
wc -c data/dsde287/*
```

### 自查结果

- 脚本二次执行**幂等**：run2 全部 345 行 UPDATE 为等值，db+wal+shm 三哈希 before/after 完全一致；**SQLite 等值 UPDATE 零落盘**（独立 scratch 副本实验：等值→不变、改值→变，已清理）
- 数据层核验（`data/dsde287/verification.txt`）：①**原 8 列既有行 0 改动**（写库前快照 ATTACH 逐字段比对）；②**无造数**（`fwd_ret_5d=0` 精确0行；`outcome` 非空而 `fwd5` 空矛盾行=0；独立重算 `id=1 / id=13` 逐位吻合 `match=True`；未出现 NULL→0）；③`batch` 0 非空（**库内无批次表，如实 NULL**）；④15 列 = 原 8 + 新 7
- UI 核验（Playwright + 端点实测）：console errors=0；KPI「5日命中率/平均5日收益/卖出正确率/卖飞率」在位；表格 8 列 + 真实回填值在位；方向 chips / pill / 导出CSV / 抽屉 / fwdhist 结构在位；**R-C1 禁字段未露**；`npm run build` **EXIT=0**（仅既有 chunk 体积 warning）
- 端点实测：`/api/signals` `summary = {n_total:345, n_judged:14, n_fwd5:14, hit_rate_5d:0.5, avg_fwd_ret_5d:0.017153, sell_correct_rate:null, sell_fly_rate:null}`；`items` 含新字段；`/api/signals?date=2026-11-02` 14/14 有回填，outcomes=命中×7 + 未定×7
- `migrate_schema` 幂等重跑无报错；`storage.py` 新库 `CREATE` 与既有库 `ALTER` 两路一致

### 数据口径声明（本轮是否动过数据清洗/填充逻辑？动了什么、是否打标记）

- **仅扩列 + 回填新列，不改既有 8 列、不动复权口径**（AGENTS 硬规矩 11；派单 R3；原型 `apply_hfq` 前复权既有口径，不引第三套）
- `fwd_ret_5d` / `fwd_ret_10d`：信号日（`ts[:10]`）起**前复权 5/10 个交易日收益**（`_calc_subsequent_returns`；相对信号日/其后首个交易日收盘；**跨除权窗口 `apply_hfq` 换算、R5 同基准**）；后续交易日真实收盘或 `adj_factor` 不足→**NULL，不填 0、不插值、不造数（R1）**
- `signal_price`：信号日及之前最近交易日**前复权收盘**（`_signal_price`；原实现无数据时返回 `0.0`，见遗留说明 4）。**本表实测：全部行 `signal_price` 均有真实价、无 `0` 无 `NULL`**；未擅自改 logger.py 的返回行为、未落库编造价格（R1）
- `cur_price`：**回填基准日现价**（前复权），`data_date = MAX(trade_date)`；**每日链运行时会随 `data_date` 前进而刷新**（幂等重算）。本表实测无 `0` 无 `NULL`
- `outcome`：仅在 `fwd_ret_5d` 非空时给值；值=命中/未命中/未定（详见下方裁定）；NULL=数据不足
- `batch`：**留 NULL 如实，不硬凑**（库内无批次表；原型"批次 LGB-T5"无落点）
- `data_date`：回填基准日（ISO `YYYY-MM-DD`）
- **不做任何行情前向填充 / 财务填充；不触碰 `filled` 标记；不修改 signals 既有行内容**

### 指标来源声明（本轮是否动过指标计算？盘后与实时是否已同步）

- **未动任何指标计算/因子/阈值/权重/复权口径**；**不单边更新指标**；盘后与实时无双管线变更；R4 不适用
- 新增的是 signals **结果回填列 + 事实型 KPI 聚合**（SQL `SUM/AVG` over 已回填事实；NULL 不参统计），不是新指标口径
- KPI 口径（原型 SG2 行 1247 核验 + 派单 §一落地；详见下方「裁定」）

### 未成交/未执行记录

- 本单不涉及交易/回测/信号生成/下单；未成交/未执行记录 **N/A**
- 派单 §一.3「窗口避让 20:00~21:30 主链」：本次手动回填在**窗口外**执行（22:3x）；脚本注释已登记；daily-chain step 依赖 S1 在链窗口执行，**未改动其它链时段**
- **不碰在办 074/075 视图分支结构；不碰 075 在办单库副本**；web/src 改动**只**接 siglib 数据；工作区其余改动属他单在办（一树多单）
- 未 commit/push（PM 结案提交；已避免 `git add .` / `git add -A`；未改动任何派单文件；派单文件一个字不改）

### 遗留/风险

1. **当前可判定样本薄**：345 条中 `fwd_ret_5d` 已回填 14 条；仅 `2026-11-02` 的 hold 信号有 5 日前向数据；其余：信号日后无足够真实交易日（11-30/12-01/12-03/12-04）或信号日晚于 `stock_daily` 最新日（12-05~12-07，TDX 未同步；最新 `trade_date=2026-12-04`）或 `adj_factor` 不足→NULL。**KPI 现基于 14 条样本（hit_rate_5d=50%），统计意义有限；随每日链回填 + stock_daily 推进自动改善**。卖出正确率/卖飞率目前 `null`（全表无 `sell` 信号可判定；不编造）
2. **hold 信号 outcome 口径裁定（待 PM 确认）**：原型 SG2「前向+3% 计命中」为通用口径，但原型 chips 只含买入/卖出；本单全表可判定信号恰为 `hold` 类。我按 SG2 **通用前向收益口径**（fwd5≥+3%→命中 / fwd5≤-3%→未命中 / 区间外→未定）判定 hold，**未另造 hold 阈值；属数据工程在派单留白处的裁定，请 PM 确认**。`卖出正确率/卖飞率`仅统计 `signal_type='sell'`
3. **outcome ±3% 阈值来源**：派单要求「阈值口径须检索业界/项目既有定义后定，无依据标未查证·待核，禁拍脑袋」。**项目既有**核验：仓库无既有命中阈值；**原型** `fusiontrader-prototype-v8-advisor.html` SG2 明列「命中=前向+3% / 卖出正确=跌>3% / 卖飞=卖出后5日仍涨」（示意值与口径分离：R4 要求示意数字不抄，但口径脚注是结构定义）。**+3% 取自原型 SG2 既定口径，数值实算非照抄示意数**；请 PM 确认是否与外部业界基准对齐（未做外网检索，本环境离线；标注「未查证·待核」待 PM 裁）
4. **`_signal_price` 无数据返回 `0.0`**（logger.py:161 既有行为）：本单未修改 logger.py；落库前未额外过滤 `0.0`。**本表实测所有信号日均有真实前复权收盘、未触发**；若未来某信号代码无任何历史数据，可能落 `0.0` 而非 NULL。**请 PM 确认是否另单改 `_signal_price` 返回 None（不在本单白名单内）**。也可在本回填脚本加 `sp if sp > 0 else None` 防线——但那与"复用现有函数、不新造口径"的指令张力，留待裁定
5. **`batch` 无数据源**：库内 55 表无批次表；原型"批次 LGB-T5"无落点；留 NULL（派单 §一.4 许可：无批次表不硬凑）
6. **原型 chips 未接**：关联龙虎榜 / 批次 chips 与"累计信号 1,284 · 近90天 128"示意数**不硬凑**；LHB 仅 `stock_lhb_detail` per-code 端点，无聚合端点；本单白名单仅含 signals 端点；若要补，请另立单
7. **回填触发已裁定挂 daily-chain**（`S_backfill_signal_outcomes`, `must_run=false`, `depends_on=S1_daily_increment`），**仓库配置已改，生产 systemd 链部署需 PM/sudo**；本环境 `sudo -n` 不可用。脚本每日对全表幂等重算；cur_price/fwd 窗口随 `data_date` 前进而变化，属预期刷新
8. **未见视觉渲染**：截图 `data/dsde287/siglib.png` 已落盘；但我（本会话）**无图像输入能力**，未做视觉逐像素核验；UI 结论依据 Playwright 渲染后文案 + console + 结构断言，截图请 PM 在浏览器打开核看
9. **未跑生产 daily-chain 实链**；仅脚本直跑 + 构建 + 端点 + Playwright；不碰 19:30~21:30 主链窗口
10. **md5 取证口径**：本库 WAL 模式；"md5 前后对照"采用 db+wal+shm 三哈希；**run2 等值 UPDATE 零落盘**为幂等实证；**run1 写入**以读回分布 + 独立重算 + 写库前 snapshot + 快照逐字段比对为证（单 md5 主文件在 WAL 下会误判，已修正脚本取证口径并实证）

---

## 二、数据层详细实测

### 扩列后 schema（15 列；原 8 不动 + 新 7）
```
id, ts, code, signal_type, confidence, trigger_factor, position_suggestion, source,  ← 原 8
outcome, fwd_ret_5d, fwd_ret_10d, signal_price, cur_price, batch, data_date        ← 新 7
```
真实输出见 `data/dsde287/schema_after.txt`。

### 回填统计（真实输出）
```
[info] signals 总行数=345 回填基准日=2026-12-04
[calc] 完成 345 行：{'命中': 7, '未命中': 0, '未定': 7, 'NULL': 331}
[outcome 分布] [(None, 331), ('命中', 7), ('未定', 7)]（fwd_ret_5d NULL=331）
```
真实输出见 `data/dsde287/backfill_stats.txt`。

### 抽样
```
id=1  sz.000001 hold 信号价 11.54 现价 12.19 fwd5 +0.030329 fwd10 +0.065858 outcome 命中      data_date 2026-12-04  ← id=1 样本
id=13 sz.000001 hold 信号价 11.54 现价 12.19 fwd5 +0.030329 fwd10 +0.065858 outcome 命中      data_date 2026-12-04
id=14 sh.600000 hold 信号价 10.06 现价 10.41 fwd5 +0.003976 fwd10 +0.071571 outcome 未定      data_date 2026-12-04
```
独立重算 `id=1/id=13` 逐位 `match=True`；11-02 14 条：命中/未定各 7；真实输出见 `data/dsde287/sample_rows.txt` / `verification.txt`。

### 写库前快照 + md5
```
[db_snapshot] 快照生成 fusiontrader_before_dsde287_*.db (4,477,050,880 B) quick_check=ok  keep=2 轮转
md5 pair (db+wal+shm) run1 ...（见 data/dsde287/md5_before_after.txt）
run2 before == run2 after （幂等零落盘实证）
```
**快照前后对照**：快照（写库前，已完成扩列、未回填）vs 现库，**原 8 列既有行 0 改动**；**只新增 7 列值**；未改任何既有数据。

---

## 三、UI 详细实测（Playwright + 端点）

```json
GET /api/signals
{ "count": 30, "data_date": "2026-12-07", "data_date_lag": 0,
  "summary": { "n_total": 345, "n_judged": 14, "n_fwd5": 14,
               "hit_rate_5d": 0.5, "avg_fwd_ret_5d": 0.017153,
               "sell_correct_rate": null, "sell_fly_rate": null } }
```
```json
GET /api/signals?date=2026-11-02
{ "count": 14, "non_null_fwd": 14, "outcomes": ["命中","未定",...×14],  ← 命中7 + 未定7
  "sample": { "code": "sz.000001", "signal_type": "hold", "signal_price": 11.54,
              "cur_price": 12.19, "fwd_ret_5d": 0.030329, "outcome": "命中" } }
```

Playwright 断言（console errors=0 / KPI / 表格 / R-C1 / 结构全过）真实输出见 `data/dsde287/siglib_text.txt`；截图 `data/dsde287/siglib.png`。

---

## 四、裁定登记（派单未精确指定处的执行裁定，供 PM 复核）

1. **存量行数**：派单记 315，实际回填 345（立单后新增；以执行时刻全表为准；dispatch 与 PM-1117 登记系撰写时点数值）
2. **outcome 口径**：±3% 阈值取原型 SG2 既定口径（命中=前向+3% / 卖出正确=跌>3% / 卖飞=卖出后5日仍涨）；**hold 按通用前向收益口径**；**未从外网检索业界基准，标注待 PM 确认**；**未拍脑袋**（有据=项目原型+派单指向）
3. **回填触发**：挂 daily-chain `S_backfill_signal_outcomes`（幂等，must_run=false，避让窗口由链调度）；**不新装 systemd timer**（sudo 不可用）；生产部署待 PM
4. **cur_price/data_date**：cur_price=回填基准日前复权现价；data_date=回填基准日=stock_daily MAX(trade_date)（本次 2026-12-04）；每日链运行随日期前进自动刷新
5. **source vs batch**：台账「依据批次」列取 `source`（如 post_close）；`batch`（LGB-T5 批次）库内无表，NULL 如实；UI 表格「依据批次」呈现 `source`，抽屉另示 `batch` NULL

## 五、R11 状态

本单属「有代码改动 + 写库变更」→ **必派独立复核**。派单预取 **DS-QA-236**；结案预取 PM-1118。本交付件**不是** `复核报告-*.md`；我不判 gate；**`复核报告-*.md` 我一个字节也不能写（R11）**。

## 六、取证清单（`data/dsde287/`，逐文件非零；snapshot db 不入 git）

1. `schema_after.txt` — 扩列后 15 列
2. `backfill_stats.txt` — outcome 分布 / NULL 计数 / 回填基准日 / 总行数
3. `sample_rows.txt` — 5 条真实抽样
4. `md5_before_after.txt` — db+wal+shm 三哈希 run2 幂等对照 + snapshot 路径
5. `verification.txt` — 原 8 列零改动 / 无造数 / 独立重算 / batch / 列数
6. `api_signals.json` — `/api/signals` 真实响应
7. `siglib.png` — siglib 子页截图（留证；本会话无法自读图像）
8. `siglib_text.txt` — 渲染后文案快照
9. `fusiontrader_before_dsde287_*.db` ×2 + `-wal` + `-shm` — 写库前安全快照（`db_snapshot`, keep=2 轮转, quick_check=ok）

> 📌 提示词见会话正文（派单已落盘；本单提示词不写进交付件）

---

*数据工程 · 2026-12-07 · DS-DE-287 交付（信号结果回填 + siglib UI 接线）· 待 PM 受理 + R11 预取 DS-QA-236*
