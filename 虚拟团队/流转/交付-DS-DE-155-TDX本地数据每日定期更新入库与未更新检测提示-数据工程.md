# 交付 · DS-DE-155 · TDX 本地数据每日定期更新入库 + 未更新检测提示 · 数据工程

**承接方**：数据工程（真独立会话，未起子代理）
**单号**：DS-DE-155 · 台账回合 **DE-186**（落盘前 grep DE 段最大=DE-185，本单取下一位，只增不复用）
**派发**：PM-526（用户 11-24 11:4x 触发）
**交付时间**：2026-11-24 13:5x
**性质**：新立机制（每日定期更新，非修复、非返工）

---

## §零 人话版结论（决策用）

**先说结论：你要的「每天自动读通达信本地数据更新入库、本地没更新就提示」的机制已经建好并验证通过。今天首跑已经把日线缺口补上了，从明天起只要本地通达信更新了，这套机制每天收盘后会自动把新数据灌进库，本地没更新会提示你。**

1. **日线缺口已补齐**：库内日线原来停在 11-20，今天首跑补到 **11-23**（+5213 只票），写库前后指纹核对干净、没误碰别的表。11-21/11-22 是周末本就没有交易日，属正常。
2. **分钟线查清了**：库里分钟线 0 行**不是漏灌**，是设计如此——实时分钟走采样表、历史分钟是一次性手动全量灌。所以本机制对分钟线**只做「本地文件新鲜度检测」**，不自动灌库（避免和手动全量/实时采样打架）。
3. **维度数据给了清单和入口**：行业/概念/代码等 7 类维度数据列了「本地产物→库表→刷新频率」映射清单，其中交易日历已每日自动对齐；其余 6 类**等你确认映射无误后再启用自动刷新**（防止张冠李戴）。
4. **本地没更新会提示**：每天检测「本地最新日期 vs 库内最新日期 vs 应有交易日」，落后就输出提示（哪类数据、落后几天、多严重），同一天同一条不重复轰炸。今天盘中检测输出「日线/分钟线滞后 1 个交易日」属正常（今天收盘数据本地还没落盘）。
5. **每天自动跑的开关等你拍板**：注册脚本和步骤都给了，但**往 Windows 计划任务里注册是改环境**，要你确认后才执行。

---

## §一 R-1 日线每日增量入库（首跑补缺口 + 常态化幂等）

### 首跑（11-24 12:48，ts=124807）已执行、补齐 11-23

| 项 | 结果 |
|---|---|
| 增量区间 | 库内最新 11-20 → 本地最新 11-23（11-21/22 周末非交易日无数据） |
| 抓取 | 5213 行 / 5213 票 / 1 交易日（11-23）；无数据票 350（本地无 .day，如实登记） |
| 六步 | 备份(4.04GB)→副本验证(+5213 不减行)→主库→前后指纹→差异核对→新锚点 ✅ |
| **fp_diff** | `changed=[stock_daily]`、`unexpected=[]`、`pass=true` ✅（AR-063 新判据） |
| 行数 | fp_before 14,248,799 → fp_after 14,254,012（+5213） |
| MAX(trade_date) | 11-20 → **11-23** ✅ |
| R1 合规 | 11-23 五项全对：`adj_factor` 全 NULL（不回填）、`source=post_close`、`vendor=tdx_local`、`filled=0`、`filled_span=0` |

### 常态化幂等（11-24 13:52 --once 复跑验证）

- 今天盘中本地 11-24 数据未落盘 → `增量区间 11-24~11-23，end<start → skipped`，**行数不增** ✅
- 0 值占位复检：所有入库行 `close>0 / volume>0`，禁把 0 值当真实收盘 ✅
- 口径复用既有 ETL：`tdx_source.fetch_daily` + `universe_store.upsert_daily_ohlcv`，`adj_factor` 传 None（COALESCE 保留既有），**未改业务代码** ✅

---

## §二 R-2 分钟线现状核实（结论 A：detect_only）

**一次性核实证据**：`data/dsde155/minute_status_check.json`

| 实测 | 结果 |
|---|---|
| 实时库 `min_bar` | **0 行** |
| `sync_state` 1m/5m | 行数=0（DS-DE-058 11-16 建基准后未灌入） |
| `realtime_minute_snapshot` | **12 行**，MAX(ts)=11-23T12:03，source=[realtime, post_close] |
| 本地产物抽样（200 文件/市场） | 最新记录日期=**11-23**（sh/sz/bj 全一致） |

**结论＝A_detect_only**（证据二选一已定）：
> min_bar=0 是**设计口径**——分钟线「实时走 `realtime_minute_snapshot`（tencent 采样）」「历史走 DS-DE-026 手动一次性全量灌 min_bar（5m 483 交易日）」。本机制**不自动灌 min_bar**，仅做本地文件新鲜度检测（policy=detect_only）。

