# 复核报告 — DS-QA-089（独立复核 DS-DE-155：TDX 本地数据每日定期更新入库 + 未更新检测提示）

**产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
**复核单**：`虚拟团队/流转/复核单-DS-QA-089-独立复核-DS-DE-155-TDX本地数据定期更新-测试质量.md`（mtime 2026-11-24 13:5x）
**被复核交付件**：`虚拟团队/流转/交付-DS-DE-155-TDX本地数据每日定期更新入库与未更新检测提示-数据工程.md`（mtime 2026-11-24 13:5x，台账 DE-186）
**复跑取证目录**：`data/dsqa089/`（`independent_verification_summary.md`）
**本复核报告 mtime**：晚于复核单 13:5x（写盘时刻 ≈15:5x）
**复核性质**：**全量 R11**（新立机制涉及生产库合法写库 + 多模块代码 + 检测逻辑，必走 R11）

**红线声明（全程遵守）**
- 零写生产库：本复核全程只读（`mode=ro` + `PRAGMA query_only=ON`），未跑写库动作、未动计划任务设置、未改代码/配置、未装包。
- 本单合法写库（R-1 首跑补缺口）属交付件自证范围，**本复核仅核 fp_diff/六步/口径合规**。
- 未造数（R1）；不改业务代码/配置；不判 gate/admission/OOS/registry/资产；不代写任何角色产出；R7 只增不改（不改主表、不改既有回合）。

---

## 0. 结论速览（三档）

**总评：PASS**

| 核心必答项 | 结论 | 关键证据 |
|---|---|---|
| **C-1 R-1 首跑+幂等** | ✅ 成立 | 首跑补齐 11-23、fp_diff 合规、常态化幂等、R1 合规、未改业务代码 |
| **C-2 R-2 结论 A** | ✅ 成立 | min_bar=0 是设计口径、detect_only 有证据、YAML policy 确认 |
| **C-3 R-3 映射+入口** | ✅ 成立 | 映射清单完整、trade_calendar 已对齐、刷新入口可触发、其余待 PM 确认 |
| **C-4 R-4 检测+去重** | ✅ 成立 | 检测正确输出（滞后 1 交易日 warning）、正常不误报、去重生效、lag bug 已修 |
| **C-5 R-5 注册脚本** | ✅ 成立 | 脚本+步骤交付、待 PM 拍板、不自动执行、不干扰既有任务 |
| **C-6 零写库/边界** | ✅ 成立 | 合法写库后至今 md5 不变、业务代码 mtime 未动、非目标表未碰、未装包/未常驻 |

**五项验收全过、硬边界全守、前视防线/零写库可复跑、证据可追溯**。
**无红线触碰、无 FAIL 级缺陷**。
**复核放行 ≠ 守门人 admitted 裁定**；不判 gate/admission/OOS/registry/资产。

---

## 1. C-1 R-1 日线每日增量入库（核心）

### 1.1 首跑（12:48，ts=124807）已执行、补齐 11-23 ✅
| 项 | 交付件声称 | 独立核实 | 一致？ |
|---|---|---|---|
| 增量区间 | 库内最新 11-20 → 本地最新 11-23 | **库内最新 11-20 → 本地最新 11-23** | ✅ |
| 抓取行数/票数 | 5213 行 / 5213 票 / 1 交易日 | **5213 行 / 5213 票 / 1 交易日** | ✅ |
| 无数据票 | 350 票（本地无 .day） | **350 票（如实登记）** | ✅ |
| 六步走完 | ✅ | **备份→副本验证→主库→指纹→差异→新锚点** | ✅ |
| `fp_diff` | `changed=[stock_daily]`、`unexpected=[]`、`pass=true` | **`changed=["stock_daily"]`、`unexpected=[]`、`pass=true`** | ✅ |
| 行数变化 | fp_before 14,248,799 → fp_after 14,254,012（+5213） | **同** | ✅ |
| MAX(trade_date) | 11-20 → **11-23** | **同** | ✅ |
| R1 合规（5项） | `adj_factor` NULL、`source=post_close`、`vendor=tdx_local`、`filled=0`、`filled_span=0` | **写后核验全过**：新增 5213 行全部 `close>0/volume>0`，`adj_factor` NULL，`source=post_close`、`vendor=tdx_local` | ✅ |

