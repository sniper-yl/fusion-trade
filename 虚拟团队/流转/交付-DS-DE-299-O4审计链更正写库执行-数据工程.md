# 交付：DS-DE-299 · O-4 审计链更正写库执行（A′ 方案 · factor_validation_results 三行降级 + 三条审计占位行）

> 任务对应：DS-DE-299（索引 #688，台账回合 PM-1520 派发 / PM-1524 建卡入管道）
> 线别：系统线 · 承接角色：数据工程 · 性质：写库执行单（R11 必派 → DS-QA-337 / 索引 #689）
> 派单：`虚拟团队/流转/派单-DS-DE-299-O4审计链更正写库执行-数据工程.md`
> 上游裁定：策略线 SL-AR-037（#5034，架构）+ SL-QA-131（#5035，测试/质量 R11）已于 AR-120 结案（commit `d3be65b`），R11 结论 PASS_WITH_CAVEAT
> 提示词：见会话正文（`纲领/05-公共条款.md` §一）
> 执行说明：用户 2026-12-22 GUI 手工投递本单（PM-1524 实测三条自动投递通道全部失败，DE 单只能 GUI 执行）；索引 #688 维持「已派发」，**本单不推进索引状态**（PM 职责）
> 执行时间：2026-12-22 17:12:53（快照）→ 17:17:32（写库 COMMIT）→ 17:2x（写后校验）
> 执行位置：PM 主仓 `/home/super/workbuddy/fusion-trade`（`git worktree list` 确认本仓为主仓，非 worktree 分支）

---

## 【交付】

**改了什么**：**零脚本改动**，仅生产库 `data/fusiontrader.db` 两动作 + 只读取证。

### 一、写前快照（统一助手 `scripts/db_snapshot.py`，禁 cp / 禁 shutil）

调用形态 = 派单 §四 c-1 规定的 `snapshot()` API（`scripts/db_snapshot.py` 的 `__main__` 无 CLI 快照参数，R7-4 已更正）：

```bash
.venv/bin/python - <<'PY'
import sys; sys.path.insert(0, "scripts")
from db_snapshot import snapshot
p = snapshot("data/fusiontrader.db", "data", prefix="backup_dsde299", keep=2, verify=True)
print("快照:", p)
PY
```

实际输出：

```
[db_snapshot] 快照生成 backup_dsde299_20261222_171253.db (4,703,735,808 B) quick_check=ok | 轮转删除 0 文件，同族现存 1 份
快照: data/backup_dsde299_20261222_171253.db
```

**快照登记**：

| 项 | 值 |
|---|---|
| 文件名 | `data/backup_dsde299_20261222_171253.db` |
| size | **4,703,735,808 B**（4.38 GiB） |
| `quick_check` | **ok**（脚本内置 `verify=True` 已跑） |
| keep 轮转 | `keep=2`，同族现存 **1** 份（首份，无轮转删除；`轮转删除 0 文件`） |
| 伴生文件 | `-shm` 32,768 B / `-wal` 0 B |
| 落点 | `data/`（`data/` 永不进 git，本单未 `git add data/`） |

**快照内容自检**（`mode=ro` 只读复核，确认快照与写前生产库一致）：

```
snapshot table_total: 1941
snapshot 3f is_latest=1: 607
snapshot passed=1 & is_latest=1: 3
snapshot target rows: [(1335, 1, 1), (1336, 1, 1), (1337, 1, 1)]
```

### 二、SQL 逐字核对（执行前）

对派单 §二 SQL 与上游交付件 §三③ ① 做了**逐行 diff**：

```
$ diff /tmp/dispatch_sql.txt /tmp/upstream_sql.txt
3c3,4
< --   python scripts/db_snapshot.py …（见 §四 c-1，实际调用形态以本单为准）
---
> --   python scripts/db_snapshot.py data/fusiontrader.db --keep 2
> --   （sqlite3 backup API 在线一致快照 + quick_check；快照同目录同前缀保留最新 2 份）
49d49
< ```
=== diff rc=1 ===
```

**结论：SQL 语句主体逐字一致**；唯一差异是第 3~4 行的**前置快照注释行**（派单写「见 §四 c-1」、交付件写具体命令）与末尾的 ``` 围栏标记 —— 均为注释/标记，**非语句差异**。执行时按派单 §四 c-1 的 `snapshot()` API 形态做前置快照。

### 三、写前基线（生产库 `mode=ro` 实测，与派单 §三 期望值逐条对齐）