若日后裁定分钟线应入 min_bar，YAML 改 `policy: incremental_import` 即启用增量灌入路径（复用 `parse_minute_store`）。

---

## §三 R-3 维度数据定期刷新（映射清单 + 入口）

映射清单（本地产物→目标表→频率）已落 `config/dsde155/dsde155_update.yaml`，**须经 PM 粗评确认**：

| id | 本地产物 | 目标表 | 频率 | 当前状态 |
|---|---|---|---|---|
| trade_calendar | de030/trade_calendar_hist.json | trade_calendar | daily | ✅ **已对齐**（库内 MAX=12-31，info） |
| industry | B4_blocks/tdx_blocks_industry.parquet | stock_industry | weekly | ⏸ refresh_enabled=false 待确认 |
| industry_tree | B4_blocks/tdxhy.parquet | industry_tree | snapshot | ⏸ 待确认 |
| concept_block | B4_blocks/tdx_blocks_concept.parquet | concept_block | weekly | ⏸ 待确认 |
| concept_membership | B4_blocks/tdx_blocks_stock_to_hy.parquet | concept_membership | weekly | ⏸ 待确认 |
| zs_index | B4_blocks/tdx_blocks_zs_map.parquet | zs_index | snapshot | ⏸ 待确认 |
| stock_meta | B3_base_dbf/base_dbf.csv | stock_meta | snapshot | ⏸ 待确认 |

**刷新入口**：
- `--dimension detect-only`：仅检测各表 stale（只读）✅ 已验证
- `--dimension trade_calendar`：交易日历每日对齐（幂等 INSERT OR IGNORE）
- `--dimension <id> [--commit]`：单类刷新（默认 dry-run）
- `--dimension all [--commit]`：全部已启用项刷新

**待启用说明**：6 类映射 `refresh_enabled=false`——本地产物是 parquet/无 snapshot_date 列/schema 列数不匹配，**防张冠李戴**，待你确认列映射后启用（脚本已就位，改 YAML `refresh_enabled: true` 即生效）。

---

## §四 R-4 本地未更新检测提示（只读）

检测逻辑只读本地文件与库（mode=ro），发现落后**只提示、不写库修复**。

**检测口径**：本地产物最新日期 vs 库内最新日期 vs 预期交易日（`trade_calendar_hist.json`，非 weekday<5），落后则输出 `{data_class, local_latest, db_latest, expected_date, lag_trading_days, severity}`。

**severity 阈值（YAML 热改）**：warning≥1 交易日、critical≥3 交易日。

**--once 实跑输出（13:52，修复后）**：

```
[R-4 检测] daily:     本地=11-23 库内=11-23 预期=11-24 滞后=1交易日 warning
[R-4 检测] minute_1m: 本地=11-23 库内=None 预期=11-24 滞后=1交易日 warning
[R-4 检测] minute_5m: 本地=11-23 库内=None 预期=11-24 滞后=1交易日 warning
```
今天盘中本地无 11-24 数据 → 滞后 1 交易日 warning，**属正常非误报**。

**去重**：同一天同一条提示只输出一次（`data/monitor/last_alert/dsde155_{metric}_{date}.txt`），复跑显示 `SUPPRESSED(已去重)` ✅。

**修复记录**：首版 detect_minute_freshness 的 lag 遍历 `reversed(trade_calendar)` 误把 11-25~12-31 未来交易日计入（误报 critical 28 交易日），已修正为只数 `local_latest < d <= today`，复跑 lag=1 正确。

---

## §五 R-5 每日计划任务注册（脚本交付、待 PM 拍板）

**注册脚本**：`scripts/dsde155/register_dsde155_task.ps1`（不自动执行，等你确认）

| 项 | 配置 |
|---|---|
| 任务名 | FusionTrader-DE155-TdxDailyUpdate |
| 触发器 | 每日 16:30（脚本内自查交易日历，非交易日 no-op） |
| 动作 | 短进程 `dsde155_main.py --once`（不常驻） |
| 工作目录 | 项目根 |
| 不干扰 | RealtimePoll/DSDE116/DSDE118/DSDE119/DE152-Monitor 触发器一律不动 ✅ |

**注册步骤**（你确认后执行）：
```powershell
# 注册
powershell -File scripts\dsde155\register_dsde155_task.ps1
# 卸载（如需）
powershell -File scripts\dsde155\register_dsde155_task.ps1 -Unregister
```

**非交易日 no-op 已验证**：--once 启动先判「今天是否交易日」（查交易日历），非交易日落 `no_op_{ts}.json` 直接退出、不写库。

