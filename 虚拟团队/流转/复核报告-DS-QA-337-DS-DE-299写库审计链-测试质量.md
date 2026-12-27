# 复核报告 · DS-QA-337 · DS-DE-299 O-4 审计链更正写库执行（A′ 方案）· R11 独立复评（返工合规版）

> **单号**：DS-QA-337（#689，test-review）｜ **被复核**：DS-DE-299（#688，待复核）｜ **承接角色**：测试/质量（真独立会话，非 PM / 数据工程 / 守门人）
> **复核对象**：`交付-DS-DE-299-O4审计链更正写库执行-数据工程.md`（mtime 2026-12-22 17:31:05 / 31,271B）｜ **粗评**：`粗评-DS-DE-299-O4审计链更正写库执行-PM.md`（17:31:11）
> **复核派单**：`派单-DS-QA-337-独立复评-DS-DE-299写库审计链-测试质量.md`（现 mtime 2026-12-22 23:54:05，含 §五 R7 更正注记；原派发 17:39:17 / 8,345B）
> **本报告 mtime**：2026-12-23 00:3x（晚于派单 23:54:05 / 交付 17:31:05 / 粗评 17:31:11，满足 R11.1）
> **被核库**：主库 `data/fusiontrader.db`（WAL 模式）｜ 写前快照 `data/backup_dsde299_20261222_171253.db`（4,703,735,808B）
> **返工依据**：台账 PM-1536（受理检查不过 → 打回 check）：缺「三必答声明」+「Evidence Matrix」、B5 CAVEAT-2 事实错误。本版按派单 §一 §四/§五逐条补齐并更正；B1–B6 结论独立复跑确认（PM-1536 允许不再重做，但为填 Evidence Matrix 仍逐项自跑并落原始输出）。
> **取证方式**：全程 `python3 -I` + `mode=ro` 只读；并发探针至多 1 个（§五 更正 2）；全库 `integrity_check` / `quick_check` 禁跑，改有界等价证据链（§五 更正 1）；唯一写操作在 `/tmp/qa337r/` 影子库，生产库零二次写。

## 〇、三必答声明（派单 §四-3 / PM-1536 必填）

1. **数据口径声明**：本复核对象为系统线 `factor_validation_results` 表的两动作写库更正（UPDATE 3 行 `is_latest` + INSERT 3 行 `AUDIT_CORRECTION_PENDING`），**非交易执行、非回测重跑、非新增因子评估**。主库为 WAL 模式，`mode=ro` 为唯一正确的写后态读法；`mode=ro&immutable=1` 忽略 WAL，只能读主文件当前页（写库当时为写前态，当前 WAL 已 checkpoint 故两写法均读到 1944）；写前态权威载体为 `data/backup_dsde299_20261222_171253.db`（`immutable=1`）。所有数值为生产库/快照只读直查或 `/tmp` 影子库重放所得，不采信数据工程自述、PM 粗评数字与旧版复核报告自述。
2. **指标来源声明**：`C1–C14`、B1–B6、O-1~O-4 的每一个数字都由本报告 §四 Evidence Matrix 所列命令现场产出，原始 stdout 存 `/tmp/qa337r/e1_b1.txt`、`e2_b2b3.txt`、`e3_b3.txt`、`e4_b4.txt`、`e5_c1b5b6.txt`（并附 mtime / size / MD5）；源文件 SQL 字面量由 `src/selection/weight_adaptive.py`、`src/factors/validation_reader.py`、`src/factors/admission.py` 逐行直读；未引用 PM 粗评或旧报告的任何现成数字。
3. **未成交 / 未执行记录**：本单**无任何交易下单、无成交、无 `--official` / `--confirm-execute`、无 R3 样本外消耗**；**未执行**全库 `PRAGMA integrity_check` / `PRAGMA quick_check`（按 §五 更正 1 降级为有界等价链，C13 单表 `integrity_check(factor_validation_results)` = `ok`）；**未执行**生产库任何 `UPDATE/DELETE/INSERT`；**未执行** `git add` / `commit` / `push`、未改索引状态、未判 gate、未签字、未派单。

---

## 一、结论摘要

