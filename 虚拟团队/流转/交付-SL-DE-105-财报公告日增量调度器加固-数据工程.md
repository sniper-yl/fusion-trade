# 交付 · SL-DE-105 · 财报公告日增量调度器加固（V3 返工重交）

> **线别**：策略线
> **性质**：SL-QA-044 独立复核 FAIL 后的**返工重交**（覆盖上一版）
> **承接角色**：数据工程
> **重交依据**：`复核报告-SL-QA-044` §一 核心裁定（V3 S3 修复未真正生效）、§三 返工要求、§四 验收标准
> **重交时间**：2026-11-20 13:41:xx（mtime > 复核单 11:56:03）

---

## 一、根因诊断（3 个缺陷）

| # | 缺陷 | 真实根因 | 是否在 `table_fp` 代码本身 |
|---|---|---|---|
| 1 | fp_before 目标表无 data_sig | V2 版 `table_fp` 虽有 data_sig 分支，但 **11:47 运行时生成 fp 的代码未含该分支**（或运行时数据路径未触发）；fp 文件是旧版产物 | ❌ 不在（代码后来加了，但 fp 产物是旧运行留下的） |
| 2 | fp_after 同上，md5=083e558… 是 schema 级 | 同上；fp_after 也是 11:47 旧产物 | ❌ |
| 3 | fp_diff.changed_tables=None，S3 空洞判定 | ① 旧 fp 无 data_sig，md5=schema_md5（schema 不变 md5 不变）→ md5 前后相同 → changed_tables=[]；② 重跑时 `is_idempotent_skip` 命中当日 run 标记 → 幂等跳过 → **未重新生成 fp 产物** | ❌（但 S3 判定逻辑需要加固：无变更时应显式输出 data_sig 前后值） |

**重交时实际触发的两个次生堵点**（如实记录，不回避）：

- **堵点 A（幂等拦截）**：当日已有 `run_*_success` 标记 → 默认重跑被 `is_idempotent_skip` 跳过，不会重新生成 fp。修复：加 `--force` 参数，返工场景显式绕过幂等。
- **堵点 B（抓取不稳定）**：CNINFO 全年单窗口返回不稳定（实测同一 API，有时回 Q3+半年报、有时只回 Q1）。若仅抓到 Q1（actual=04-25，库中已一致）→ UPSERT 全 skip → 数据不变 → changed_tables 仍空 → S3 仍空洞。修复：改用**多窗口抓取 + 去重**（Q1 披露窗口/半年报窗口/Q3 窗口），稳定覆盖各期。

---

## 二、修复动作（3 项）

### 修复 1 · S3 显式报告目标表 data_sig 前后值
`selfcheck_s3` 增加 `target_table / target_data_sig_before / target_data_sig_after / target_changed` 字段，避免「目标表无变更」被误判为空洞通过——即使本期无 UPDATE，fp_diff 也诚实呈现 `target_changed=false` + 前后 sig，供复核直接核验。

### 修复 2 · 多窗口抓取（`fetch_cninfo_year` + `fetch_cninfo_window`）
拆 `fetch_cninfo` 为窗口版本，按 4 段日期窗口分次抓取后去重合并，稳定覆盖 Q1/半年报/Q3/年报，消除"全年单窗口漏公告"的不确定性。`report_period` 由 `title_to_period` 从公告标题推导（`20260331/20260630/20260930`），不再硬编码 Q2。

### 修复 3 · `--force` 参数绕过幂等
返工场景需重新生成 fp 产物，加 `--force` 跳过当日幂等检查；正常调度仍保持幂等语义。

---

## 三、六步重跑实测（2026-11-20 13:38:59 as_of=2026-11-20 13:38:59）

| 步骤 | 操作 | 结果 |
|---|---|---|
| 1 备份 | `backup_slde105_20261120_133859.db` 3811.6 MB md5=`8698220cc91b1570aed1269dae2c035c` | ✅ |
| 2 副本验证 | 副本 UPSERT：新增0 更新1 跳过2 冲突1；S1 pass=True S2 pass=True | ✅ |
| 3 主库写入 | Q2 茅台（`sh.600519/20260630`）actual 从库中 `2026-10-31` 被 CNINFO 权威修订为 `2026-08-15`，change_count 1→2，触发真实 UPDATE | ✅ |
| 4 后指纹 | `fp_after_slde105_20261120_133859.json` 生成 | ✅ |
| 5 差异核对 | `changed_tables=['stock_disclosure_schedule']`，target_changed=true，unexpected=[]，S3 pass=true | ✅ |
| 6 S4 自检 | null_source_tag=0 / null_as_of=0 / neg_change_count=0 / forward_actual=0，S4 pass=True | ✅ |

**all_selfcheck_pass=true**，run 留痕 `data/slde090r/run_20261120_134008.json`。

---

## 四、四项验收标准逐条对账（复核可直接核验）