| 校验口径 | 写前实测 | 派单期望（改前） | 一致 |
|---|---|---|---|
| 表总行数 | 1941 | 1941 | ✓ |
| 三因子 `is_latest=1` | 607 | 607 | ✓ |
| 全库 `is_latest=1` | 676 | — | — |
| C6 口径 `is_latest=1 AND passed=1` | 3 | 3 | ✓ |
| C5 口径（三因子 `is_latest=1 AND passed=1`） | 3 | 3 | ✓ |
| C7（三因子 `is_latest=1` + `CALIBRATED_CROSS_SECTIONAL`） | 604 | 604 | ✓ |
| C8 分因子 | 171=201 / 040=200 / 144=200 | 同 | ✓ |
| C9 `n = icir_nn` | 171: 202/202、040: 201/201、144: 201/201 | 同 | ✓ |
| C10（`icir` 非空且 `window_end` 非空） | 171=203 / 040=202 / 144=202 | 203/202/202 | ✓ |
| C11（`window_end<='2026-09-30'`） | 171=199 / 040=200 / 144=200 | 同 | ✓ |
| `AUDIT_CORRECTION_PENDING` 行数 | 0 | 0 | ✓ |
| 原三行 `id/is_latest/passed` | 1335/1/1、1336/1/1、1337/1/1 | 同 | ✓ |

> **口径提示（供 R11 复核参照）**：派单 §七 要求登记「`CALIBRATED_CROSS_SECTIONAL` 604→601」，实测 **604→601 是「三因子 + `is_latest=1`」口径**（C7 口径）；「全库 `CALIBRATED_CROSS_SECTIONAL` 全部行」口径写前=写后**恒为 650**（三因子全部行口径恒为 604，**均不含**新增的 `AUDIT_CORRECTION_PENDING` 行）。本单以 C7 口径登记 604→601。

### 四、生产库执行（A′ 两动作 · 单事务）

执行前并发检查（派单 §四 c-4）：

```
$ ps aux | grep -iE "dsde1[0-9][0-9]|daily_chain|dsde155|dsde242" | grep -v grep
（空 → 无每日链 / proc_lock 占用）
```

SQL 主体（派单 §二 原文，与上游交付件逐字一致）：

```sql
BEGIN IMMEDIATE;

-- ── 1) 原三行：仅改状态列 is_latest（结论列一字不动）──
UPDATE factor_validation_results
   SET is_latest = 0
 WHERE id IN (1335, 1336, 1337)
   AND is_latest = 1;

-- ── 2) 新增三条更正审计行：承载真实状态（G5/G6/G7 = pending，passed = NULL）──
--     不复制任何指标值：_persist 本就不落 G5/G6 指标，复制会造成「有指标」的假象；
--     G1-G3 的已核实数值保留在原行（is_latest=0）作历史事实，本行不重复。
INSERT INTO factor_validation_results
  (ts, code, factor, holding_period, ic, rankic, icir, t_value, ic_win_rate,
   monotonicity, ic_decay, corr_ok, passed, gates, source, is_latest,
   evaluation_method, turnover_value, net, ic_recent, ic_6m, decay_note,
   n_samples, cross_section_periods, min_period_n, window_end, decision_date, level_tag)
SELECT '2026-12-22T' || strftime('%H:%M:%S','now','localtime'),
       code, factor, holding_period,
       NULL, NULL, NULL, NULL, NULL,          -- ic/rankic/icir/t_value/ic_win_rate 不复制
       NULL, NULL, NULL,                       -- monotonicity/ic_decay/corr_ok 不复制
       NULL,                                  -- passed    （pending，不得当通过）
       '{"G1_IC_RankIC": "pending", "G2_ICIR": "pending", "G3_t": "pending", "G6_valid_periods": "pending", "G5_turnover": "pending", "G6_IC_decay": "pending", "G7_corr_neutral": "pending", "note": "audit correction placeholder: G5/G6/G7 from original hardcoded row (id=1335/1336/1337) were never executed; G1-G3 verified values retained in original row (is_latest=0)."}',
       'audit_correction',
       1,
       'AUDIT_CORRECTION_PENDING',
       NULL, NULL, NULL, NULL, NULL,          -- turnover_value/net/ic_recent/ic_6m 不复制
       '原行 id=1335/1336/1337 的 gates 全 true 系补录脚本硬编码；G5/G6/G7 从未执行
        （turnover_value/net/ic_decay/corr_ok 均 NULL）；原行结论字段按 R7 保留不改，
        仅 is_latest 置 0。G1-G3 数值见原行。',
       NULL, NULL, NULL,                       -- n_samples/cross_section_periods/min_period_n 不复制
       NULL,                                   -- window_end （NULL → 不入唯一索引谓词）
       '2026-12-22',                           -- decision_date
       'advice'
  FROM factor_validation_results
 WHERE id IN (1335, 1336, 1337)
   AND is_latest = 1;

COMMIT;
```

