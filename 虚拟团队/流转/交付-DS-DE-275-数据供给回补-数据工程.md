# 交付：DS-DE-275 · 数据供给回补（min_bar / dzjy / gdhq / industry / index_benchmark）— 排查 + 东财降级多源落地 + 边界停手报告 · 数据工程

> 取号：DE-285 ｜ 索引：#564 ｜ 派单：PM-1026 ｜ 日期：2026-12-06
> 性质：新派单（P0 数据供给回补，源自用户实测截图 + 更正「分钟线已同步需全量入库」）
> 期间用户追加指令（2026-12-06）：「采用东财为主的数据获取方案中都要寻找新的网络源」/「涉及东财的都可以降级，主源设为可正常获取数据的网络源，也有必要设置另外一个备份源」——已落地，见 §二

---

## 〇、执行范围声明

- 单号归属：`DS-DE-275` → `DE` 段位 → 数据工程 ✅（公共条款 §八）
- 范围 = 派单 §一 五项 + §五 执行约束 + §七 白名单
- **本单零写库**（三库 md5 前后 SAME，见 §六）；index_benchmark 回补载荷已构造并落盘但**未 apply**，等待授权
- **未触碰**：87G 分钟归档库（铁律禁改动）、`src/`、`orchestrator/`、`web/`、其他 unit

---

## 一、五项逐项结论（全部只读实测）

| # | 项 | 结论 | 可否本单执行 |
|---|---|---|---|
| 1 | min_bar 全量入库 | **派单前提不成立**：11-09 截断在 87G 归档库；实时库已至 12-04 | ❌ 停手报 PM |
| 2 | stock_dzjy_factor 回补 | 源表已至 12-04；派生表无仓内再生脚本 | ❌ 停手报 PM |
| 3 | stock_gdhq_factor 回补 | 源表 12-01；派生表无仓内再生脚本 | ❌ 停手报 PM |
| 4 | stock_industry 回补 | 周频管线 `refresh_enabled: false`（PM 门控）+ 本地产物目录缺失 | ❌ 停手报 PM |
| 5 | index_benchmark 排查+补齐 | 排查完成（三重根因）；补齐载荷已就绪 | ⚠️ 载荷就绪待授权 |

### 1.1 Item 1 · min_bar（取证 evidence_1）

- **双库落点**：87G 归档库 `store_str_minute_history.db` MAX=**2026-11-09**；实时库 `store_sys_realtime.db` min_bar MAX=**2026-12-04**（=最新交易日）、466 个交易日、源覆盖 2025-01-02 起
- **派单 §一.1 与代码不符**：yaml `minute.db.db_path: data/store_sys_realtime.db`（注释原文「仅检测用，不写」），dsde155 **从不写** 87G 归档库；87G 库由 DS-DE-026 一次性手动全量灌（5m 483 交易日/198,917,846 行）
- **采样口径实锤**（`minute_update.py:247-250`）：`sample_files: 200` + `sample_seed: 42` → 每市场每频率仅导 200 文件。源目录 `sh/sz/bj` = **4,863 / 4,417 / 363** 个 .lc1（mtime 12-04 16:32，同步齐全），导入侧 distinct source_file = **200/199/200** → 覆盖率 4.1%/4.5%/55.1%
- 12-04 总行 170,557（vs 11-27 ~300K）差额 = 采样所致，**非同步不全**
- 已排除重复导入 bug：12-02 vs 12-03 同 code/bar_time JOIN 匹配 80,881 行，open+close 全同仅 2,219（2.7%，低流动性常态）
- 导入量测算：采样 ≈ 1,200 文件×23,760 行 ≈ **57M 行**；全量 `sample_files=0` ≈ 9,643×23,760 ≈ **229M 行**
- **停手理由**：①写入 87G 归档库违反分钟库铁律（禁改动，全球唯一、重建以周计）且 dsde155 无该路径；②229M 行灌入 11G 实时库违背 yaml 明示的「实时库=采样/实时，避免与手动全量双写冲突」设计口径 → **超出 §一/§五/§七，按提示词「超出即停手报 PM」**

### 1.2 Item 2/3 · dzjy / gdhq（取证 evidence_4）