| 项 | 结论 | 关键实测 |
|---|---|---|
| **B1 只读亲核写后态（WAL 陷阱）** | **PASS** | `mode=ro` 1944 / 1335-1337 `is_latest=0` / AUDIT 3 行；`immutable=1` 报 `journal_mode=delete` 证实忽略 WAL；现 WAL 576,832B 已 checkpoint，主文件含写后事务 |
| **B2 C1–C14 关键值** | **PASS**（14/14） | 总行数 1944；1335-1337 29 列仅 `is_latest` 1→0；AUDIT 2565/2566/2567；`is_latest=1 AND passed=1`=0；三因子 CCS 601 / latest 607 / latest+icir 604；单表 `integrity_check`=ok |
| **B3 快照独立核** | **PASS** | 4,703,735,808B / 1941 行 / `is_latest=1` 676 / `passed=1` 3 / AUDIT 0；`page_size×page_count`=文件字节；`cmp -n 100` 第 28 字节不同；`change_counter` 1 vs 主库 213 |
| **B4 反例门槛 R1–R3** | **PASS** | 快照重放 1944/676/0/3，6 行与生产逐字段相等；无 `is_latest` 保护的 R1 重跑仍改 3 行、加保护 0 行；R2 插 `passed=1` 即出现 3 行 `latest AND passed=1`；R3 回滚 `DELETE` + `UPDATE` 后 1941/0/3 与快照全库相等 |
| **B5 下游消费链** | **PASS**（**C-1 已更正**） | AUDIT 3 行 `window_end/icir/passed/gates` 全 NULL/pending，被 `weight_adaptive` / `validation_reader` / `admission` 三处 NULL 过滤拦住；**更正 CAVEAT-2**：表中另存在 **23 行** `is_latest=1 AND CCS AND window_end IS NULL`（id 1312–1334，其他 23 个因子，`passed=0`、`level_tag='advice'`、`ts=2026-11-12T13:13:55.397822`），`admission.py` 确实读到它们（NULL 排末、`passed=0` 不达准入）；三因子 601 行中 `window_end IS NULL` = **0** |
| **B6 边界零越权** | **PASS** | 生产库零二次写；表/索引 DDL 与快照字符串全等；未 apply 他单 patch；未改索引/台账/代码；staged = 0 |
| **O-1~O-4** | **PASS** | 写库两动作严格无第三动作；A′ 方案只改状态列 + 插审计占位；结论列零改；可逆（回滚验毕） |

**裁定：PASS_WITH_CAVEAT**（CAVEAT 仅 B5 既有 23 行口径说明 + C-1 更正，不阻断写库动作安全性与结案链）。

---

## 二、B1–B6 逐项独立复跑（可复跑命令 + 原始输出摘要）

### B1 · 只读亲核写后态与 WAL 陷阱（必做 · 最高优先）

命令：`python3 -I /tmp/qa337r/e1_b1.py`（输出 `/tmp/qa337r/e1_b1.txt`）

```
files: [('data/fusiontrader.db', 4706951168), ('data/fusiontrader.db-wal', 576832),
        ('data/fusiontrader.db-shm', 196608), ('data/backup_dsde299_20261222_171253.db', 4703735808)]
WAL header: {'magic': '0x377f0682', 'format': 3007000, 'page_size': 4096, 'checkpoint_seq': 0,
             'salt': ('0xe6d2a02e', '0x36bc50e5')}
=== A: mode=ro (WAL-aware, current main) ===
 journal_mode: [('wal',)]   total: [(1944,)]
 target: [(1335, 0, 1), (1336, 0, 1), (1337, 0, 1)]
 audit rows: [(3,)]
 audit ids: [(2565, '2026-12-22T17:17:32', 'audit_correction'),
             (2566, '2026-12-22T17:17:32', 'audit_correction'),
             (2567, '2026-12-22T17:17:32', 'audit_correction')]
=== B: mode=ro&immutable=1 (current main) ===
 journal_mode: [('delete',)]   total: [(1944,)]
=== C: mode=ro&immutable=1 (pre-write snapshot) ===
 journal_mode: [('delete',)]   total: [(1941,)]
 target: [(1335, 1, 1), (1336, 1, 1), (1337, 1, 1)]   audit rows: [(0,)]
```