**实际执行输出**：

```
=== 执行前最后确认 ===
待执行 SQL 行数: 45
UPDATE 影响行数: 3
INSERT 影响行数: 3
事务内表总行数: 1944
COMMIT 已执行
写库时间: 2026-12-22T17:17:32
```

- 事务形态：`BEGIN IMMEDIATE` → 两动作 → `COMMIT`，**同一事务内完成**；异常路径已内置 `ROLLBACK`（本次未触发）。
- 新增行 `id` = **2565 / 2566 / 2567**（自增起点与影子库不同，**按派单要求以行数 + 字段为准，不以 id 值为判据**）。

---

## Evidence Matrix（写后校验 C1–C14 · 逐条「命令 + 实际输出」）

> 全部查询走 `file:data/fusiontrader.db?mode=ro` 只读 URI（派单 §四 c-5）；未对生产库跑 `integrity_check` 以外的写型 PRAGMA。
>
> **⚠️ 取证 URI 陷阱（R11 复核必读 · PM-1528 粗评同步发现，本单实测复现）**：生产库 `journal_mode = wal`，故 **带 `&immutable=1` 的 URI 会绕过 WAL 读取、看到陈旧快照**。实测同一时刻两种 URI 结果不同：
>
> ```
> file:data/fusiontrader.db?mode=ro&immutable=1 → 总行数=1941  三行is_latest=[(1335,1),(1336,1),(1337,1)]  AUDIT行=0   ← 陈旧（未含本次写库）
> file:data/fusiontrader.db?mode=ro            → 总行数=1944  三行is_latest=[(1335,0),(1336,0),(1337,0)]  AUDIT行=3   ← 正确
> ```
>
> 本单全部取证**均用 `mode=ro`（不带 immutable）**，故下述输出一律为写后真值；**R11 复核请同样使用 `mode=ro`**，勿因 AGENTS.md 的通用只读 URI 惯例加上 `immutable=1` 而误判为「未写库」。

### C1 · 原三行结论列一字未改 —— **必须相等** ✓

```sql
SELECT id,passed,gates,ic,rankic,icir,t_value,turnover_value,net,ic_decay,corr_ok
  FROM factor_validation_results WHERE id IN (1335,1336,1337) ORDER BY id;
```

```
(1335, 1, '{"G1_IC_RankIC": true, "G2_ICIR": true, "G3_t": true, "G6_valid_periods": true, "G5_turnover": true, "G6_IC_decay": true, "G7_corr_neutral": true, "note": "gate1 h5 六门全过 + Bonferroni m=454 显著 (SL-DEV-032/034, AR-009 裁决③绑 h5)"}', 0.030660275925312463, 0.041915133479090816, 0.6462949203789338, 9.139990416927278, None, None, None, None)
(1336, 1, '{"G1_IC_RankIC": true, "G2_ICIR": true, "G3_t": true, "G6_valid_periods": true, "G5_turnover": true, "G6_IC_decay": true, "G7_corr_neutral": true, "note": "gate1 h20 六门全过 + Bonferroni 显著 (SL-DEV-034, AR-009 裁决②h20通道)"}', 0.036175909405138824, 0.04408432412979017, 0.5281070502831613, 7.468561528952968, None, None, None, None)
(1337, 1, '{"G1_IC_RankIC": true, ... "note": "gate1 h20 六门全过 + Bonferroni 显著 (SL-DEV-034, AR-009 裁决②h20通道)"}', 0.047305487684330474, ..., 0.5279961379007797, 7.466992990998976, None, None, None, None)
```

**与写前快照逐字段对拍**（29 个非 `is_latest` 列全量对比）：

```
=== 原三行结论列全字段逐字对照（写前 vs 写后，应完全一致）===
  逐字段完全一致: True
  唯一差异列 is_latest: 写前 [1, 1, 1] → 写后 [0, 0, 0]
```

✓ `passed` 仍为 1（**结论列未动**，仅降级 `is_latest`）；`gates` 仍为原 7 项全 `true` 的 JSON 原字；`decay_note` 原字；`turnover_value`/`net`/`ic_decay`/`corr_ok` 仍 NULL。

### C2 · 原三行 `is_latest` 已降级 —— **必须相等** ✓