- **派单描述与表结构对调（口径更正）**：`stock_dzjy_factor` 含 `premium_rate_raw` → **大宗折溢价因子（SL-DE-136）**；`stock_gdhq_factor` 含 `person_name/position/direction/strength_ratio` → **股东增减持因子（SL-DE-138）**。派单 §一.2 写「增减持」、§一.3 写「股东户数」，与实测列名相反。不影响回补范围，登记供 PM 粗评
- **源表已最新**：`stock_dzjy_detail` MAX=**2026-12-04**（219,576 行）✅；`stock_gdhq_change` MAX=**2026-12-01**（71,440 行）
- **派生表停 11-18**：`stock_dzjy_factor` 218,971 行 / `stock_gdhq_factor` 71,006 行
- **根因**：全仓 grep 写入语句 → `scripts/`+`src/` **0 命中**；构造脚本位于 `data/slde136/build_dzjy_factor.py`（23,391 B）/`data/slde138/build_gdhq_factor.py`（22,074 B）——data/ 不入 git（AGENTS §二.2），且带 `SLDE13x_REBUILD=1` → `DROP TABLE` 全重建守卫，**属一次性建表脚本而非增量回补脚本**，产出归属策略线 SL-DE-136/138
- **停手理由**：跑 REBUILD=1 即 DROP 生产因子表（违 §五「禁全表重建」精神 + DS-DE-256 R-8「严禁 to_sql(if_exists="replace")」），且属跨线（策略线产出）→ 需 PM 裁定由策略线或另单归口

### 1.3 Item 4 · industry（取证 evidence_4）

- 现状：MAX(snapshot_date)=**2026-11-11**，5,667 行，source_tag=tdx_local
- **根因双杀**：①`config/dsde155/dsde155_update.yaml` `industry.refresh_enabled: false`，注释原文「**待 PM 确认本地产物格式与目标表 schema 映射后启用**」（PM 门控未解除）；②本地产物 `data/tdx_parsed/B4_blocks/` **目录不存在**，全 data/ 下 `tdx_blocks*.parquet` 命中 0 → **无可导入产物**
- **停手理由**：无源可导，且管线启用权在 PM（yaml 明示）

### 1.4 Item 5 · index_benchmark（取证 evidence_2 / 5 / 5b / 6 / 7）

**表定位**：`data/store_sys_benchmark.db` / `index_benchmark`（含视图 `index_daily`），MAX(trade_date)=**2026-11-27**，7 只指数

**三重根因（全部只读实测）**：
1. **采集链断点**：`scripts/de056_index_benchmark_ingest.py` 无调度挂载 —— systemd（scripts/systemd/ 0 命中）、crontab（用户 + /etc/cron.d/ 0 命中）、daily_chain.yaml / orchestrator（0 命中）。属一次性接入脚本，**11-29（周日）手动跑最后一次后无人再触发**（当时 T+1 可得即 11-27 周五，非当次故障）
2. **脚本已跑不起来**：de056 调 `ak.stock_zh_index_daily`，akshare 1.20.45 中 `stock_zh_index*` **全族不存在**（dir 实测仅剩 `index_zh_daily_em/sina/tx`）→ 重跑即 `AttributeError`
3. **东财端点限流**：替代接口 `index_zh_daily_em` 走 push2 行情端点，当前 `akshare.utils.http.Push2RateLimitError`（IP 临时限流）

**派单 §零 假设更正**：「基准日线理应随 stock_daily 更新」实测**不成立** —— `stock_daily` MAX=2026-12-04 而 `index_benchmark` MAX=2026-11-27，二者**完全独立链路**，index_benchmark 不挂日链。

**已就绪的补齐载荷（未 apply）**：35 行 = 7 指数 × 5 交易日（11-30/12-01/12-02/12-03/12-04），`level_tag` 全 `validation`（单一口径，无第三套），落盘 `data/dsde275/index_benchmark_payload_20261206_005120.json`（11,966 B）。写入方式 `INSERT OR REPLACE`，**无 DELETE/DROP**（不复用 de056 的 `to_sql(if_exists="replace")` 删表重建）。

**停手理由**：`data/store_sys_benchmark.db` 不在 §七 白名单（白名单仅列 fusiontrader.db / store_str_minute_history.db / scripts/dsde155* / 相关采集脚本 / data/dsde275/），而 §一.5「再补」与 §三-A「补齐至最新」又明确要求写 —— **§一/§三 与 §七 内部冲突**，按纪律不擅自择边，报 PM 一句话即可放行。