**判读**：`immutable=1` 使 `journal_mode` 从 `wal` 退化为 `delete`，证实其忽略 WAL 的工程事实（旧版 18:27 实测该写法读到 1941 写前态，构成派单所述假阴性陷阱）。当前 WAL 已 checkpoint 至主文件（576,832B），故主文件 `immutable=1` 亦见 1944；写前态仍可从备份快照独立复现（1941 / 1335-1337 `is_latest=1` / AUDIT 0）。

### B2 · C1–C14 关键值独立复算（必做）

命令：`python3 -I /tmp/qa337r/e2_b2b3.py`（输出 `/tmp/qa337r/e2_b2b3.txt`）

| 判据 | 期望 | 独立实测 | 判 |
|---|---|---|---|
| C1/C2 1335/1336/1337 29 列对拍 | 仅 `is_latest` 1→0，结论列零改 | 三行均 `diffs: [('is_latest', 1, 0)]`，`passed=1` 保留 | PASS |
| C3 新增三行 id/method/source/ts | 2565/2566/2567、`AUDIT_CORRECTION_PENDING`、`audit_correction`、`2026-12-22T17:17:32` | 全字段核对一致 | PASS |
| C4 `gates` 7 项 + `note` 全 `"pending"` | 是 | 7 键（`G1_IC_RankIC`/`G2_ICIR`/`G3_t`/`G6_valid_periods`/`G5_turnover`/`G6_IC_decay`/`G7_corr_neutral`）+ `note` 全 `"pending"`；`note` 含「原行 gates 由 `scripts/slde127_schema_backfill.py` 硬编码、无执行事实；本行非门禁执行结果」 | PASS |
| C5 `is_latest=1 AND passed=1` | 0（快照 3） | **0**（快照 **3**） | PASS |
| C6/C11 全库 `passed=1` | 3（历史行保留） | **3**（快照 3） | PASS |
| C7 三因子 `latest + CALIBRATED_CROSS_SECTIONAL` | 601（040=200 / 144=200 / 171=201） | **601**（200/200/201） | PASS |
| C8 三因子 `is_latest=1` | 607（040=202 / 144=202 / 171=203） | **607**（202/202/203） | PASS |
| C9 三因子 `latest AND icir IS NOT NULL` | 604（201/201/202） | **604**（201/201/202） | PASS |
| C10 三因子 `latest AND window_end IS NOT NULL` | 171=202 / 040=201 / 144=201 | **171=202 / 040=201 / 144=201**（派单原写 171=203 不可达，按 R7 已由 SL-QA-131 裁定更正） | PASS |
| C12 唯一索引 `ux_fv_factor_hp_source_decision_date` | 4 列、重复组 0 | 索引在位 4 列（`factor,holding_period,source,decision_date`）；`decision_date IS NOT NULL` 重复组 **0**（24 组 `decision_date IS NULL` 按 SQLite 唯一索引语义不冲突） | PASS |
| C13 有界完整性（§五 更正 1） | 等价链 | 单表 `PRAGMA integrity_check(factor_validation_results)` = **`ok`**（0.0s）；快照 `page_size×page_count`=文件字节；`cmp -n 100` 第 28 字节不同 | PASS |
| C14 总行数 | 1941→1944 | **1944**（快照 1941） | PASS |

### B3 · 写前快照独立核（必做 · 有界等价链）

命令：`python3 -I /tmp/qa337r/e2_b2b3.py` + `cmp -n 100 data/fusiontrader.db data/backup_dsde299_20261222_171253.db`（输出 `/tmp/qa337r/e3_b3.txt`）

```
snapshot page_size 4096 page_count 1148373 product 4703735808 file_bytes 4703735808 change_counter 1
 header[24:28] change_counter: 1
main     page_size 4096 page_count 1149169 product 4706996224 file_bytes 4706951168 change_counter 213
 header[24:28] change_counter: 213
cmp -n 100: 不同：第 28 字节（第 1 行）  rc=1
snapshot total/is_latest/AUDIT: 1941 676 0
```
**判读**：快照字节数 = 页数×页大小（毫秒级）；头与生产库不同（第 28 字节 = change_counter，快照 1 vs 主库 213），证明为 `sqlite3 backup API` 新建库而非 `cp` 活跃库；`change_counter=1` 亦符合新建库特征。主库 `page_count` 与文件字节差 45,056B（11 页）系 WAL 模式页计数含未回写页，属 WAL 正常态，不影响快照侧一致性判据。