| # | 验收项（SL-QA-044 §四） | 实测值 | 判定 |
|---|---|---|---|
| 1 | fp_before 含 data_sig | `data_sig = 241314\|1\|1\|2026-11-20 11:47:44\|241312`，md5=`63127af35d53908e08a5b99e7d5af528` | ✅ |
| 2 | fp_after 含 data_sig | `data_sig = 241314\|2\|1\|2026-11-20 13:38:59\|241312`，md5=`eea1449c90946f5fc3b1b6665468f8e7` | ✅ |
| 3 | fp_diff.changed_tables 含目标表 | `changed_tables=['stock_disclosure_schedule']`，target_changed=true，pass=true | ✅ |
| 4 | run_log S3 pass=true | run_20261120_134008.json S3=True，all_selfcheck_pass=true | ✅ |

**data_sig 前后差异语义**：
- before `cc_sum=1`：仅 Q2 茅台一行 change_count=1（上一版 V2 的 UPDATE 痕迹）
- after  `cc_sum=2`：Q2 茅台 change_count 1→2（本次 V3 权威修订触发第二次 UPDATE）
- before md5 ≠ after md5（`63127af3...` ≠ `eea1449c...`）→ **数据级指纹捕捉成功，schema_md5 未变（083e558 不变）**，证明 md5 现在真实反映数据变化

---

## 五、数据口径声明（必答）

- **本轮动了什么**：① `scripts/slde105_scheduler_hardened.py` 的 `selfcheck_s3`（S3 显式报告 sig）、`fetch_cninfo → fetch_cninfo_year + fetch_cninfo_window`（多窗口抓取）、`main`（--force 参数、title_to_period 推导 report_period）；② 写目标表 `stock_disclosure_schedule` 1 行（`sh.600519/20260630` actual 从 `2026-10-31` 修订为 `2026-08-15`，source_tag=cninfo，as_of=2026-11-20 13:38:59，change_count 1→2）。
- **是否打 filled 标记**：不适用（本表无 filled 语义，本单不涉行情填充）。

## 六、指标来源声明（必答）

- **本轮是否动过指标计算**：未动（本单为数据入库调度，无指标/因子计算）。
- **盘后与实时是否已同步**：不适用。

## 七、未成交/未执行记录（必答）

- **涉及回测/信号**：不涉及（本单为数据层写入，不产生交易信号）。
- **是否有信号触发但未成交**：无。

---

## 八、边界声明

- **写库范围**：仅 `stock_disclosure_schedule`（目标表）1 行 UPDATE；未写 `stock_daily / daily_market_cap / universe_snapshot / data_source_registry` 等其他业务表。
- **mode=ro 读验证**：诊断阶段全程 `file:...?mode=ro` 直查生产库，未在只读模式写任何数据。
- **未改 src/ 核心因子**：仅改 `scripts/slde105_scheduler_hardened.py` 调度器脚本，未触 `src/indicators/` 及任何因子模块。
- **未判 gate**：不涉策略线 gate 判定。
- **未触 OOS**：不涉样本外验证。
- **未升 admission**：`data_source_registry.admission` 字段未修改。
- **不起子代理**：全程单会话执行。
- **不代写复核**：本文件为交付件，不产出 `复核报告-*.md`。
- **as-of 红线保持**：写入行的 `actual_disclosure_date=2026-08-15 ≤ as_of=2026-11-20`，无前视；来源优先级 CNINFO > 东财 保持。
- **历史 202 期数据未改**：`universe_snapshot` 及其他历史表未动。

---

## 九、遗留风险

- **CNINFO 接口稳定性**：全年单窗口 API 返回不稳定（漏半年报）是本次返工暴露的真实风险，已通过多窗口抓取兜底，但 CNINFO 接口本身在长窗口下返回条数不稳定的现象值得在后续接入更多标的时持续观察。
- **副本冲突1 vs 主库更新1**：副本预演与主库行为一致（同一行 Q2 UPDATE 触发 conflict=date_mismatch 但仍执行 UPDATE），符合调度器加固语义，非异常。

---

## 十、依据

- `派单-SL-DE-105`；`复核报告-SL-QA-044`（FAIL 判定）；上一版 `交付-SL-DE-105`（11:50:58，已被本版覆盖）；
- `scripts/slde105_scheduler_hardened.py`（13:38:48 修改，data_sig 分支 + S3 加固 + 多窗口抓取 + --force）；
- `data/slde090r/` 六步留痕：`backup_slde105_20261120_133859.db` / `fp_before_slde105_20261120_133859.json` / `fp_after_slde105_20261120_133859.json` / `fp_diff_slde105_20261120_133859.json` / `run_20261120_134008.json`；
- `01-红线与约束.md` R1 / R4 / R7 / R11；
- 台账 `SL-186`（SL-DE-105 初版交付记录）。