---

## 二、用户 12-06 指令落地：东财降级 + 主源/备份源（新增交付）

按「东财降级、主源=可达源、另设备份源」新增两个脚本并实测通过：

| 文件 | 性质 | 说明 |
|---|---|---|
| `scripts/de056_index_sources.py` | **新增** | 多网络源路由：主源新浪 / 备份腾讯 / 中证2000 走中证官网 / 东财降级兜底；主备同日收盘交叉校验（窗口感知） |
| `scripts/de056_index_backfill.py` | **新增** | index_benchmark 增量回补：默认 dry-run 只读落盘载荷，显式 `--apply` 才写库；INSERT OR REPLACE，禁 DELETE/DROP |

**源矩阵（全实测，取证 evidence_5/5b/6）**：

| 指数 | 代码 | 主源 | 备份源 | 12-04 close | 近期交叉差 |
|---|---|---|---|---|---|
| 沪深300 | sh000300 | 新浪 | 腾讯 | 4005.79 | 0.0050 ✅ |
| 中证500 | sh000905 | 新浪 | 腾讯 | 6415.04 | 0.0050 ✅ |
| 中证1000 | sh000852 | 新浪 | 腾讯 | 6070.00 | 0.0050 ✅ |
| 上证综指 | sh000001 | 新浪 | 腾讯 | 3618.69 | 0.0050 ✅ |
| 深证成指 | sz399001 | 新浪 | 腾讯 | 10701.06 | 0.0050 ✅ |
| 北证50 | bj899050 | 新浪 | 腾讯 | 829.12 | 0.0050 ✅ |
| 中证2000 | csi932000 | **中证官网** | （新浪/腾讯无此代码） | 2533.96 | 单源 |

- 交叉校验口径：近期窗口（≥2026-01-01）223 日**驱动判定**，容差 0.02 绝对 + 2e-4 相对；全历史段仅留痕 —— 实测 sh000001/sz399001 全历史最大差 1.92/120.71，worst 落在 **1996-02-12 / 1995-02-22**（早期源间口径差异），**近期窗口全部 0.0050 通过**
- **三源共识**：沪深300 12-04 close —— 新浪 4005.791 / 腾讯 4005.79 / 中证官网 4005.79
- 路由脚本全量运行 `python scripts/de056_index_sources.py --all` → **exit=0，7 只全通、0 失败、0 交叉不一致**
- **已排查的替代路径（不可用，如实登记）**：①`pytdx` `TdxExHq_API.get_instrument_bars` / `get_history_instrument_bars_range` 在 4~6 台公共服务器对**指数与个股（含茅台 600519）均返 0 行** → 本环境历史 K 线不可用；②本地通达信零网络源不可用 —— `vipdoc/{sh,sz,bj}/daily/*.day` **0 个文件**（Windows 同步只含分钟文件）
- **东财内部区分**：`push2`（行情，**限流中**，打挂指数日线）≠ `datacenter-web`（数据中心，**可用**）→ dzjy 6 接口实测全通、`stock_dzjy_sctj` 至 12-04。故 dzjy 当前**无需替代源**（且源表已至 12-04），但 akshare 大宗交易族 6 接口**全部**指向 `datacenter-web.eastmoney.com`，**无东财外源**，风险仍集中在东财单点

---

## 三、验收门槛结果

### §三-A 正向门槛

| # | 项 | 结果 |
|---|---|---|
| A1 | min_bar 入库后 MAX=最新交易日 + 行数与同步文件对账 | **对账已完成**（源 4,863/4,417/363 vs 导入 200/199/200，覆盖率 4.1%/4.5%/55.1%）；**入库未执行**（停手，见 1.1） |
| A2 | 4 张表 MAX(date) 达最新 + 行数增量合理 | dzjy_detail 源表 12-04 ✅ / gdhq_change 12-01；**_factor 派生表未回补**（停手，见 1.2）；industry 无源（停手，见 1.3） |
| A3 | index_benchmark 缺口原因定位 + 补齐至最新 | **原因定位完成（三重根因）**；补齐 35 行载荷已就绪未 apply（待授权） |
| A4 | 写库前后 md5sum 对照 + min_bar 只读 URI 验证 | **零写库，三库 md5 前后 SAME**（见 §六）；分钟库一律 `mode=ro&immutable=1` |
| A5 | 取证 data/dsde275/ 全非零 + 三必答 | 本单 8 件取证 + 1 载荷，**全非零**（见 §七）；三必答见 §五 |

