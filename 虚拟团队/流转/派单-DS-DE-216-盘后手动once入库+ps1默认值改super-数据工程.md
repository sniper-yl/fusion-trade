# 派单：DS-DE-216 · 盘后数据手动 --once 入库 + sync_tdx_to_ubuntu.ps1 默认值改 super

> **单号**：DS-DE-216　**索引**：#448　**台账回合**：待填（派单时锁定）
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：人工补录（R-4 验收）+ Windows 脚本默认值修正　**立单**：2026-11-27 23:3x
> **优先级**：P0（盘后当日入库，tdx 数据已到 Ubuntu 待入库）　**依据**：用户口令“派数据工程手动 --once 入库并验收”

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| **白名单检查** | `grep DS-DE-216 白名单.md` | ☐ 否（本单不在白名单，不触人工读实文件强制） | PM |
| **读索引实行** | `grep -n "#448" 00-任务闭环索引.md` | 最大号 #447（DS-DE-215），取号 #448 | PM |
| **读台账最新回合** | `grep -A 5 "PM-666" 05-台账.md` | DS-QA-126 已采信结案，PM-666 最新 | PM |
| **读交付件/报告 mtime** | `stat` | 本单新立，无已有交付件 | PM |
| **hm_map 专项核查** | `sqlite3 registry hm_map` | 不涉及 hm_map，跳过 | PM |
| **三源一致性** | 索引=台账=交付件/生产库 | ☐ 一致（新单，索引=台账=本派单） | PM |

> **派单人确认**：已完成上述核查，确认三源一致，同意派单。
> **派单人/时间**：PM · 2026-11-27 23:3x

---

## §一 任务目标

今天（2026-11-27，交易日）盘后 TDX 数据已从 Windows 同步到 Ubuntu，但 20:00 的 dsde155 定时器在同步前已跑过并跳过（no-op）。需**人工触发 `dsde155_main.py --once`** 完成日线增量入库，并按 R-4 验收 `rows_inserted` / `db_latest` / 检测提示；同时把 **Windows 本机 `sync_tdx_to_ubuntu.ps1`** 的两个默认值从 `kelvin` 改成 `super`。

## §二 现状与根因

- dsde155 timer 每日 20:00 触发（`fusiontrader-dsde155.timer`），Persistent=true。
- 今日同步在 20:00 后完成，定时器已跑过并 no-op（交易日但同步前无新数据），导致盘后数据未入库。
- `sync_tdx_to_ubuntu.ps1` 两个默认值仍为 `kelvin`，与当前用户 `super` 不符，需修正。

## §三 验收门槛

### §三-A 正向门槛

- [ ] 执行 `.venv/bin/python scripts/dsde155/dsde155_main.py --once`，落 `data/dsde155/` 证据（`daily_result_*.json`、`detect_result_*.json`、`boundary_mtime_*.json`）
- [ ] **rows_inserted**：`stock_daily` 本次新增行数 >0（或如实登记 0，不造数）；日志/JSON 中明确可见
- [ ] **db_latest**：`stock_daily.max(trade_date)` 与本地产物最新日期一致（或差异 ≤1 个交易日，并给出解释）
- [ ] **R-4**：`detect_result_*.json` 中本地最新日期 vs 库内最新日期对比，落后 ≥1 个交易日则提示，并给出处置建议
- [ ] `sync_tdx_to_ubuntu.ps1` 两个默认值 `kelvin` → `super`（Windows 本机，改完回传/通知 PM 确认）
- [ ] 未改业务代码、未装包、不常驻、未写除 `stock_daily`/`dimension` 外的表、未触碰其他计划任务

### §三-B 反例门槛（**必填 ≥3 条**）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | `--once` 在**非交易日**跑 | 必须 `no_op`，不写库，日志落 `no_op_*.json` |
| R2 | `--once` 在本地产物无新数据的交易日跑 | `rows_inserted=0`，不伪造行，检测提示“本地无新增” |
| R3 | `--once` 写库失败（模拟 DB 不可写） | 按 DS-DE-008 六步回滚，不留半完成态，日志留痕 |

> 三条须给出构造 + 输出；交付件另附未覆盖场景清单。

## §四 交付物

| # | 落点 | 性质 |
|---|---|---|
| 1 | `data/dsde155/daily_result_*.json` | 新增（--once 产出，入 git？不—data/ 永不入 git，留本机证据） |
| 2 | `data/dsde155/detect_result_*.json` | 新增（R-4 检测结果，data/ 不入 git） |
| 3 | `data/dsde155/boundary_mtime_*.json` | 新增（边界 mtime 证据，data/ 不入 git） |
| 4 | Windows 本机 `sync_tdx_to_ubuntu.ps1` | 修改（两个默认值 `kelvin`→`super`，非仓库文件，由用户/数据工程在 Windows 侧执行） |
| 5 | 验收结论（交付件注记）：rows_inserted / db_latest / R-4 判据 + 处置建议 | 新增（写入台账/索引注记，不入 git） |

> **data/ 永不入 git**：第 1-3 项为本机证据，不入库；第 4 项 Windows 本机文件，不入仓库；第 5 项写入台账注记。

## §五 执行约束

- ❌ 不改业务代码（`scripts/dsde155/` 内仅运行 `--once`，不修改）
- ❌ 不装包、不常驻、不常驻服务
- ❌ 不写除日线增量入库以外的表（不碰 `min_bar`/`realtime_*` 等）
- ❌ 不触碰其他计划任务（RealtimePoll/DSDE116/DSDE118/DSDE119 一律不动）
- ❌ 不造数（R1）：本地无数据 → 如实登记 `no_data`，不填 0/NULL 占位
- ✅ 允许在非交易日跑 `--once` 验证 R1 反例（无副作用）

## §六 交付物与取证

- `--once` 运行后，`data/dsde155/` 下四类证据 JSON 保留本机，不入 git。
- `rows_inserted` / `db_latest` / R-4 判据写入台账回合 + 索引 #448 注记。
- `sync_tdx_to_ubuntu.ps1` 改完后，用户在 Windows 侧确认两个默认值已为 `super`，并回复 PM。

## §七 零越权边界

- 数据工程只负责 `--once` 入库 + 验收 + ps1 默认值改（Windows 侧需用户配合）
- 不得自行调整 timer 时间、Persistent、或其他单元
- 不得改监控阈值、不得写生产库除 `stock_daily` 外的表

## §八 后续流程

交付 → 通知 PM → PM 验收（核 rows_inserted/db_latest/R-4 + ps1 默认值）→ 当日入库台账/索引注记 → 结案（无需 R11，属人工补录单，但 PM 须核验证据）

## §九 依据

- `scripts/systemd/fusiontrader-dsde155.service/timer`（20:00 触发，Persistent=true）
- `scripts/dsde155/dsde155_main.py --once`（R-1+R-2+R-3+R-4）
- `config/dsde155/dsde155_update.yaml`（`freshness.stale_trading_days: 1`）
- `01-红线与约束.md` R-4（指标计算不得双管线各写一份 / 口径对齐校验）

## §十 Git 结案提交锁定（本单无仓库代码改动，§十 简化）

| 项 | 内容 |
|---|---|
| 线别 | ☐ 协调线（结案人=PM） |
| 预取编号 | 台账下一回合 PM-667 |
| 结案判据 | `--once` 跑通 + rows_inserted/db_latest/R-4 判据到账 + ps1 默认值改 super 确认 |
| 交付物边界 | 无仓库文件入库（data/ 不入 git，ps1 Windows 本机）；结案只写台账/索引注记 |

---

*PM 派单 · 2026-11-27 PM-666 · DS-DE-216 · #448*
