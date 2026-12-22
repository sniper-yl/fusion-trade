# 对账结论 · SL-AR-037 · O-4 更正 SQL 可执行性（3.2/3.4 校验在实库必然失败）

> **单号**：SL-AR-037（策略线 #5034，架构交付 AR-112）→ 本件为其 O-4 写库单的**前置对账**　**索引**：#5034（策略线，状态由守门人改）
> **承接角色**：PM　**任务性质**：只读对账（写库单前置）　**出具时间**：2026-12-22
> **基线**：HEAD `f83d965`　**写库**：0 次　**R3**：未消耗　**gate**：未判　**未立单**
> **回件对象**：守门人（策略线归口）→ 转架构（`SL-AR-037` 观察项 O-3 的落点）
> **本文件归线**：`SL-*` 前缀 → **由守门人提交**（PM 侧未 add / 未 commit）

---

## §零 执行边界

- 全程只读：`sqlite3` `mode=ro` 查询 + 读交付件；**零写库、零改代码、零消耗 R3、未判 gate、未立单**。
- 本件**不推翻裁定**：裁定「方案 A（原行只改 `is_latest` + 新增更正审计行）」PM 认同其 R7 立场；本件只指出**其 §二③ 的写后校验与实库不符**，需要架构补口径，否则写库单派出必返工。

---

## §一 结论摘要（三条）

| # | 结论 | 依据 |
|---|---|---|
| **1** | **单号：DS-DE-298 不复用，本单应取 `DS-DE-299`** | 架构交付件 §二③ 单号提示 + §三 O-3 明示「DS-DE-298 是已撤的误立号」；守门人《观察项登记-系统线O1O2O4待PM立项》§三 同口径。按 `纲领/05 §三`「编号只增不复用」，298 已分配即不复用；`DS-DE` 实测最大占用 = 297 → 取 **299** |
| **2** | **立单前置未满足：`SL-QA-131`（#5035）R11 报告未到账** | 复核单 `派单-SL-QA-131-SL-AR-037O3G5O4独立复核-测试质量.md` 12:34 落盘，`复核报告-SL-QA-131-*.md` **不存在**。按用户 2026-12-22 指令「裁定 + R11 PASS 再立单」，**当前不立单** |
| **3** | **裁定 §二③ 的写后校验 (3.2)/(3.4) 在实库必然失败 → 写库单派出必返工** | 实测见 §二；(3.2) 期望「三因子各 1 条」实为 **201/201/202** 条；(3.4) 期望 0 实为 **601** 条。仅 (3.3) 可达成 |

---

## §二 实库实测（改前，`mode=ro`）

### 2.1 裁定 UPDATE 只覆盖 `id IN (1335,1336,1337)`，但三因子的 `is_latest=1` 行远不止 3 条

| factor | holding_period | `is_latest=1` 行数 | 其中 id∈{1335,1336,1337} | 改后剩余 |
|---|---|---|---|---|
| `gtja191_171` | h5 | **203** | 1335 | **202** |
| `alpha101_040` | h20 | **202** | 1336 | **201** |
| `gtja191_144` | h20 | **202** | 1337 | **201** |

→ 这些剩余行是 AR-068 裁定允许的**滚动行共存**（`rolling_cross_sectional` + 各期 `CALIBRATED_CROSS_SECTIONAL` 快照），不是脏数据。裁定 §二① 只针对「gates 由补录脚本硬编码」的 3 行，**未覆盖它们**。

### 2.2 三条写后校验逐条预演（不改库，按改后应有状态计算）

| 校验 | 裁定期望 | 实库改后实际 | 判定 |
|---|---|---|---|
| (3.1) 原行结论列未变 | 完全一致 | 本方案只改 `is_latest`，成立 | ✅ 可达成 |
| (3.2) `is_latest=1` 按 (factor,hp) 各 1 条、method=`AUDIT_CORRECTION_PENDING` | 各 1 条 | 171=**202** / 040=**201** / 144=**201** | ❌ **必失败** |
| (3.3) `is_latest=1 AND passed=1`（三因子） | 0（改前 3） | **0** | ✅ 可达成 |
| (3.4) `is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL'`（三因子） | 0（改前 3） | **601** | ❌ **必失败** |
| (3.5) `PRAGMA quick_check` | ok | 预期 ok | ✅ |

### 2.3 语义层后果（比校验失败更重要）

- 裁定 §二① 理由 3 的目的之一是「让三处 live 读取方不再命中」。实测：**只有 `engine.py:70`（读 `passed=1`）会被真正关停**；
  `admission.py:86`（`annotate_admission_dscr`）**仍会命中 601 行**（其口径就是 `is_latest=1 AND CALIBRATED_CROSS_SECTIONAL`，按 `factor` 去重取 `window_end` 最新）。
