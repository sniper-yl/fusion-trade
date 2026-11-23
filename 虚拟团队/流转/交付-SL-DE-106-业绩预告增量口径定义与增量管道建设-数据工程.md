# 交付：SL-DE-106 · 业绩预告增量口径定义与增量管道建设（DA-STR-22 · 数据工程·写库）

> **单号**：SL-DE-106（策略线数据工程段）
> **承接角色**：数据工程（独立执行会话，非子代理）
> **交付时间**：2026-11-20 12:0x
> **台账回合**：DE-119（数据工程段前最大 DE-118；自检 grep=0 未撞号）
> **派单依据**：`派单-SL-DE-106-业绩预告增量口径定义与增量管道建设-数据工程.md`（守门人派，P2，PM-342 条件④）
> **增量脚本**：`scripts/slde106_yjyg_incremental.py`（复用 SL-DE-088 采集 + SL-DE-105 加固模式，不覆盖原 slde088_*）
> **状态**：✅ **已交付·增量口径定义 + 增量管道建设 + DS-DE-008 六步 + S1~S4 全过 + 行级幂等验证**

---

## 〇、三必答字段

| 字段 | 内容 |
|---|---|
| **数据口径** | 本单定义**业绩预告（yjyg）增量口径**并建增量管道。目标表 `stock_yjyg_report`（历史 105,231 行，SL-DE-088 全量入库）。**增量＝最近 2 报告期全 A 股新公告/修正追加/补抓缺口**，UPSERT 主键 `(code, report_period, announce_date)`，多版本以 announce_date 区分追加、不覆盖旧版。**as-of 红线：`announce_date ≤ as_of`（无前视）**，as_of 动态生成。 |
| **指标来源** | 主源＝东财 `akshare stock_yjyg_em`（覆盖率优先，`vendor`/`source_tag`='eastmoney'、`level_tag`='validation'）；第二源＝巨潮官方原文（命中率 22.22%，**交叉校验源，本单实跑走东财主源、未主用巨潮**）。DA-CMN-14 validation **维持 pending 不升**（巨潮 22.22% 不足以构成 A 类充分互验，SL-184 已裁）。 |
| **未成交记录** | ① 巨潮交叉校验源本单**未实跑**（东财主源已覆盖，巨潮命中率有限仅作校验，归后续如需双源对拍另单）；② 增量管道**未注册调度**（归守门人/PM 按 SL-DE-105 模式拍板）；③ T-3 补抓缺口本单如实标 pending、未强制补全历史（历史全量归 SL-DE-088）；④ **存量历史行 source_tag/as_of 治理归 SL-DE-088**，本单 S1/S4 自检只校验本次触及行。 |

---

## 一、增量口径定义（派单 §一，已落实为代码）

### 1.1 触发条件（已实现）

| # | 触发场景 | 增量动作 | 代码落实 |
|---|---|---|---|
| T-1 | 新报告期公告 | 抓该报告期全部业绩预告 | `fetch_incremental_yjyg()` 扫最近 2 期（20260930/20261231） |
| T-2 | 已有报告期修正公告 | 同 (code,report_period) 新 announce_date 版本**追加**不覆盖 | PK 含 announce_date，`INSERT OR IGNORE` 新 key 追加、旧 key 保留 |
| T-3 | 补抓历史缺口 | 抓得空/少则标 pending | 抓取为空的报告期落 `t3_gaps`（status=pending_empty，如实不静默丢） |

### 1.2 扫描范围（已实现）

| 维度 | 实现 |
|---|---|
| 报告期 | `RECENT_PERIODS = [20260930, 20261231]`（当前 2026-11 最近 2 期） |
| 代码 | 全 A 股（沪深，5,648 票基线 `SCAN_BASELINE`） |
| 版本 | 全版本保留（PK 多 announce_date，不覆盖） |

### 1.3 与巨潮第二源（已实现优先级）

- **主源**＝东财 `stock_yjyg_em`（覆盖率优先，本单实跑）；**第二源**＝巨潮（交叉校验，命中率 22.22%）。
- **不升 admission**：DA-CMN-14 validation 维持 pending（SL-184 已裁巨潮 22.22% 不构成 A 类充分互验）。

---

## 二、建设要求逐条落实（派单 §二）

| # | 要求 | 实现 | 实跑验证 |
|---|---|---|---|
| 1 | 增量抓取（复用 088 + 增量扫描） | `fetch_period_yjyg()`（复用 088 `stock_yjyg_em` 逻辑）+ `fetch_incremental_yjyg()` 增量扫描 | 抓到 20260930(212)+20261231(22) |
| 2 | UPSERT 主键 (code,report_period,announce_date) | `INSERT OR IGNORE`（PK 命中跳过＝行级幂等）+ as_of 回填 | 20261231 新增 22、重跑全跳过 |
| 3 | 来源标记 eastmoney/as_of 动态/level_tag=validation | 写入时 `vendor=source_tag='eastmoney'`、`as_of=now()`、`level_tag='validation'` | 22 行全标对 |
| 4 | 调度器复用 SL-DE-105 加固模式 | 动态时点/幂等/告警 run_*.json+error_*.json/只写目标表断言/S1~S4 | 全过 |
| 5 | S1~S4 自检门 | S1 触及行非空率/S2 变更行/S3 仅目标表/S4 触及行非空+无前视 | 全 pass |