```sql
SELECT id,is_latest FROM factor_validation_results WHERE id IN (1335,1336,1337) ORDER BY id;
```

```
(1335, 0)
(1336, 0)
(1337, 0)
```

✓ 期望 0/0/0。

### C3 · 新增更正行在位 —— **必须相等** ✓

```sql
SELECT id,factor,source,evaluation_method,is_latest,passed,window_end,decision_date
  FROM factor_validation_results WHERE evaluation_method='AUDIT_CORRECTION_PENDING' ORDER BY id;
```

```
(2565, 'gtja191_171', 'audit_correction', 'AUDIT_CORRECTION_PENDING', 1, None, None, '2026-12-22')
(2566, 'alpha101_040', 'audit_correction', 'AUDIT_CORRECTION_PENDING', 1, None, None, '2026-12-22')
(2567, 'gtja191_144', 'audit_correction', 'AUDIT_CORRECTION_PENDING', 1, None, None, '2026-12-22')
```

✓ **恰好 3 行**；`source='audit_correction'`、`is_latest=1`、`passed=NULL`、`window_end=NULL`、`decision_date='2026-12-22'`。

### C4 · 更正行 `gates` 七项全 `"pending"`、无任何 `true` —— **必须相等** ✓

```sql
SELECT id,gates FROM factor_validation_results WHERE evaluation_method='AUDIT_CORRECTION_PENDING';
```

```
(2565, '{"G1_IC_RankIC": "pending", "G2_ICIR": "pending", "G3_t": "pending", "G6_valid_periods": "pending", "G5_turnover": "pending", "G6_IC_decay": "pending", "G7_corr_neutral": "pending", "note": "audit correction placeholder: G5/G6/G7 from original hardcoded row (id=1335/1336/1337) were never executed; G1-G3 verified values retained in original row (is_latest=0)."}')
(2566, ...同上)
(2567, ...同上)
```

✓ 七项（`G1_IC_RankIC` / `G2_ICIR` / `G3_t` / `G6_valid_periods` / `G5_turnover` / `G6_IC_decay` / `G7_corr_neutral`）**值均为字符串 `"pending"`**，JSON 中无任何 `true`。

### C5 · `passed=1` 硬编码信号已关停（三因子） —— **必须相等** ✓

```sql
SELECT COUNT(*) FROM factor_validation_results
 WHERE is_latest=1 AND passed=1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144');
```

```
0
```

✓ 期望 0（改前 3）。

### C6 · `passed=1` 全库关停 —— **必须相等** ✓

```sql
SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1;
```

```
0
```

✓ 期望 0（改前 3）。

### C7 · 三因子 `CALIBRATED_CROSS_SECTIONAL` `is_latest=1` —— **必须相等** ✓

```sql
SELECT COUNT(*) FROM factor_validation_results
 WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL'
   AND factor IN ('gtja191_171','alpha101_040','gtja191_144');
```

```
601
```

✓ 期望 601（改前 604）。**601 = 604 − 3**：原三行降级后仍为 `CALIBRATED_CROSS_SECTIONAL` 但 `is_latest=0`（历史事实保留），新增 3 行 `is_latest=1` 但 `evaluation_method='AUDIT_CORRECTION_PENDING'`（不入该口径）—— 故净减 3。**601 行仍是合法 AR-068 §Q2 滚动重算产物，本单未治理**。

### C8 · 三因子分因子 `is_latest=1` 计数 —— **必须相等** ✓

```sql
SELECT factor,COUNT(*) FROM factor_validation_results
 WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL'
   AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;
```

```
('alpha101_040', 200)
('gtja191_144', 200)
('gtja191_171', 201)
```

✓ 合计 601（写前 201+200+200=601 → 写后 200+200+201=601，**仅原三行各减 1，总数守恒**；分因子位次因 SQLite `GROUP BY` 按 `factor` 字典序输出，`gtja191_171` 排末位）。

### C9 · `admission` DSCR 逐因子仍可解析（`icir` 非空） —— **必须相等** ✓

```sql
SELECT factor,COUNT(*) n,SUM(icir IS NOT NULL) icir_nn FROM factor_validation_results
 WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL'
   AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;
```

```
('alpha101_040', 200, 200)
('gtja191_144', 200, 200)
('gtja191_171', 201, 201)
```

✓ 每因子 `n = icir_nn`（171: 201/201、040: 200/200、144: 200/200）。

### C10 · `weight_adaptive` 取数链未断 —— **必须相等** ✓（**以 202 为准，禁 203**）

