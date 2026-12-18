# 复核报告｜DS-QA-321（独立复核 DS-DE-297）· 测试/质量

> **复核人角色**：测试/质量（QA） · **产出会话**：QA 独立会话（首次）
> **单号**：DS-QA-321（R11 预取）· **被复核单**：DS-DE-297（TDX 2026-12-18 数据链补齐：dsde155 --once 入库 2026-12-18 → dsde242 adj_factor 回补 → --check-maturity 验证 h20 P3 mature，索引 #670）
> **派单人**：PM · **台账回合**：PM-1464 派单
> **性质**：R11 独立复核（写库链 + 反例保护，写库红线必派）
> **交付件**：`虚拟团队/流转/交付-DS-DE-297-TDX-20261218数据链补齐-数据工程.md`（Evidence Matrix E1–E15）
> **粗评件**：`虚拟团队/流转/粗评-DS-DE-297-PM.md`（PASS）
> **复核时间**：2026-12-18
> **结论**：**PASS**

**独立性声明**：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑证据。

---

## 一、功能与测试

- **复跑命令/环境**：`.venv/bin/python`（3.14）+ sqlite3 只读 URI `file:data/fusiontrader.db?mode=ro`；`data/sl-ar006/run_sl_ar006_oos_full_r.py --check-maturity / --print-config-sha / --verify-manifest`；`scripts/dsde155/dsde155_main.py --daily`；独立探针 `/tmp/opencode/probe_b2_b3.py`（importlib 加载 routeA 与 oos 脚本函数）。
- **用例通过率**：N/A（数据链复核为取证型，无独立用例集；A1–A4 + B1–B3 逐条实测 7/7 通过）
- **全量测试**：未跑（本单为写库链 R11 复核，未触发代码改动；零脚本改动见下）
- **功能缺陷**：无。**观察项 O1（不阻塞）**：交付件 E 矩阵 E10–E12 的 `size` 列记 468/477/319，实测 644/513/241（三行 md5 均与交付件一致，为交付件 size 列记录偏差，产物与 md5 自洽）。

---

## 二、判据逐条取证（禁采信 PM 自述）

### A1 日线入库 ✅
- 只读 URI 查 `data/fusiontrader.db`：`stock_daily` `trade_date='2026-12-18'` 行数 **5216**；全局 `MAX(trade_date)=2026-12-18`；`> 2026-12-18` 行数 0；12-17 行数 5216（与 E8 文件一致）。
- `daily_result_20261218_181823.json`：`status=ok`、`rows_inserted=5216`、`no_data_count=362`、`fp_diff.pass=true`、`unexpected=[]`、`max_after=2026-12-18`。独立核 `.a_list_cache.txt` 真实代码集 5578，12-18 缺行 362（5578-5216）→ 与 `no_data_count=362` 一致（非造数）。
- 12-18 字段空值仅 `adj_factor`（4 行），`code/trade_date/open/high/low/close/volume/amount/vendor/source/filled/filled_span/level_tag` 全 0 空值；`filled=0` 全 5216 行（无前向填充）。
- E14 日志：`[R-1] 结果: ok`，逐字段来源 `post_close & vendor=tdx_local = 5216`，0 值占位复检 pass。

### A2 adj_factor 回补 ✅
- 只读查：12-18 `adj_factor IS NOT NULL` = **5212**（≥5000）；`IS NULL` = 4，代码 `sh.601399 / sh.603183 / sh.688130 / sz.002305`；12-17 同四代码 `adj_factor IS NOT NULL` = 0（锚点缺失），与日志逐条一致。
- `data/dsde242/daily_20261218_184042.log`：`路线A gbbq 单源回补 · 窗口 2026-12-18~2026-12-18`；4 条 `[连续性闸门·锚点续算] … 锚点日 2026-12-17 库内无行/因子 -> 留 NULL 登记`（4 代码逐条命中）；`[六步-2 幂等守卫] 待写 5212；已同值跳过 0；库内无行 0`；`[六步-3 主库写入] 5212 条`；`[六步-6 锚点] updates_applied=5212, idempotent_skipped=0, changed=['stock_daily'], unexpected=[]`。
- 口径：`scripts/dsde242_adjfactor_daily.py` 入口固定 `ENTRY_ROUTE = scripts/dsde200_backfill_adjfactor_routeA.py`，注释与代码均为路线 A（本地 TDX gbbq，数据字典 AD-012 唯一口径）；本次未引入第三套复权口径（无其他写入路径，git 零脚本改动）。

### A3 成熟度 ✅
- 亲跑 `.venv/bin/python data/sl-ar006/run_sl_ar006_oos_full_r.py --check-maturity`（rc=0）：
  - `data_frontier = {"max":"2026-12-18","adj_frontier":"2026-12-18"}`
  - `maturity["2026-11-20"].h20 = {"target":"2026-12-18","status":"mature","reason":null,"target_adj_non_null":5212}`
  - 与 DB 实测 12-18 adj 非空 5212 一致；h5 (reb 11-20) target=2026-11-27 mature（既有）。