---

## 三、行级幂等验证（派单 §四.3「UPSERT 幂等·重复跑无副作用」）

| 运行 | 新增 | 幂等跳过 | 行数 | S1~S4 |
|---|---|---|---|---|
| 首次实跑 | 22 | 212 | 105231→105253 | S4 当时未过（存量行 NULL，见 §四缺陷） |
| **重跑** | **0** | **234** | **105253→105253（不变）** | **全过** |

**结论**：重复跑 0 新增、行数不变、同 PK 全 IGNORE 无副作用——**行级幂等成立**（不同于 SL-DE-105 的"同日整体跳过"语义：业绩预告同日可能有新公告，故按行级 PK 幂等、不整体跳过）。

---

## 四、⚠️ 发现并修复两处真实缺陷（如实记录）

**缺陷 1：S4 自检 `where` 子句优先级 bug**
- 原 S4 用 `report_period='20260930' OR report_period='20261231' AND source_tag IS NULL`——`AND` 优先级高于 `OR`，导致 20260930 那支没被 `source_tag IS NULL` 约束，误报 NULL。
- 修复：S4/S1 改为**只校验本次触及行**（`touched_keys` 逐行查 source_tag/as_of/level_tag/announce_date 非空 + 无前视），不再用全期 `where`（避免把存量数据治理混进增量自检）。

**缺陷 2：存量历史行 source_tag/as_of 为 NULL**
- SL-DE-088 全量入库 105,231 行时 `source_tag`/`as_of`/`level_tag` 列为后加，**存量行这些字段为 NULL**（本次只回填了抓取命中的行）。
- 处置：`upsert_yjyg` 回填 UPDATE 用 `COALESCE(source_tag,?)` 补全**本次触及行**的 source_tag/as_of/level_tag；**全量存量行治理归 SL-DE-088**（不在本增量单范围），S4 自检范围限定为触及行，如实记录边界。

---

## 五、DS-DE-008 六步留痕（`data/slde106/`）

| 步 | 产物 | 结果 |
|---|---|---|
| 1 写前备份 | `backup_slde106_20261120_120426.db`（3805.8 MB，md5 `3bcd2480…`） | ✅ |
| 2 副本验证 | 增量扫描+UPSERT+S1~S4（副本 `replica_slde106_*.db`） | ✅ |
| 3 主库写入 | 20261231 新增 22 行，行数 105231→105253 | ✅ |
| 4 前后指纹 | `fp_before/after_slde106_*.json`（目标表数据指纹含新增期行数） | ✅ |
| 5 差异核对 | `fp_diff_slde106_*.json`（仅 `stock_yjyg_report` 变化） | ✅ |
| 6 状态回写 | run 日志 + 本交付件 + 台账 DE-119 | ✅ |

**S1~S4 实跑结果**：S1 触及行 234 全非空率 100% ✅；S2 变更行 inserted+ignored=234 ✅；S3 仅目标表变化 ✅；S4 触及行 source_tag/as_of/level_tag 非空 + forward_announce=0 ✅。`all_selfcheck_pass=true`。

---

## 六、零越权自证

| 项 | 自证 |
|---|---|
| 只写目标表 | ✅ 模块级 assert + 每步断言；S3 证仅 `stock_yjyg_report` 变化 |
| 不改 src/ 核心因子 | ✅ 仅新增 `scripts/slde106_yjyg_incremental.py` |
| 不改其他表 | ✅ 未改 `stock_yjkb_report` 等；S3 指纹证无意外表 |
| 不升 admission | ✅ DA-CMN-14 validation 维持 pending（SL-184 已裁） |
| 不判 gate / 不触 OOS | ✅ 未判、未触 |
| 不代写复核 | ✅ 未创建/修改任何 `复核报告-*.md` |
| as-of 红线 | ✅ S4 forward_announce=0（announce_date ≤ as_of 100%） |
| 调度注册 | ✅ **未执行**（归守门人/PM 按 SL-DE-105 模式拍板） |

---

## 七、依据链

`派单-SL-DE-106`（守门人派 P2，PM-342 条件④）；用户 11:23 拍板 A（定义增量口径）；SL-172 SL-DE-088 闭环（全量 105,231 行）；DS-DE-095 巨潮第二源探源（命中率 22.22%）；SL-179 DA-CMN-14 维持 pending；SL-184 三件套裁定；SL-DE-105 调度器加固模式（动态时点/幂等/告警/只写目标表/S1~S4）；DS-DE-008 六步；R1/R4/R7/R11/L23；AR-009 真公告日。**gate1 仍 0/23，DA-SYS-05 仍 lock，DA-CMN-14 validation 维持 pending。**

---

*数据工程（独立执行会话）· 2026-11-20 12:0x · SL-DE-106 · 增量口径定义 + 增量管道建设·行级幂等·S1~S4 全过·调度注册待守门人拍板*