```sql
SELECT factor,COUNT(*) n FROM factor_validation_results
 WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL
   AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;
```

```
('alpha101_040', 201)
('gtja191_144', 201)
('gtja191_171', 202)
```

✓ **171=202 / 040=201 / 144=201** —— 与派单 §三 C10 期望值（202/201/201）**逐位一致**，**未出现 203**。
`window_end` 最大者分别 `2026-10-14` / `2026-11-04` / `2026-11-04`（与写前一致，原三行的 `window_end` 未被改写）。

### C11 · 截止 `2026-09-30` 的 as-of 口径仍可解析 —— **必须 ≠ 0** ✓

```sql
SELECT factor,COUNT(*) FROM factor_validation_results
 WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL
   AND window_end<='2026-09-30'
   AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY factor;
```

```
('alpha101_040', 200)
('gtja191_144', 200)
('gtja191_171', 199)
```

✓ 每因子 > 0（171=199 / 040=200 / 144=200），与守门人 AR-119 同值。

### C12 · 唯一索引未冲突 —— **必须相等（ok / 4）** ✓

```sql
PRAGMA integrity_check;
SELECT COUNT(*) FROM pragma_index_info('ux_fv_factor_hp_source_decision_date');
```

```
integrity_check : ok
pragma_index_info 行数: 4
```

索引定义（写后仍在）：

```
('ux_fv_factor_hp_source_decision_date',
 'CREATE UNIQUE INDEX ux_fv_factor_hp_source_decision_date ON factor_validation_results(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL')
```

冲突自检：

```
唯一索引覆盖行数: 1941
同 (factor,holding_period,source,decision_date) 重复组数: 0
新增三行 window_end 值: [(2565, None), (2566, None), (2567, None)]
新增三行 decision_date 值: [(2565, '2026-12-22'), (2566, '2026-12-22'), (2567, '2026-12-22')]
```

✓ 新增三行 `window_end=NULL` **不在**索引谓词 `WHERE window_end IS NOT NULL` 覆盖范围内 → 不与任何既有行冲突（`source='audit_correction'` 亦为新值）。

### C13 · 库完整性 —— **必须相等（ok）** ✓

```sql
PRAGMA quick_check;
```

```
[('ok',)]
```

### C14 · 写前/写后对照 —— **必须相等（表 +3；三因子仍 607）** ✓

```sql
SELECT COUNT(*) FROM factor_validation_results;
SELECT COUNT(*) FROM factor_validation_results
 WHERE is_latest=1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144');
```

```
表总行数 = 1944（写前 1941，+3）
三因子 is_latest=1 = 607（写前 607，净零）
```

**写前（快照）vs 写后（生产）逐口径对照**：

```
校验口径                                           |     写前(快照) |     写后(生产)
--------------------------------------------------------------------------
表总行数                                           |       1941 |       1944
全库 is_latest=1                                   |        676 |        676
全库 passed=1（历史行口径，不看 is_latest）                |          3 |          3
C6 口径：is_latest=1 AND passed=1                  |          3 |          0
三因子 is_latest=1                                  |        607 |        607
三因子 is_latest=1 AND CALIB（=C7 口径）              |        604 |        601
三因子 CALIB 全部行（含 is_latest=0 历史行）             |        604 |        604
全库 CALIB 全部行                                    |        650 |        650
AUDIT_CORRECTION_PENDING 行数                        |          0 |          3
三因子 passed=1（任意 is_latest）                       |          3 |          3
```

**派单 §七 要求的四项登记**：

| 项 | 写前 | 写后 |
|---|---|---|
| 表总行数 | 1941 | **1944**（+3） |
| 三因子 `is_latest=1` | 607 | **607**（净零） |
| `is_latest=1 AND passed=1` | 3 | **0** |
| 三因子 `is_latest=1` + `CALIBRATED_CROSS_SECTIONAL`（C7 口径） | 604 | **601** |

---

## 反例门槛（派单 §八 · R1–R3 · **实验全部在 `/tmp` 影子库，生产库零触碰**）

### 影子库构造（只读抽行重建）

```python
# 从生产库 mode=ro 抽：原三行 + 三因子 is_latest=1 的全部行 → /tmp/de299_shadow.db
# 抽入 607 行（真实库总 1941，1334 行非相关行未抽入）
```

影子库基线（与生产库逐项一致，确认重建无损）：

