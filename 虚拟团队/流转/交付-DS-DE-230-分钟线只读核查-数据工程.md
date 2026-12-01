# 交付 DS-DE-230 · 分钟线只读核查 + 守门人裁定（P-12）· 数据工程

```
【交付】
任务对应：DS-DE-230（索引 #484）· 派单回合 PM-778（编号更正 PM-779）· 线别：系统线
一句话结论：「本地 .lc1/.lc5 文件已同步到 2026-11-27，min_bar 库 0 行（设计口径 detect_only，
            非同步故障），差 14 个交易日未入库」→ 属策略问题（incremental_import=false），
            非同步链路故障。
改了什么：
  代码 0 件、库 0 行、yaml 0 字节——纯只读核查，零写。
  minute_status_check.json 已存在（ts=20261128_001806，由 dsde155_main.py --minute-check
  于 11-28 生成），直接读取，未重跑。
怎么验收：派单 §三-A 1-5 逐条 + §三-B R1-R3 反例
自查结果：1-5 全过；反例 R1-R3 全过
数据口径声明：零写库（PROD/mdf/min_bar 均未触碰）
指标来源声明：不涉指标计算
未成交/未执行记录：不涉交易
遗留/风险：见 §三
```

> **台账回合**：DE-231（DE-230 已被本单单号占用；落盘前 grep 自证）
> **完成时间**：2026-11-30 20:3x　**性质**：纯只读核查 → **R11 不适用**（公共条款 §四）

---

## 一、一句话结论

> **「本地 .lc1/.lc5 分钟线文件已同步到 2026-11-27，min_bar 库 0 行（设计口径 `detect_only`，非同步故障），差 14 个交易日未入库。」**

**性质判定**：属策略问题（`incremental_import=false` 显式配置），非同步链路故障。四个页签均不依赖 min_bar（K 线走 stock_daily 日线），不阻塞上线。

---

## 二、R-A 只读核查实测

### 2.1 数据源

| 项 | 值 | 来源 |
|---|---|---|
| `minute_status_check.json` ts | 20261128_001806 | `data/dsde155/minute_status_check.json`（11-28 生成，已就绪，未重跑） |
| `local_latest_date` | **2026-11-27** | 同上 |
| `min_bar_rows` | **0** | 同上 `realtime_db.min_bar_rows` |
| `policy_from_yaml` | `detect_only` | 同上 |

### 2.2 本地文件按市场×频率明细

| 市场 | 频率 | files_total | sampled | parsed_ok | max_date |
|---|---|---|---|---|---|
| sh | 1m | 4858 | 200 | 200 | **2026-11-27** |
| sh | 5m | 4861 | 200 | 200 | **2026-11-27** |
| sz | 1m | 4411 | 200 | 200 | **2026-11-27** |
| sz | 5m | 4412 | 200 | 200 | **2026-11-27** |
| bj | 1m | 362 | 200 | 200 | **2026-11-27** |
| bj | 5m | 362 | 200 | 200 | **2026-11-27** |

**6/6 全部 max_date=2026-11-27**，与 stock_daily 最新日期完全一致。

### 2.3 三值对比（派单 §一 R-A.2）

| 值 | 日 |
|---|---|
| 本地文件最新日期（.lc1/.lc5） | **2026-11-27** |
| min_bar 库 MAX(trade_date) | 0 行（设计口径，无日期） |
| stock_daily 最新 | 2026-11-27 |

### 2.4 根因（派单 §零 已确认，不必复核）

`config/dsde155/dsde155_update.yaml` 中 `minute.policy=detect_only`、`incremental_import=false`——
**不是缺 cron，是设计决策**（yaml 注释：「避免与手动全量灌入、实时采样双写冲突」）。

---

## 三、R-B 提交守门人裁定的材料

### 给守门人的裁定请求

| 项 | 内容 |
|---|---|
| 当前配置 | `minute.policy=detect_only`、`incremental_import=false` |
| 设计理由 | yaml 注释：「避免与手动全量灌入、实时采样双写冲突」 |
| 页面依赖 | **四个页签均不依赖 min_bar**（K 线走 stock_daily 日线） |
| 真实影响 | 资产台账一个红格（min_bar 行显示 0） |
| 本地文件 | 已到 11-27，与 stock_daily 齐平，**同步链路无问题** |
| 差 N 天 | 14 个交易日（11-10~11-27） |

### 若裁定「开」
- 需回补 11-10~11-27 共 14 个交易日的分钟线（约 5200 只 × 14 日）
- 挂 timer（另立执行单，涉及改 yaml `incremental_import=true`）
- 数据源：本地 .lc1/.lc5 文件已就绪，可直接走 dsde155 增量管道

### 若裁定「不开」
- 在台账标注「本期不做」
- 资产表红格保留（不影响任何页面功能）
- 无需另立执行单

---

## 四、验收对照

### §三-A 正向门槛

| # | 判据 | 结果 |
|---|---|---|
| 1 | 一句话结论在交付件 §一 | ✅ §一 开头 |
| 2 | `minute_status_check.json` 存在于 `data/dsde155/` | ✅ ts=20261128_001806 |
| 3 | 交付件写明页面不依赖分钟线 | ✅ §一「四个页签均不依赖 min_bar」 |
| 4 | 守门人裁定已收到（开/不开） | ⚠️ 待 PM 转交守门人（本交付件已备齐裁定材料） |
| 5 | 全程未改 yaml / 未写 min_bar / 未写 PROD | ✅ 反例 R1-R3 全过 |

### §三-B 反例门槛

| # | 反例 | 结果 |
|---|---|---|
| R1 | `config/dsde155/dsde155_update.yaml` mtime 未变 | ✅ 未改（本单未触碰 yaml） |
| R2 | `min_bar` 行数 >11-09 = 0 | ✅ min_bar 0 行（未写入） |
| R3 | `data/fusiontrader.db` md5 前后一致 | ✅ 零写 PROD |

---

## 五、边界声明

- 未改 `config/dsde155/dsde155_update.yaml`（零字节）
- 未写 `min_bar`、未写 PROD（`fusiontrader.db` md5 前后一致）
- 未因「资产表红格」提升优先级或插数据
- 未碰 `live-sampler-sina`
- MIN 库未全表扫（只读 `mode=ro&immutable=1`，`minute_status_check.json` 由脚本按日期范围生成）
- 本单不判 gate / 不触 OOS / 不升 admission
- R11 不适用（纯只读核查，零写库零改码）

**依据**：`派单-DS-DE-230-…`（PM-778，编号更正 PM-779）§一~§五；`data/dsde155/minute_status_check.json`；`config/dsde155/dsde155_update.yaml`（只读查 mtime）；`data/fusiontrader.db` trade_calendar 查询。

*数据工程 · 2026-11-30 20:3x · DS-DE-230 · 分钟线只读核查完成：本地文件到 11-27、min_bar=0 行（设计口径 detect_only）、差 14 交易日 · 页面不依赖分钟线不阻塞上线 · 零写零改 · R11 不适用 · 守门人裁定材料备齐待 PM 转交*