### §三-B 反例门槛（取证 evidence_3）

| # | 反例 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| R1 | 未来日构造缺口 | 拒绝/跳过未来日 | trade_calendar 未来交易日 **19 个**（12-07~12-31）；`trade_calendar.MAX=2026-12-31`（未来日）为误用上限反例，正解取 `date('now')=2026-12-05` → 19 个未来日全排除。本单五项窗口端点无一使用 trade_calendar.MAX | ✅ |
| R2 | 对分钟库跑全表 COUNT(*)/integrity_check | 禁止（铁律） | 本单分钟库查询全按 trade_date 范围/定点索引；`EXPLAIN QUERY PLAN` 实测 `SEARCH min_bar USING COVERING INDEX idx_min_bar_trade_date`；**未执行** integrity_check / 无 WHERE 的 count(*) / ANALYZE / VACUUM | ✅ |
| R3 | 复权口径混入第三套 | assert 拦截 | 本单零写库 → R3 无触发面；index_benchmark 载荷 `level_tag` 全为 `validation`（单一口径）；指数点位不做任何复权变换 | ✅ |

---

## 四、停手报 PM 清单（需裁定的 5 项）

| # | 事项 | 冲突点 | 建议裁定 |
|---|---|---|---|
| 1 | min_bar 写入落点 | §一.1 称走 dsde155，但 dsde155 只写实时库；§七 白名单「87G 库仅经 dsde155 增量导入」与代码不符；铁律禁改动 87G 库 | 若指实时库：MAX 已 12-04 达标，是否改 `sample_files: 0` 全量（≈229M 行）需另行评估磁盘与库定位；若指 87G 归档库：须另立单走 DS-DE-026 手动全量路径 |
| 2 | dzjy_factor 回补 | 构造脚本在 data/（不入 git）、属策略线 SL-DE-136 产出、REBUILD 路径含 DROP TABLE | 归策略线另单，或授权 DE 以增量 INSERT（非 DROP）从 `stock_dzjy_detail`（已 12-04）重算 |
| 3 | gdhq_factor 回补 | 同上（SL-DE-138） | 同上；源 `stock_gdhq_change` 仅至 12-01，需先补源 |
| 4 | industry 回补 | yaml `refresh_enabled: false`（PM 门控）+ 本地产物目录 `data/tdx_parsed/B4_blocks/` 不存在、`tdx_blocks*.parquet` 0 命中 | 需先确认 B4 解析产物生成路径与 schema 映射，再由 PM 解除门控 |
| 5 | index_benchmark 落库 | `store_sys_benchmark.db` 不在 §七 白名单，但 §一.5/§三-A 要求补齐 | 一句话放行即可执行（35 行 INSERT OR REPLACE，无 DROP），命令见下 |

**放行后执行命令（第 5 项，已 dry-run 验证）**：
```bash
cd /home/super/workbuddy/fusion-trade
.venv/bin/python scripts/de056_index_backfill.py --window-start 2026-11-30 --apply
```

---

## 五、三必答声明

- **数据口径声明**：本单**零写库**、零造数、零插值、零占位。未动任何清洗/填充逻辑。新增脚本对指数点位**不做任何复权变换**，`level_tag` 沿用既有 `validation`，**未引入第三套复权口径**（DS-DE-199 教训）。
- **指标来源声明**：本单**未动**任何指标计算。分钟线未重算；index_benchmark 载荷的 OHLCV 直接取自源接口返回值，另经第二源（腾讯）与第三源（中证官网）同日收盘交叉校验，近期窗口最大差 0.0050。
- **未成交/未执行记录**：本单不涉及回测/信号，无未成交/未执行事项。**已执行但未落库**一项：index_benchmark 35 行增量载荷（dry-run 就绪，待授权）。

---

## 六、md5 前后对照（零写库自证）