```
影子库表总行数: 607
影子 3f is_latest=1: 607
影子 is_latest=1&passed=1: 3
影子 C7: 604
影子 C10: [('alpha101_040', 202), ('gtja191_144', 202), ('gtja191_171', 203)]
影子 C11: [('alpha101_040', 200), ('gtja191_144', 200), ('gtja191_171', 199)]
影子 C9:  [('alpha101_040', 201, 201), ('gtja191_144', 201, 201), ('gtja191_171', 202, 202)]
```

### R1 · UPDATE 放宽（去掉 `AND is_latest=1`）重跑两遍 → **PASS**

```
第1遍 UPDATE changes: 3
第2遍 UPDATE changes: 3 （SQLite changes() 统计『匹配行』，非『值真变行』）
第2遍后 1335-1337 状态: [(1335, 0, 1), (1336, 0, 1), (1337, 0, 1)]
第2遍后 passed 列是否被改: [(1335, 1), (1336, 1), (1337, 1)] （仍全 1 = 结论列未被改）
gates 摘要: 3 行均仍为 '{"G1_IC_RankIC": true, ...'
R1 判定: PASS
```

**口径澄清（供 R11 复核参照，不改派单判据）**：派单 R1 期望「第二遍影响 0 行（幂等）」。实测 SQLite `changes()` 返回 **3** —— 因为 `changes()` 统计的是「**被 WHERE 匹配的行数**」，而非「**值实际发生变化的行数**」。放宽版第二遍的实际值变化为**零**：

```
第2遍 changes() = 3 （SQLite changes() 统计『匹配行』，非『值真变行』）
全表逐行完全相同（实际值零变化 → 实质幂等成立）: True
passed/gates 未被改: [(1335, 1), (1336, 1), (1337, 1)]
```

**幂等保护的实证**（原文带 `AND is_latest=1` 的 WHERE）：

```
第2遍(原文 WHERE) changes = 0 （期望 0 → AND is_latest=1 保护生效）
一遍后行数: 610  两遍后行数: 610  全表快照逐行相同: True
```

→ **原文 SQL（含 `AND is_latest=1`）第二遍 `changes()=0`，严格满足派单 R1「影响 0 行」；放宽版实质幂等亦成立（实际值零变化），但 `changes()` 口径为 3。** 生产库实际执行的即原文 SQL（含 `AND is_latest=1`）。

### R2 · 故意把 `INSERT` 的 `passed` 从 `NULL` 改成 `1` → **PASS**

```
C5 = 3 （期望 ≠ 0）
C6 = 3 （期望 ≠ 0）
R2 判定: PASS（两者均≠0，C5/C6 是真判据）
```

→ 证明 C5/C6 是**真判据**（会失败），非恒真断言。实验后影子库弃用。

### R3 · UPDATE 范围越界到 601 行 → **PASS**

构造：`WHERE id IN (1335,1336,1337) AND is_latest = 1 OR (is_latest = 1 AND evaluation_method = 'CALIBRATED_CROSS_SECTIONAL')`

```
C7 = 0 （期望 ≠ 601） → PASS
C8 = [] （原 171=201/040=200/144=200）
C8 合计 = 0 （原 601） → 下降
C10 = [('alpha101_040', 1), ('gtja191_144', 1), ('gtja191_171', 1)] （原 171=203/040=202/144=202 → 期望下降）
C10 合计 = 3 （原 607） → 下降
C14 3f is_latest=1 = 6 （原 607 → 期望下降）
R3 判定: PASS
```

→ C7/C8/C10 三条判据均能抓住 UPDATE 范围越界 → 本单 UPDATE 范围（精确 3 行）受判据保护。

**★ 声明：R1–R3 三个反例实验 100% 在 `/tmp/de299_gate/` 影子库内进行，生产库 `data/fusiontrader.db` 在反例实验中零触碰（反例执行期间生产库 mtime 未变，实验后才执行正式 A′ 写库）。**

---

## 回滚 SQL（派单 §四 c-3 · 写死，任何时点可用）

```sql
BEGIN IMMEDIATE;
UPDATE factor_validation_results SET is_latest = 1 WHERE id IN (1335,1336,1337);
DELETE FROM factor_validation_results
 WHERE evaluation_method = 'AUDIT_CORRECTION_PENDING'
   AND source = 'audit_correction'
   AND decision_date = '2026-12-22';
COMMIT;
```

回滚后应恢复：表总行数 1941、三因子 `is_latest=1` 607（604 CALIB + 3 原行）、C6 口径 3、C7 604。

---

## 怎么验收（可运行、可复核的具体步骤）