### B4 · 反例门槛 R1–R3 + 可逆回滚（必做 · `/tmp` 影子库）

命令：`python3 -I /tmp/qa337r/{b4,b4r,b4r3,rollback}.py`（输出 `/tmp/qa337r/e4_b4.txt`）

```
REPLAY updated: 3
REPLAY total/is_latest1/passed1/audit: [(1944, 676, 0, 3)]
REPLAY C7/C8/C9: [('alpha101_040', 200, 202, 201), ('gtja191_144', 200, 202, 201), ('gtja191_171', 201, 203, 202)]
  replay==prod id 1335/1336/1337/2565/2566/2567: True ×6
R1 run1 changes=3; R1 run2 changes=3; R1 with guard (already 0) changes=0
R1 after re-promotion id1335 -> changes=3 state1335=(0,)
R2 is_latest=1 AND passed=1 after INSERT passed=1: 3
R3 ... rollback: 1941/0/3, 与快照全库相等
```
**判读**：快照重放严格复现写后态（6 行逐字段相等）；R1 无 `AND is_latest=1` 保护时重跑仍改 3 行、有保护为幂等 0 行；R2 若 INSERT `passed=1` 立即破坏 C5=0（反例门槛有效）；R3 回滚 SQL 语义正确且可逆。

### B5 · 下游消费链与 CAVEAT-2 更正（必做）

命令：`python3 -I /tmp/qa337r/e5_c1b5b6.py`（输出 `/tmp/qa337r/e5_c1b5b6.txt`）

| 消费点 | 过滤条件 | AUDIT 3 行是否进入 |
|---|---|---|
| `src/selection/weight_adaptive.py:198-200` | `is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL AND window_end <= ?` | 不进（两道 NULL 拦） |
| `src/factors/validation_reader.py` | `is_latest=1 AND window_end IS NOT NULL` | 不进 |
| `src/factors/admission.py:102-105` | `is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL'` + `ORDER BY window_end DESC` | 不匹配 `AUDIT_CORRECTION_PENDING`；且 `passed=NULL` |

**C-1（PM-1536 指定更正，CAVEAT-2 事实错误）**：旧版报告称「`admission.py` 在 23 行 `window_end IS NULL` 中按 `window_end DESC` 读到三行、CAVEAT-2 不成立」，该表述有事实错误。独立实测：

```
count: 23  id range: (1312, 1334)
distinct(passed,level_tag,ts): [(0, 'advice', '2026-11-12T13:13:55.397822')]
distinct factor: [23 个非三因子因子: amount_ma5, amount_ratio, boll_*, ma_*, macd_*, ...]
icir NOT NULL among 23: 23
all-factor CCS latest window_end NULL: 23   ; 3-factor CCS latest window_end NULL: 0
AUDIT 3 rows window_end/icir/passed: [(2565, None, None, None), (2566, None, None, None), (2567, None, None, None)]
```

即：**表中确有 23 行** `is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND window_end IS NULL`（id 1312–1334，23 个其他因子，`passed=0`、`level_tag='advice'`），`admission.py` 对全表确实会读到它们（NULL 在 `ORDER BY window_end DESC` 排末，且 `passed=0` 不达准入）；但这 23 行**不在**三因子 601 行内，也**不是** AUDIT 三行，故**不影响本单写库动作的下游安全性**。CAVEAT-2 更正为「存在 23 行既有 `window_end IS NULL` 的 advice 记录，与 AUDIT 占位行语义不同、不得混同」。

### B6 · 边界零越权（必做）

命令：只读 git status / mtime / staged 检查（输出附于 `/tmp/qa337r/e5_c1b5b6.txt` 末尾）

```
git status lines: 177 ; code-area lines: 2
  ?? scripts/slde143_build_pit_universe.py mtime 2026-12-22T14:02:25 (他单 SL-DE-143)
  ?? scripts/sldev057_pead_margin_is.py     mtime 2026-12-23T00:11:57 (他单 SL-DEV-057)
staged: 0
```
生产库零二次写；表/索引 DDL 与快照字符串全等；未 apply 他单 patch；未改索引/台账/代码；未托管他人工作区文件。