### A4 锁死配置未动 ✅
- 亲跑 `--print-config-sha` = `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7`（= 基线，rc=0）。
- 亲跑 `--verify-manifest` = `[R4-GUARD] 清单校验通过：1 个产物 sha256 全一致`（rc=0）。
- `git status --porcelain` 中 `data/sl-ar006/`、`scripts/` 无本单修改（仅既有未跟踪 `scripts/_restore_index_rows.py`）；LOCKED_CONFIG 未改。

### B1 反例 1：无新数据跳过 ✅
- 亲跑 `.venv/bin/python scripts/dsde155/dsde155_main.py --daily`：`status=skipped`、`reason=no_new_data`、`db_latest=2026-12-18`、`local_latest=2026-12-18`（与 E9 一致）。

### B2 反例 2：异常期 adj_factor 拒写 ✅
- 独立探针（加载 `scripts/dsde200_backfill_adjfactor_routeA.py`）：`compute_factor_series("sz.002305", [20261217,20261218], [10.0,10.0], [(20261218,20.0,0,0,0)])` → WARNING `ref<=0 (P_prev=10.0,D=20.0), 跳过`；factor series `{20261217:1.0, 20261218:1.0}`（不写异常值）。
- `assert_gbbq_covers`：对照 max_ev=20261228 ≥ 窗口末 20261219 → 通过；构造 max_ev=20261218 < 20261219 → `SystemExit [R2 拒绝执行] gbbq 事件最大日期 20261218 < 窗口末 20261219…禁止回补（不得填 1.0）`。与 E10/E11 一致。

### B3 反例 3：前沿截断 → 未成熟跳过 ✅
- 独立探针：交易日历截到 `2026-12-17`（入库前前沿）后调 `resolve_targets(cal)`：`reb=2026-11-20` 的 `h20 = {"target":null,"status":"skipped","reason":"fwd_not_mature:target_beyond_data_frontier"}`；同 cal 下 h5 = `{"target":"2026-11-27","status":"candidate","reason":null}`。与 E12 一致。

### 写库前快照 ✅
- 主快照 `data/dsde155/backup_20261218_180526.db`：size 4,608,286,720 B，实测 `PRAGMA quick_check = ok`，实测 md5 `28dae62419e15d5c0ebf0f21dffcd94b`（= 交付件 E1）。
- 实时快照 `data/dsde155/backup_rt_20261218_180750.db`：交付件 E2 记 19,002 MB（verify=True）；本复核环境对 19GB 文件 stat 被遮蔽、quick_check 后台未在本窗口内跑完 → **未实测**（如实登记，不默认通过；不影响 A1–A4/B1–B3 判据）。

### R-2 分钟线导入 ✅
- `config/dsde155/dsde155_update.yaml` `minute.policy: "incremental_import"`；E15 `minute_incremental_20261218_181823.json`：`status=ok`、`files_scanned=1200`、`files_ok=1200`、`rows_inserted_or_replaced=27,243,734`、`open_zero_skipped=0`；E14 日志 `[R-2 检测] …滞后 0 交易日`。非本单改动（git 无相关修改）。单轮耗时长属既有行为。

### 边界项 ✅
- 零脚本改动：`git status --porcelain` 无 `scripts/`、`config/`、`data/sl-ar006/` 改动。
- 未执行 #409 行使、未消耗 R3：dsde242/dsde155 日志中 `#409` 0 处、`样本外` 0 处。
- data/ 未入 git（证据产物均在 data/ 下，符合规则）。

---

## 三、Evidence Matrix（E1–E15 逐项独立复核）

| E 项 | 产物路径 | 实测 size (B) | 实测 MD5 | 复核判定 |
|---|---|---|---|---|
| E1 | `data/dsde155/backup_20261218_180526.db` | 4608286720 | `28dae62419e15d5c0ebf0f21dffcd94b` | ✅ md5 一致；quick_check=ok |
| E2 | `data/dsde155/backup_rt_20261218_180750.db` | 19,002 MB（交付件） | —（未算） | ✅ 存在；quick_check 未在本窗口完成（如实登记） |
| E3 | `data/dsde155/daily_result_20261218_181823.json` | 412 | `3e943832970ff26b2351aee27f628352` | ✅ |
| E4 | `data/dsde242/daily_20261218_184042.log` | 77513 | `3903c13df10f497382ee423323c9a78f` | ✅ |
| E5 | `data/dsde297/A3_check_maturity_20261218.json` | 1160 | `ff1fd640ea7adb396777d721e5bc11fd` | ✅ |
| E6 | `data/dsde297/A4_config_sha_20261218.txt` | 65 | `d4055eef326c4765b5cad36e97e50e51` | ✅ |
| E7 | `data/dsde297/A4_verify_manifest_20261218.txt` | 61 | `00adb5d2ba0f7b4d2c2b163b2a497715` | ✅ |
| E8 | `data/dsde297/A1_A2_db_counts_20261218.txt` | 196 | `bb66d30d8662b8d81456dd28a3fa739f` | ✅ |
| E9 | `data/dsde297/B1_daily_skip_20261218.txt` | 379 | `58cff8474add4df4b5c05f432c1a55d6` | ✅ |
| E10 | `data/dsde297/B2_adj_reject_anomaly_20261218.txt` | 644（交付件记 468，O1） | `3f15da6efecb86e9401a308ddd0870e9` | ✅ |
| E11 | `data/dsde297/B2_gbbq_cover_reject_20261218.txt` | 513（交付件记 477，O1） | `5097fcd19b61afbd4f21892d4477f673` | ✅ |
| E12 | `data/dsde297/B3_fwd_not_mature_20261218.txt` | 241（交付件记 319，O1） | `6a116baa1dface0247e9fc379bbb6af8` | ✅ |
| E13 | `data/dsde155/snapshot.log` | 426 | `8797165dccc4568bf8dc437d4aa6a023` | ✅ |
| E14 | `data/dsde155/dsde155_once_20261218_181823.log` | 4891 | `a417f2f856626ae1a4bc8c13fc618801` | ✅ |
| E15 | `data/dsde155/minute_incremental_20261218_181823.json` | 169448 | `dab1a8953722660967e1a9e681afde18` | ✅ |