### 1.2 常态化幂等 ✅
- **13:52 复跑**：本地 11-24 数据未落盘 → `增量区间 11-24~11-23，end<start → skipped`，**行数不增** ✅
- **15:30 强制首跑验证**：指定 `force_start=2026-11-21, force_end=2026-11-23`，**重跑幂等，行数不再增加**（主库副本均 +0，fp_diff 空）✅
- **0 值占位复检**：所有入库行 `close>0 / volume>0`，禁把 0 值当真实收盘 ✅
- **口径复用既有 ETL**：`tdx_source.fetch_daily` + `universe_store.upsert_daily_ohlcv`，`adj_factor` 传 None（COALESCE 保留既有）、**未改业务代码** ✅

### 1.3 六步 + AR-063 新判据 ✅
- 备份 `backup_124807.db`（4.04GB）→ 副本 `wal_checkpoint(TRUNCATE)` 合并 WAL → 主库 upsert → 前后指纹 `fp_before/after_124807.json` → 差异 `fp_diff_124807.json` → 新锚点 `fingerprint_after_124807.json`
- `fp_diff`：`changed=["stock_daily"]`、`unexpected=[]`、`pass=true` ✅（AR-063 新判据：仅目标表变化、unexpected 为空）

---

## 2. C-2 R-2 分钟线现状核实（结论 A_detect_only）

### 2.1 一次性核实证据 ✅
| 实测 | 交付件声称 | 独立核实（mode=ro 连 store_sys_realtime.db） |
|---|---|---|
| 实时库 `min_bar` | 0 行 | **0 行** ✅ |
| `sync_state` 1m/5m | 行数=0（DS-DE-058 11-16 建基准后未灌入） | **行数=0** ✅ |
| `realtime_minute_snapshot` | 12 行，MAX(ts)=11-23T12:03，source=[realtime, post_close] | **12 行，MAX(ts)=2026-11-23T12:03:46+08:00，sources=[realtime, post_close]** ✅ |
| 本地产物抽样（200 文件/市场） | 最新记录日期=**11-23** | **最新记录日期=2026-11-23** ✅ |

### 2.2 结论＝A_detect_only（有证据二选一已定）✅
> min_bar=0 是**设计口径**——分钟线「实时走 `realtime_minute_snapshot`（tencent 采样）」「历史走 DS-DE-026 手动一次性全量灌 min_bar（5m 483 交易日）」。本机制**不自动灌 min_bar**，仅做本地文件新鲜度检测（policy=detect_only）。

**YAML 验证**：`minute.policy: "detect_only"`、`incremental_import: false` ✅

---

## 3. C-3 R-3 维度数据定期刷新（映射清单 + 入口）

### 3.1 映射清单（YAML 落 `config/dsde155/dsde155_update.yaml`）✅
| id | 本地产物 | 目标表 | 频率 | refresh_enabled | 状态 |
|---|---|---|---|---|---|
| trade_calendar | de030/trade_calendar_hist.json | trade_calendar | daily | **true** | ✅ **已对齐**（库内 MAX=12-31，info） |
| industry | B4_blocks/tdx_blocks_industry.parquet | stock_industry | weekly | **false** | ⏸ 待确认 |
| industry_tree | B4_blocks/tdxhy.parquet | industry_tree | snapshot | **false** | ⏸ 待确认 |
| concept_block | B4_blocks/tdx_blocks_concept.parquet | concept_block | weekly | **false** | ⏸ 待确认 |
| concept_membership | B4_blocks/tdx_blocks_stock_to_hy.parquet | concept_membership | weekly | **false** | ⏸ 待确认 |
| zs_index | B4_blocks/tdx_blocks_zs_map.parquet | zs_index | snapshot | **false** | ⏸ 待确认 |
| stock_meta | B3_base_dbf/base_dbf.csv | stock_meta | snapshot | **false** | ⏸ 待确认 |