---

## 三、O-1~O-4 与 CAVEAT 汇总

- **O-1**：写库严格两动作、无第三动作（UPDATE 3 行状态列 + INSERT 3 行审计占位；全库仅 1941→1944 三行新增）。
- **O-2**：A′ 方案结论列零改（1335-1337 29 列唯一差异 `is_latest` 1→0，`passed=1` 保留）。
- **O-3**：审计占位 `AUDIT_CORRECTION_PENDING` 语义完备（全指标 NULL / `passed=NULL` / `gates` 7 项+note 全 pending）。
- **O-4**：可回滚且回放确定（R1 幂等保护、R2 反例门槛、R3 回滚到 1941/676/0 与快照全库相等）。
- **CAVEAT-1（保留）**：`gates` 原行系 `scripts/slde127_schema_backfill.py` 硬编码、无执行事实，故本单只降级 `is_latest` 并插占位，待后续 R11 后重跑门禁（写库动机本身，非本单缺陷）。
- **CAVEAT-2（C-1 更正后保留）**：全表存在 23 行 `is_latest=1 AND CCS AND window_end IS NULL`（id 1312–1334，其他 23 因子，`passed=0`、`level_tag='advice'`、`gates.note='not admitted'`），下游 `admission.py` 会读到但不达准入；三因子 601 行中 `window_end IS NULL` = 0，AUDIT 三行不进入任何下游消费链。旧版「CAVEAT-2 事实错误」表述已作废。**建议将 `admission.py:102-105` 补 `window_end IS NOT NULL` 谓词的优先级上升，转 #682 DS-DEV-353 O-1 治理范围**（本单不改代码，仅登记）。
- **CAVEAT-3（复核限界）**：B3 采用 §五 更正 1 的有界等价证据链，未跑全库 `integrity_check`/`quick_check`；C13 单表 `integrity_check` = ok。

**结论**：PASS_WITH_CAVEAT，可放行守门人 gate → #688/#689 结案链；本报告 mtime 晚于派单/交付/粗评，R11.1 时序满足。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python3 -I /tmp/qa337r/e1_b1.py` | `mode=ro` 1944 / 1335-1337 `is_latest=0` / AUDIT 3 行；`immutable` 报 `journal_mode=delete`，快照 1941 | `/tmp/qa337r/e1_b1.txt` | 2026-12-23 00:26:27 | 1155 | `328e48c513c539b3a2b5bc2213f289fb` |
| E2 | `python3 -I /tmp/qa337r/e2_b2b3.py` | C1–C14：29 列唯一差异 `is_latest`；1944/676/0/3；三因子 601/607/604；单表 `integrity_check`=ok | `/tmp/qa337r/e2_b2b3.txt` | 2026-12-23 00:27:17 | 8884 | `175d0e901461364dc8057a2608d7042a` |
| E3 | `cmp -n 100 data/fusiontrader.db data/backup_dsde299_20261222_171253.db` + 快照节选 | 快照 4096×1148373=4703735808B；第 28 字节不同；快照 1941/676/0 | `/tmp/qa337r/e3_b3.txt` | 2026-12-23 00:28:38 | 623 | `a61b03a9449a0b5c212123cd88b07d04` |
| E4 | `python3 -I /tmp/qa337r/b4.py` + `b4r.py` + `b4r3.py` + `rollback.py` | 快照重放 1944 且 6 行逐字段相等；R1/R2 反例门槛成立；R3 回滚 1941/0/3 与快照全库相等 | `/tmp/qa337r/e4_b4.txt` | 2026-12-23 00:27:33 | 1710 | `e0ac0e5487b6bfa0f1d36223940add65` |
| E5 | `python3 -I /tmp/qa337r/e5_c1b5b6.py` + git status 只读 | C-1 更正：23 行 id 1312–1334 `passed=0`/`advice`/`window_end IS NULL`；B5 三处 NULL 过滤；B6 staged=0 | `/tmp/qa337r/e5_c1b5b6.txt` | 2026-12-23 00:28:35 | 4031 | `da054515a060dcc65f8d01c637c43f91` |

*测试/质量（真独立会话） · 2026-12-23 · DS-QA-337 返工合规版 · 进程只读、零写库、零提交*