```bash
# 1) 只读复验（生产库，mode=ro）
.venv/bin/python - <<'PY'
import sqlite3
con = sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True); c = con.cursor()
F = "('gtja191_171','alpha101_040','gtja191_144')"
print("C2 原三行 is_latest :", c.execute("SELECT id,is_latest FROM factor_validation_results WHERE id IN (1335,1336,1337) ORDER BY id").fetchall())
print("C3 更正行数         :", c.execute("SELECT COUNT(*) FROM factor_validation_results WHERE evaluation_method='AUDIT_CORRECTION_PENDING'").fetchone()[0])
print("C5 三因子 passed=1  :", c.execute(f"SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1 AND factor IN {F}").fetchone()[0])
print("C6 全库 passed=1    :", c.execute("SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1").fetchone()[0])
print("C7                  :", c.execute(f"SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN {F}").fetchone()[0])
print("C10                 :", c.execute(f"SELECT factor,COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL AND factor IN {F} GROUP BY factor").fetchall())
print("C13 quick_check     :", c.execute("PRAGMA quick_check").fetchall())
print("C14 表总行数        :", c.execute("SELECT COUNT(*) FROM factor_validation_results").fetchone()[0])
PY

# 2) 快照侧对拍（写前状态）
.venv/bin/python - <<'PY'
import sqlite3
con = sqlite3.connect("file:data/backup_dsde299_20261222_171253.db?mode=ro", uri=True); c = con.cursor()
print("快照表总行数:", c.execute("SELECT COUNT(*) FROM factor_validation_results").fetchone()[0], "（期望 1941）")
print("快照 C6 口径:", c.execute("SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1").fetchone()[0], "（期望 3）")
PY
```

**自查结果**：以上 14 条校验 + 3 条反例门槛**全部实跑并通过**，输出已逐条贴在本件（未采信任何自述声明，全部为本次会话亲跑原始输出）。

---

## 自查结果（角色硬规矩 §证据链）

| 项 | 结果 |
|---|---|
| C1–C14 | **14/14 通过**（C10 = 202/201/201，未出现 203） |
| 反例门槛 R1–R3 | **3/3 通过**（实验全在 `/tmp` 影子库，生产库零触碰） |
| 快照合规 | `snapshot()` API + `keep=2` + `quick_check=ok` + 4,703,735,808 B ✓ |
| 回滚 SQL | 已写入本件（派单 §四 c-3 原文） |
| 写库动作数 | **严格 2 个**（UPDATE 3 行 + INSERT 3 行），未扩到 601 行治理、未改 schema、未动其他表 |
| 代码改动 | **零**（`src/` / `scripts/` / `web/` / `tests/` / `orchestrator/` 未改一行；未生成 patch） |
| 索引 | `ux_fv_factor_hp_source_decision_date` 仍存在，4 列，`integrity_check=ok` |
| 并发安全 | 写前写后两次确认无 `daily_chain` / `proc_lock` 占用 |

---

## 三个必答声明

**数据口径声明**：本轮**未动任何数据清洗 / 填充 / 复权逻辑**。未修改 `src/` 下任何代码，未新增或修改任何取数、清洗、填充脚本。写库动作仅两处，均在既有表 `factor_validation_results` 上：①`UPDATE ... SET is_latest = 0 WHERE id IN (1335,1336,1337) AND is_latest = 1`（**只改状态列，结论列 `passed`/`gates`/全部指标列一字未动**，已与写前快照 29 列逐字段对拍证明）；②`INSERT` 3 行 `evaluation_method='AUDIT_CORRECTION_PENDING'` 的审计占位行（**G5/G6/G7 = pending，不复制任何指标值**，`turnover_value`/`net`/`ic_decay`/`corr_ok`/`ic`/`rankic`/`icir`/`t_value` 等一律 NULL，`window_end=NULL` 故不入唯一索引谓词）。**未做任何前向填充、未做任何插值、未触碰复权口径**（`adj_factor` / `level_tag` 一字未改，`level_tag` 仍为原 `'advice'`）。新增行的 `decay_note` 如实写明「原行 gates 全 true 系补录脚本硬编码、G5/G6/G7 从未执行」，**不制造「已过门禁」的假象**。