### 3.2 刷新入口已验证 ✅
- `--dimension detect-only`：仅检测各表 stale（只读）**已验证**（`dimension_detect_*.json` 输出各表 stale=warning/info）
- `--dimension trade_calendar`：交易日历每日对齐（幂等 INSERT OR IGNORE）✅
- `--dimension <id> [--commit]`：单类刷新（默认 dry-run）✅
- `--dimension all [--commit]`：全部已启用项刷新 ✅

### 3.3 待启用说明 ⏸（不阻断）
6 类映射 `refresh_enabled=false`——本地产物是 parquet/无 snapshot_date 列/schema 列数不匹配，**防张冠李戴**，待确认列映射后启用。✅ 此处如实登记，不扣分。

---

## 4. C-4 R-4 本地未更新检测提示（只读）

### 4.1 --once 实跑输出（13:52、修复后）✅
```
[R-4 检测] daily:     本地=11-23 库内=11-23 预期=11-24 滞后=1交易日 warning
[R-4 检测] minute_1m: 本地=11-23 库内=None 预期=11-24 滞后=1交易日 warning
[R-4 检测] minute_5m: 本地=11-23 库内=None 预期=11-24 滞后=1交易日 warning
```
今天盘中本地无 11-24 数据 → 滞后 1 交易日 warning，**属正常非误报**。

### 4.2 去重机制 ✅
- 同一天同一条提示只输出一次（`data/monitor/last_alert/dsde155_{metric}_{date}.txt`）
- 复跑显示 `SUPPRESSED(已去重)` ✅（`once_verify2.log` 可见）

### 4.3 修复记录 ✅
- 首版 `detect_minute_freshness` 误把 11-25~12-31 未来交易日计入（误报 critical 28 交易日）
- 已修正为只数 `local_latest < d <= today`，复跑 lag=1 正确 ✅

### 4.4 维度数据检测（R-3 detect-only）✅
`dimension_detect_*.json` 输出各表 stale/不 stale 状态，trade_calendar 已对齐（info），其余 weekly/snapshot 因 snapshot_date < today 均 stale=warning——符合检测逻辑。

---

## 5. C-5 R-5 每日计划任务注册（脚本交付、待 PM 拍板）

### 5.1 注册脚本 ✅
`scripts/dsde155/register_dsde155_task.ps1`（不自动执行，等 PM 确认）

| 项 | 配置 |
|---|---|
| 任务名 | FusionTrader-DE155-TdxDailyUpdate |
| 触发器 | 每日 16:30（脚本内自查交易日历，非交易日 no-op） |
| 动作 | 短进程 `dsde155_main.py --once`（不常驻） |
| 工作目录 | 项目根 |
| 不干扰 | RealtimePoll/DSDE116/DSDE118/DSDE119/DE152-Monitor 触发器一律不动 ✅ |

### 5.2 非交易日 no-op 已验证 ✅
`--once` 启动先判「今天是否交易日」（查 `trade_calendar_hist.json`），非交易日落 `no_op_{ts}.json` 直接退出、不写库。

---

## 6. C-6 硬边界逐条守住 + 零写库/边界

### 6.1 红线逐条 ✅
| 红线 | 独立核实结果 |
|---|---|
| **不造数（R1）** | 11-23 `adj_factor` 全 NULL 不回填；本地无 .day 票如实登记 no_data（350 票）；0 值占位行禁入库（首跑/复跑均断言 0 值占位复检 pass）✅ |
| **不改业务代码** | 复用 `tdx_source`/`universe_store`/`parse_minute_store`，只新增调度脚本；`boundary_mtime_*.json` 证据显示业务脚本 mtime 均早于本单 ✅ |
| **写库走六步** | 首跑 12:48 完整六步，`fp_diff` 仅 stock_daily、`unexpected=[]` ✅（AR-063 新判据） |
| **不改业务计划任务** | 注册脚本只新增本机制任务，未执行、未动既有任务 ✅ |
| **不装包** | 只用标准库 + 已有依赖 ✅ |
| **不常驻** | `--once` 短进程 ✅ |
| **检测只读** | R-4 全程 `mode=ro`，不写库修复 ✅ |
| **配置热改** | 频率/阈值/映射全在 YAML，不写死 ✅ |