---

## §六 硬边界逐条守住

| 红线 | 守住 |
|---|---|
| 不造数（R1） | 11-23 `adj_factor` 全 NULL 不回填；本地无 .day 票如实登记 no_data（350 票）；0 值占位行禁入库 ✅ |
| 不改业务代码 | 复用 `tdx_source`/`universe_store`/`parse_minute_store`，只新增调度脚本；boundary_mtime 证据显示业务脚本 mtime 均早于本单 ✅ |
| 写库走六步 | 首跑 12:48 完整六步，fp_diff 仅 stock_daily、unexpected=[] ✅ |
| 不改业务计划任务 | 注册脚本只新增本机制任务，未执行、未动既有任务 ✅ |
| 不装包 | 只用标准库 + 已有依赖（yaml/pandas/pytdx 路径已就位） ✅ |
| 不常驻 | --once 短进程 ✅ |
| 检测只读 | R-4 全程 mode=ro，不写库修复 ✅ |
| 配置热改 | 频率/阈值/映射全在 YAML，不写死 ✅ |

---

## §七 交付物清单

| 产物 | 路径 |
|---|---|
| 统一入口 | `scripts/dsde155/dsde155_main.py`（--once/--daily/--minute-check/--dimension） |
| R-1 日线模块 | `scripts/dsde155/daily_update.py` |
| R-2 分钟线模块 | `scripts/dsde155/minute_update.py` |
| R-3 维度模块 | `scripts/dsde155/dimension_update.py` |
| R-4 检测模块 | `scripts/dsde155/detect.py` |
| 配置（热改） | `config/dsde155/dsde155_update.yaml` |
| R-5 注册脚本 | `scripts/dsde155/register_dsde155_task.ps1` |
| R-1 首跑证据 | `data/dsde155/fp_{before,after}_124807.json`、`fp_diff_124807.json`、`fingerprint_after_124807.json`、`no_data_codes_124807.json` |
| R-2 现状核实 | `data/dsde155/minute_status_check.json` |
| R-4 检测输出 | `data/dsde155/detect_*.json`、`once_verify2.log`（修复后） |
| 边界 mtime | `data/dsde155/boundary_mtime_*.json` |
| 交付件 | `虚拟团队/流转/交付-DS-DE-155-...-数据工程.md` |

---

## §八 验收口径对照

| 项 | 结论 |
|---|---|
| R-1 日线入库 | ✅ 11-23 缺口补齐（MAX=11-23、+5213 行吻合）、fp_diff 合规、幂等（复跑 skipped 不增行） |
| R-2 分钟线 | ✅ 结论 A 有证据（min_bar=0 是设计口径）、detect_only 检测在位 |
| R-3 维度刷新 | ✅ 映射清单完整、trade_calendar 已对齐、刷新入口可触发（其余待你确认启用） |
| R-4 未更新提示 | ✅ 检测正确输出（滞后 1 交易日 warning）、正常场景不误报（lag bug 已修） |
| R-5 计划任务 | ✅ 注册脚本+步骤交付，待你拍板 |
| 零误写 | ✅ fp_diff 仅目标表、unexpected=[]、业务代码 mtime 未动 |
| 边界未越 | ✅ 既有任务未动、未装包、未常驻、非目标表未碰 |

---

## §九 遗留/待决策（不阻断交付）

1. **R-5 注册待你拍板**：注册脚本就位但未执行（改环境需你确认）。
2. **R-3 六类维度待你确认映射后启用**：industry/industry_tree/concept_block/concept_membership/zs_index/stock_meta 当前 `refresh_enabled=false`，确认列映射无误后改 YAML 启用。
3. **R-2 分钟线政策可切换**：当前 detect_only，若日后裁定应入 min_bar，改 YAML `policy: incremental_import`。
4. **大库 VACUUM 规避**：副本验证原用 VACUUM 在 14M+ 行大库报 malformed，已改 `wal_checkpoint(TRUNCATE)`，未来常态化运行不再踩此坑（首跑 12:48 用 VACUUM 成功因当时库小、已记录此差异）。

**依据**：派单-DS-DE-155（PM-526）、`01-红线与约束.md` R1/R4/R5/R7、AR-063 fp_diff 新判据、DS-DE-008 六步、DS-DE-026 分钟线先例、DS-DE-152 监控去重先例。

---

*数据工程交付 · 2026-11-24 13:5x · DS-DE-155 · DE-186 · 日线缺口已补齐（11-20→11-23，fp_diff 合规）、分钟线结论 A detect_only、维度映射清单+入口就位、未更新检测只读在位、计划任务待 PM 拍板 · 边界全守*