---

## 四、红线与约束（独立复核）

**红线逐条**：
- R1 通过 — 12-18 5216 行全部来自 TDX（E14 抓取 5216/5578、no_data 362 未造数）；`filled=0` 全行，无填充/插值。
- R2 通过（不适用）— 本单未跑回测、无滑点配置使用。
- R3 通过 — 未执行 #409 行使；日志 `样本外` 0 处，样本外计数仍 0。
- R4 通过 — 无新增指标代码；A3 `target_adj_non_null=5212` 与 DB 12-18 adj 非空数 5212 一致（单源）。
- R5 通过 — 复权口径唯一（routeA gbbq，数据字典 AD-012）；4 行 NULL 按连续性闸门登记，无第三套口径。
- R6 通过（不适用）— 未新增策略/试验，无预注册缺口。
- R7 通过 — E1–E15 产物落盘且 md5/size 逐项核对（E2 md5 未算/size 未实测，已如实登记）。
- R8 通过（不适用）— 无计划字段变更。
- R9 通过（不适用）— 未涉 IS 分解。
- R10 通过（不适用）— 未涉模拟盘数据生产。
- R11 通过 — 本报告由测试/质量独立会话产出（见独立性声明），PM 未代写。
- R11.1 通过 — 本单为单条复核，未批量更新索引；交付任务索引行 #670 状态「待复核」在案。
- R12 通过 — 本产物属系统线（DS-QA-321 / DS-DE-297），编号沿用系统线口径；未污染策略线编号。

**约束逐条**：
- C1 符合 — 未改技术栈/后端代码。
- C2 符合 — 主库 SQLite（`data/fusiontrader.db`），无混用存储。
- C3 符合 — 未新增指标层代码，口径沿用现有。
- C4 符合 — 未涉及可见性分层/自动下单设计。
- C5 符合（不适用）— 未涉 IS 分析。
- C6 符合（不适用）— 未涉策略演进计数。
- C7 符合 — 12-18 行 `source=post_close`、`vendor=tdx_local` 标签齐全，`filled=0`，无静默降级。
- C8 符合 — 零新增依赖（零脚本改动）。

**单号归属核对**：复核单 DS-QA-321 角色段 = QA（符合公共条款 §八）；承接入 `虚拟团队/agents/tester.md`。

**数据抽查**：随机抽 20 条（`stock_daily` 12-18 `ORDER BY RANDOM() LIMIT 20`），查是否被填充/插值 → 全部 OHLCV/amount/volume 非空、`filled=0`、`MIN(volume)=130934>0`，无填充标记（20/20）。

**指标抽查**：抽 5 个指标（open/high/low/close/volume）各 20 行 → 5/5 非空且 volume>0，`vendor=tdx_local`/`source=post_close`（与 E14 逐字段来源一致）。

**口径校验抽查**：抽 3 条落库数据（sh.603115@2026-12-18、sh.688420@2026-12-18、sz.300164@2026-12-18）→ 3/3 `adj_factor` 非空且 >0，与 5212 计数一致；4 个 NULL 代码（sh.601399/sh.603183/sh.688130/sz.002305）与 dsde242 日志连续性闸门登记 4/4 一致。

---

## 五、结论

**放行（PASS）**。

- A1–A4 亲证通过；B1–B3 反例独立复跑/构造均守住；写库前主快照 quick_check=ok、md5 与交付件一致。
- R1–R12 + R11.1 无触碰；C1–C8 符合；单号归属 QA 段正确。
- 两项如实登记（不阻塞）：① E2 实时快照 md5 未算、size/quick_check 未在本窗口实测（19GB）；② 观察项 O1：交付件 E 矩阵 E10–E12 size 列记 468/477/319，实测 644/513/241（md5 一致）。
- 本报告只出复核结论，不判 gate、不结案、不改索引状态。