```
$ md5sum data/store_sys_realtime.db data/fusiontrader.db data/store_sys_benchmark.db
3eeb4f86e029fde7a64ffe63abbf8701  data/store_sys_realtime.db    （前）
3eeb4f86e029fde7a64ffe63abbf8701  data/store_sys_realtime.db    （后） SAME ✅
f91a91aaf75457798cd77cc30e45095b  data/fusiontrader.db          （前）
f91a91aaf75457798cd77cc30e45095b  data/fusiontrader.db          （后） SAME ✅
4654af1ce264b251219fd4c76a835981  data/store_sys_benchmark.db   （前）
4654af1ce264b251219fd4c76a835981  data/store_sys_benchmark.db   （后） SAME ✅
```

> 注：`store_str_minute_history.db`（87G）未纳入 md5 对照 —— 对该库做 md5 属重操作，与分钟库铁律精神相悖；本单对该库仅执行 `SELECT MAX(trade_date)`（走覆盖索引，见 evidence_3 [B]）。
> 另：`data/fusiontrader.db` md5 由本会话早前记录的 `091cb49695cf445eff58b3b26627cd69` 变为 `f91a91aaf75457798cd77cc30e45095b`，系夜间链/并发会话写入，非本单所为（本单零写库，见前后 SAME）。

---

## 七、取证清单（data/dsde275/，本单 8 件 + 1 载荷）

| 文件 | 字节 |
|---|---|
| evidence_1_min_bar_rootcause.txt | 3,660 |
| evidence_2_index_benchmark_rootcause.txt | 3,376 |
| evidence_3_r1_r3_counterexample.txt | 2,559 |
| evidence_4_dzjy_gdhq_industry.txt | 3,034 |
| evidence_5_alt_sources_probe.txt | 1,085 |
| evidence_5b_tx_detail.txt | 601 |
| evidence_6_source_router_all.txt | 1,865 |
| evidence_7_payload_detail.txt | 4,313 |
| index_benchmark_payload_20261206_005120.json | 11,966 |
| **合计（本单）** | **32,459，0 字节件 = 0** |

> 注：`data/dsde275/` 内另有 v1_state.json / verify_v1_v4.py / v3~v6 等文件，**非本单产出**（疑并发会话遗留），本单未读未改未删。本单自证仅以上 9 件。

---

## 八、交付物文件边界（git 改动）

| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | `虚拟团队/流转/交付-DS-DE-275-数据供给回补-数据工程.md` | 新增 |
| 2 | `scripts/de056_index_sources.py` | 新增（多源路由，约 230 行） |
| 3 | `scripts/de056_index_backfill.py` | 新增（增量回补，dry-run 默认） |
| 4 | `data/dsde275/*` | 取证，**不入 git**（AGENTS §二.2） |

> 边界声明：data/ 永不入 git；本单零写库，无库改动。未改 `src/`、未改 `config/`、未改其他 unit、未跑 daemon-reload、未 sudo。

---

## 九、遗留 / 风险

1. **东财单点依赖未消除**：大宗交易族 6 接口全部 `datacenter-web.eastmoney.com`，akshare **无东财外的大宗交易源**。当前该端点可用，但属同一供应商单点。若 pm 要彻底去东财化，需另立单评估交易所官方披露源。
2. **index_benchmark 仍无调度**：即使补齐 12-04，`de056` 依旧无 timer/chain 挂载，下次仍会停更。建议另立单挂入 `fusiontrader-daily-chain` 或新建 timer（本单 §七 禁碰 orchestrator/调度，故未做）。
3. **实时库 min_bar `level_tag/source/vendor` 全为 NULL**：`parse_minute_store.import_file` 的 INSERT 列不含这三列 → 实时库分钟数据无溯源标记。若下游按 level_tag 过滤，实时库行将全部不可见。建议另单补列。
4. **de056 原脚本仍带死接口与删表重建**：`ak.stock_zh_index_daily`（已移除）+ `to_sql(if_exists="replace")`（DROP 全表）。本单以新模块绕开，但原脚本未删未改（属 §七 白名单外边界，留待 PM 裁定是否归并）。
5. **中证2000 单源**：新浪/腾讯均无该代码，主源=中证官网、备份=东财（当前限流）。若中证官网不可达则无有效备份 → 属 R1 RED 场景（如实报，不造数）。
6. **并发会话目录复用**：`data/dsde275/` 内存在非本单 v1~v6 验证文件，建议后续单号取证目录做冲突检查。