- 缓释事实（须如实写明，防夸大）：`annotate_admission_dscr` 是 **opt-in 只读诊断**，不改 gate1 判定、不写库；其 docstring 自述「不判 gate/admission」。故 601 行**不构成准入误判**，但**构成「裁定自述的校验 3.4 不成立」**。
- `weight_adaptive.py:199` 读 `is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL` → 1335（171@h5）被置 0 后，**171 的 icir 来源会转移到其余滚动行**（它们同样 `is_latest=1`），不会断源；若采「扩大 UPDATE 至全量」则**会断源**（见 §四方案 B）。

---

## §三 可复跑证据块（复跑即复现）

```bash
cd /home/super/workbuddy/fusion-trade

# E1 三因子 is_latest=1 行数（改前）
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute(\"SELECT factor,holding_period,COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144') GROUP BY 1,2\").fetchall())"
# 期望: [('alpha101_040','h20',202),('gtja191_144','h20',202),('gtja191_171','h5',203)]

# E2 (3.2) 预演：改后仍剩多少
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute(\"SELECT factor,COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144') AND id NOT IN (1335,1336,1337) GROUP BY 1\").fetchall())"
# 期望: [('alpha101_040',201),('gtja191_144',201),('gtja191_171',202)]

# E3 (3.4) 预演：改后 CALIBRATED 仍命中数
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute(\"SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND factor IN ('gtja191_171','alpha101_040','gtja191_144') AND id NOT IN (1335,1336,1337)\").fetchone()[0])"
# 期望: 601

# E4 (3.3) 预演：改后 passed=1 仍命中数（此条可达成）
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute(\"SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1 AND factor IN ('gtja191_171','alpha101_040','gtja191_144') AND id NOT IN (1335,1336,1337)\").fetchone()[0])"
# 期望: 0

# E5 R11 报告是否到账
ls 虚拟团队/流转/复核报告-SL-QA-131-*.md 2>&1   # 期望: No such file
```

---

## §四 补正选项（**PM 不裁定，供架构选**）

| 方案 | 做法 | 能达成的校验 | 代价 / 风险 |
|---|---|---|---|
| **A′（推荐，改动最小）** | 维持裁定方案 A 的 SQL 不动，**把 (3.2)/(3.4) 的期望改写为真实可达值**（3.2 → 「原 3 行的 is_latest 已置 0 且新增 3 条 `AUDIT_CORRECTION_PENDING`」；3.4 → 删除或改为「仅 3 行不再命中」），并把「601 行 CALIBRATED 的关停」显式移交 **DS-DEV-353**（O-1 取数口径唯一确定） | 3.1 / 3.3 / 3.5 | 零额外风险；需架构一句补充裁定（≤1 段），写库单可立即执行 |
| **B（扩大 UPDATE）** | 把 UPDATE 扩到三因子全部 `is_latest=1` 行（≈601 行）→ 0 | 3.2 / 3.3 / 3.4 全部 | **高风险**：① 601 行是 AR-068 允许的滚动行，置 0 等于废掉滚动重算产物（B1 管道语义）；② `weight_adaptive.py:199` 的 icir 来源断链（171 变无源）；③ 写入面从 3 行扩到 604 行，审计与回滚代价陡增 |
| **C（等 353 再写）** | O-4 写库推迟到 DS-DEV-353（#682）结案后，按新的取数口径一次性处理 | 视 353 结果 | 时间成本；但可避免两次改同一张表 |

> **PM 立场**：推荐 **A′**——它只要求架构把「校验期望」改成实库真相，不动 SQL 语义，符合裁定原意（R7 只增不改 + 消除 `passed=1` 风险），且把 601 行交给 353 的 O-1 治理（同一根因，避免两单交叉改同一批行）。

---

## §五 建议操作顺序（DS-DE-299）

1. 守门人转架构补裁定（A′ 或 B/C）→ `SL-QA-131` R11 复核对象随之更新；
2. `SL-QA-131` R11 报告到账且结论 ∈ {PASS, PASS_WITH_CAVEAT}；
3. PM 立 **DS-DE-299**（数据工程，写库更正单）：§五 硬约束 = `scripts/db_snapshot.py` 安全快照（禁 `cp`）+ `BEGIN IMMEDIATE` 单事务 + 写后按补正后的校验逐条留证 + 回滚用快照；
4. 执行后 **DS-DEV-353（#682）** 落地 `_factor_library_status` 改读 registry → admitted 不再依赖 `passed`，闭环。

---

## §六 附：裁定 §二③ SQL 的两个文本级注意点（非阻断，供数据工程落地时避免踩坑）

1. `decay_note` 的字符串跨 3 行（交付件 114–116 行）——SQLite 允许字面量含换行，语法合法，但复制粘贴时易被编辑器折行破坏；建议写成单行或 `||char(10)||`。
2. `decision_date` 写死 `'2026-12-22'`——若实际执行日不同，应改用 `date('now','localtime')`，否则「写入日」失真（影响唯一索引 `ux_fv_factor_hp_source_decision_date` 的区分语义）。

---

*PM · 2026-12-22 · SL-AR-037 O-4 写库单前置对账 · 只读零写库 · 基线 `f83d965`*