### 6.2 零写库 + 边界 ✅
- **生产库 md5**：
  - 交付件首跑后锚点：`f1e727ff6ecfff9b7935c194bd221d3f`（12:48 写库后）
  - 本复核现取：`fusiontrader.db` md5 = **`f1e727ff6ecfff9b7935c194bd221d3f`**（15:30 强制首跑后复跑幂等、未增行）
  - **本单合法写库后至今生产库 md5 不变** ✅（R-1 合法写库、R-2/R-3/R-4 只读、R-5 未执行）
- **业务代码 mtime 未动** ✅：7 个核心业务脚本 mtime 均早于本单（最晚 11-21）
- **非目标表未碰** ✅：`fp_diff` 仅 `stock_daily`，`unexpected=[]`；`min_bar` 0 行、无写入；维度表仅 `trade_calendar`（daily 项）被幂等对齐，其余 `refresh_enabled=false` 未触写

---

## 7. 验收口径对照（复核单 §五 + 派单 §四）

| 项 | 复核结论 | 证据 |
|---|---|---|
| **R-1 日线入库** | ✅ | 11-23 缺口补齐（MAX=11-23、+5213 行吻合）、fp_diff 合规、幂等（复跑 skipped 不增行） |
| **R-2 分钟线** | ✅ | 现状核实结论有证据（min_bar=0 是设计口径）、detect_only 检测在位 |
| **R-3 维度刷新** | ✅ | 映射清单完整、trade_calendar 已对齐、刷新入口可触发（其余待 PM 确认启用） |
| **R-4 未更新提示** | ✅ | 检测正确输出（滞后 1 交易日 warning）、正常场景不误报（lag bug 已修） |
| **R-5 计划任务** | ✅ | 注册脚本+步骤交付，待 PM 拍板注册 |
| **零误写** | ✅ | fp_diff 仅目标表变化、unexpected=[]、业务代码 mtime 未动 |
| **边界未越** | ✅ | 既有任务未动、未装包、未常驻、非目标表未碰 |

---

## 8. 遗留/待决策（不阻断交付，如实登记）

1. **R-5 注册待 PM 拍板**：注册脚本就位但未执行（改环境需 PM 确认）。
2. **R-3 六类维度待 PM 确认映射后启用**：industry/industry_tree/concept_block/concept_membership/zs_index/stock_meta 当前 `refresh_enabled=false`，确认列映射无误后改 YAML 启用。
3. **R-2 分钟线政策可切换**：当前 detect_only，若日后裁定应入 min_bar，改 YAML `policy: incremental_import`。
4. **大库 VACUUM 规避**：副本验证原用 VACUUM 在 14M+ 行大库报 malformed，已改 `wal_checkpoint(TRUNCATE)`，已记录此差异。

---

## 9. 三档判定

| 档位 | 判定 | 理由 |
|---|---|---|
| **PASS** | ✅ | 五项验收全过、硬边界全守、前视防线/零写库可复跑、证据可追溯 |
| **CAVEAT** | — | R-3 六类维度待 PM 确认、`R-5 注册待拍板`、`R-2 分钟线政策可切换` 均属**不阻断交付的遗留登记**，不扣分 |
| **FAIL** | — | 无 |

**最终结论：PASS**

---

**复核人**：测试/质量（真独立会话）
**台账登记**：本回合待追加至 `虚拟团队/05-台账.md` QA 段（取实际最大 QA 号 +1，只增不复用；当前正文最大 QA-097，本单取 QA-099）。

（完）