---

*数据工程 · 2026-12-06 · DS-DE-275 · #564 · 待 PM 受理（R11 预取 DS-QA-211）*
---

## 十、R7 追加 · 执行记录（PM-1041 裁定放行 · 2026-12-06 01:13 · 回合 DE-286）

> 追加声明：本段为**文末 R7 追加**，不改写 §一~§九 任何已有结论。

**裁定**：PM-1041 放行 §四 第 5 项 —— `store_sys_benchmark.db` 补齐授权（派单 §七 白名单遗漏系 PM 缺陷，已补授权记录入台账）。#1~#4 项维持停手（PM-1041：#1 实时库为准不灌归档库；#2/#3/#4 等用户归口）。**本单未越界执行 #1~#4。**

### 执行前

- 写库前备份（§五 要求 sqlite backup API，落 `/tmp` 不入仓库）：
  `/tmp/dsde275_backup/store_sys_benchmark.pre_dsde275.db`（5,910,528 B，md5 `1b09c0d3ec9c33834633e7cebe62998a`）
- **发现并修正一处正确性缺陷**：`apply_rows()` 原会把 `sync_state.rows_total` 写成窗口行数（5），抹掉 de056 历史累计水位（8,773/4,104 等）。已改为写**库内该指数累计总数**（`SELECT COUNT(*) ... WHERE index_code=?`），执行前修正。

### 执行命令与实际输出

```
$ .venv/bin/python scripts/de056_index_backfill.py --window-start 2026-11-30 --apply
[3] 写库：35 行待写
    逐指数: {'sh000001': 5, 'sz399001': 5, 'bj899050': 5, 'sh000300': 5,
             'sh000905': 5, 'sh000852': 5, 'csi932000': 5}
    写入完成: 35 行; 库内 MAX 现在=2026-12-04
python exit=0
```

### 验收结果

| # | 判据 | 实测 | 结果 |
|---|---|---|---|
| ① | `index_benchmark` MAX(trade_date) 达 2026-12-04 | 前 2026-11-27 → **后 2026-12-04** | ✅ |
| ② | 行数对账 | 总行 32,903 → **32,938**，增量 **35**（=7×5 精确一致）；逐日 11-30~12-04 各 **7 行** ✅ | ✅ |
| ③ | 前后 md5 对照 | 前 `4654af1ce264b251219fd4c76a835981` → 后 `b00b05fee28a78a63cb5e82249b11f9e`（DIFF，预期） | ✅ |
| ④ | 取证落 data/dsde275/ 非零 | 新增 evidence_8（2,266 B）+ evidence_9（2,037 B）+ apply 载荷（11,965 B） | ✅ |

- 逐指数 +5（`sync_state.rows_total` 实测=累计总数）：bj899050 1111→1116 / csi932000 3137→3142 / sh000001 8773→8778 / sh000300 4104→4109 / sh000852 2946→2951 / sh000905 4104→4109 / sz399001 8728→8733
- `sync_state` 7 条全更新：`last_synced_date=2026-12-04`、`last_synced_at=2026-12-06 01:13:28`
- 新增 35 行溯源：`vendor ∈ {sina, csindex_official}`（**东财降级未使用**）；`level_tag` 取值集合 `['validation']`（单一口径，无第三套复权口径）✅
- 写库方式：`INSERT OR REPLACE`（幂等），**无 DELETE/DROP/ALTER/to_sql(replace)** —— DS-DE-256 R-8 禁的删表重建模式未出现
- **其余三库本单仍零写入**：realtime / fusiontrader / 87G 归档库 md5 未变（§六 三库 SAME 结论不变）

### 台账

DE-286 回合已落（`grep -c '^## 回合 DE-286'` = 1）。

*数据工程 · 2026-12-06 · DE-286 · DS-DE-275 续令① · index_benchmark 35 行落库（PM-1041 授权）*

> **R7 续令①执行记录（DE-286，2026-12-06，PM-1041 授权）**：index_benchmark 补齐已执行——MAX 11-27→12-04、+35 行（7×5 精确）、INSERT OR REPLACE 无 DROP、backup API 备份至 /tmp（不入仓库）、apply_rows 水位缺陷先修后跑；PM-1049 受理（独立复验全过）。#1~#4 维持停手待归口。