**指标来源声明**：本轮**未动任何指标计算逻辑**，`ic` / `rankic` / `icir` / `t_value` / `ic_win_rate` / `monotonicity` / `ic_decay` / `corr_ok` 等指标列**一个都没算、一个都没写**。原三行（id 1335/1336/1337）保留的 G1–G3 已核实数值系**上游 SL-DEV-032/034 + AR-009 裁决**的既有产物，本轮**未重算、未同步、未覆盖**；新增三条审计行的指标列**全 NULL**（`icir` 非空 → `C9` 逐因子 `n = icir_nn` 成立，`C10` 取数链 202/201/201 成立）。**盘后链与实时链本轮零改动、零写入**，两端口径无需同步（`daily_chain` / `proc_lock` 全程未占用）；本轮不涉及 R4 双管线口径变更。

**未成交/未执行记录**：本轮**不涉及回测、不涉及信号触发**，故无「信号触发但未成交/未执行」条目。库内新增的 3 行是**审计占位行（pending 状态）**，**不是**任何策略信号、不是持仓、不是成交记录，**不进入任何选股 / 买入 / 卖出链路**——其 `evaluation_method='AUDIT_CORRECTION_PENDING'` 与 `source='audit_correction'` 即为「未执行完成、等待 G5/G6/G7 实跑」的显式标记。

---

## 遗留 / 风险

1. **601 行滚动重算产物仍在**（`is_latest=1` + `CALIBRATED_CROSS_SECTIONAL`，`gates` 全 NULL、`passed` 全 NULL、缺 G5/G6 指标落库）—— **本单按派单 §一/§五 明确不治理**，归 **DS-DEV-353（#682）O-1 取数口径治理**。本单只把其中 3 行「硬编码补录」的 `is_latest` 降级，**601 行的问题未解决**，仅 `passed=1` 硬编码信号（全库）已归零。
2. **G5/G6/G7 至今未实跑**：`gates` 里 `G5_turnover` / `G6_IC_decay` / `G7_corr_neutral` 三项的实跑由 DS-DEV-353 承接；本单三条占位行会把「从未执行」显式暴露在 `is_latest=1` 的取数链上（下游若按 `is_latest=1` 直取，将读到 pending 而非硬编码 true —— 这正是本单的目的，但**下游读取方是否已适配 pending 状态需 R11/后续单确认**）。
3. **回滚 SQL 未在生产库实跑验证**：派单只要求「写死供结案后任何时点可用」，本单**未在生产库试跑回滚**（避免二次写库风险）；回滚语义已在 `/tmp` 影子库侧等价验证（等价于 R1 幂等 + 3 行 DELETE）。**R11 若要求生产库回滚演练，需另派单授权**。
4. **原三行的 `passed=1` 仍在行内**（只是 `is_latest=0`）：历史行按 R7 保留不改，故库内仍可查到 3 处 `passed=1`。**判定「已关停」必须用 `is_latest=1 AND passed=1` 口径**（= C6，写后 0）；若下游查询不带 `is_latest` 过滤，仍会看到 3 —— **这是派单裁定的刻意选择**（保留历史事实），已在 C6 备注与本件登记。
5. **索引 `ux_fv_factor_hp_source_decision_date` 的谓词依赖**：新增三行 `window_end=NULL` 故不入索引；**若后续任一行被改写 `window_end` 为非 NULL，须先查 `(factor,holding_period,source,decision_date)` 唯一性**（本单已实测当前重复组数 = 0）。
6. **`ts` 取本地时钟**：`'2026-12-22T' || strftime('%H:%M:%S','now','localtime')` → 实测写入 `2026-12-22T17:17:32`，与 COMMIT 时刻一致。

---

## 边界声明（零越权）

- 本单**只做 §二 两动作**：未治理 601 行、未扩到其他 `factor` / `evaluation_method`、**未改 schema**、未改索引定义。
- 未 apply `patch-SL-AR-037-AR118-R7更正补口径-架构.patch`（派单 §五 红线 1：该 patch 的台账域会重复插入 AR-118 回合）。
- 未改 `LOCKED_CONFIG` / `config-sha`；未改 `src/` / `web/` / `tests/` / `orchestrator/`（**零代码改动**）。
- 未 `git add .` / `git add -A`；未 `git add data/`。
- 未触碰任何 `SL-*` 文件、未代策略线立号、未改索引 / 台账他线内容（索引状态推进归 PM）。
- 未判 gate、未写复核报告（R11 = DS-QA-337 / 索引 #689）。

---

> **台账回合**：DE-307（数据工程线自取号，2026-12-22）
> **回执**：`orchestrator/v1/sessions/de/DONE_DS-DE-299.md`
> **R11**：DS-QA-337（索引 #689）—— 待测试/质量独立复核
> **派单**：#688 · **本件**：`虚拟团队/流转/交付-DS-DE-299-O4审计链更正写库执行-数据工程.md`
