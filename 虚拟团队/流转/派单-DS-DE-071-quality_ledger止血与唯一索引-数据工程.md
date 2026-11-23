# 派单：DS-DE-071 · `quality_ledger` 旧口径止血（540 行 trade_date 置 NULL）+ 唯一索引（数据工程）

> **单号**：**DS-DE-071**（系统线数据工程段）
> **⚠️ 编号更正（R7 追加，PM-276，2026-11-17 17:2x）**：本单原误编 **DS-DE-070**，与守门人 15:56 已落盘的 `派单-DS-DE-070-四族缺失方向补数-数据工程.md`（策略线·四族缺失方向补数）**撞号**。根因＝PM 派单时编号自证只扫了 `05-台账.md` 与 `00-任务闭环索引.md` 两文件，**未扫 `流转/` 目录派单文件名**，而守门人那份未登记进台账/索引、故未被检出。现更正为 **DS-DE-071**（全目录 `grep -rl "DS-DE-071"` 零命中自证未占用），文件名同步重命名。**内容一字未改**，仅单号更正。DS-DE-070 归还守门人「四族缺失方向补数」单。
> **索引**：#211
> **台账回合**：PM-275
> **承接角色**：数据工程
> **派发时间**：2026-11-17 17:2x
> **授权依据**：`架构授权-quality_ledger旧口径止血与唯一索引-架构.md`（架构，mtime 2026-11-17 17:14）§〇/§一/§二/§三——两事项**均批准**，并入同一执行单，**先①后②**。
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**

---

## 一、执行内容（严格照授权，两动作同一单、同一事务批次）

### 动作①（先做）：540 行旧口径 `trade_date` 置 NULL

```sql
UPDATE quality_ledger
SET trade_date = NULL
WHERE detail = 'NO_GBBQ_RECORD' AND trade_date IS NOT NULL;
-- 预期受影响行 = 540（架构实扫 + PM 17:0x 只读预检双确认）
```

**只改 `trade_date` 1 列**；`issue_type`/`detail`/`resolved`/`level_tag`/`id`/`ts`/行数（629）**一律不动**；48 行新枚举（`issue_type='NO_GBBQ_RECORD'`）**不动**（其 `trade_date` 本就 NULL，WHERE 不命中）。

### 动作②（后做）：建表达式唯一索引

```sql
CREATE UNIQUE INDEX IF NOT EXISTS ux_quality_ledger_natural_key
  ON quality_ledger(code, issue_type, COALESCE(trade_date,''), COALESCE(detail,''));
```

- **必须带 `IF NOT EXISTS`**（幂等可重跑）；
- 必须先 `PRAGMA index_list(quality_ledger)` 查现状再建、建后复检留痕；
- **顺序硬要求：先①后②**——先归一 NULL、后加约束（授权 §2.4）。

### 动作③（附）：`de040` 口径 `note` 更正

改 `scripts/de040_quality_ledger.py` L266~L275 的 `note` 字符串（**R7 追加，不删原 note 历史**），补一句：

> `detail='NO_GBBQ_RECORD'`（旧口径 540 行）`trade_date` 已置 NULL，**不计入可算性缺口分子**（gbbq 全历史零记录、无事件日可锚）；可算性缺口分子现仅含 `detail='COMPUTABILITY:P_prev_missing@…'` 类可计算行。

**不改分母 `sd_rows`、不新增 CHECKS 项、不改任何阈值（0.1%/0.5%/0.7/Bonferroni α 原样）**；重跑 `de040` 留痕前后对比 JSON（`ql_pairs` / `ql_pairs_in_sd` / `real_rate` 三项），证「diff 仅 ql_pairs 类、行数/票数不变」。

---

## 二、DS-DE-008 六步（全程留痕 `data/ql_backstop/`，可复跑）

| 步 | 要求 |
|---|---|
| ① 备份 + 副本验证 | 备份 `data/fusiontrader.db` → `data/backup_de070/`，记 md5；副本 `PRAGMA integrity_check` + 逐表行数/md5 一致 |
| ② 副本预演 | 在副本上跑 ①+②，验受影响行=540、索引建成、冲突 0，再动生产库 |
| ③ 生产库执行 | 同一事务：① `UPDATE` → 校验 affected=540 **不符即停** → ② `CREATE UNIQUE INDEX IF NOT EXISTS` |
| ④ 前后指纹 | `quality_ledger` **629 行不变**、`issue_type` 分布不变（48/11/285/285）、`detail='NO_GBBQ_RECORD'` 仍 540 行；**`trade_date` 非空行数（该 540 行域）540→0**；`PRAGMA index_list` 空→含 `ux_quality_ledger_natural_key`；**其余表 md5 全不变**；新锚点 `data/ql_backstop/指纹_after.json` |
| ⑤ 三处回写 | SL-009（`quality_ledger` 结构变更注记）/ `data_source_registry`（结构变更登记，不改既有行数据）/ 台账 `DE-076`；附 `de040` note 更正 + 重跑对比留痕 |
| ⑥ 可回滚 | `data/backup_de070/rollback.sql`：①按备份回填 540 行 `trade_date`（或按「该票 `stock_daily` 最早交易日」机械重算，**仅回滚用非造数**）；②`DROP INDEX IF EXISTS ux_quality_ledger_natural_key` |

---

## 三、边界（红线，违一条即打回）

- **不改** `issue_type`/`detail`/`resolved`/`level_tag`/行数/`id`/`ts`；**不删任何行**；**不动 48 行新枚举**；
- **不做**「48 票三行并存收敛」（用户已明确挂账，授权 §〇 写死不授权）；
- 不改 `src/`（含 `src/data/storage.py` 建表 DDL——授权 §2.3 明确本单不要求改，仅登记为后续项）；
- 不改 `de040` 分母/CHECKS/阈值（只改 note 文案）；
- 不判准入/gate、不触样本外、不创建/修改任何 `复核报告-*.md`（R11）。

---

## 四、交付与验收

交付件 `交付-DS-DE-071-quality_ledger止血与唯一索引-数据工程.md`。验收七项：
1. 受影响行 = 540（实测，非自述）；
2. 只 `trade_date` 1 列变，其余列/行数/分布全不变；
3. 索引建成且 `PRAGMA index_list` 可见、`EXPLAIN` 可命中、冲突组 0；
4. 其余表 md5 全不变；
5. 六步留痕齐备（`data/ql_backstop/`）、回滚脚本可读；
6. `de040` note 更正（R7 追加）+ 重跑前后对比 JSON（证 diff 仅 ql_pairs 类）；
7. 零越界自证（含「未做三行并存收敛」「未改 storage.py」）。

交付后 PM 粗评 + 派测试/质量真独立会话附随复核，报告未到账不结案。

**依据链**：`架构授权-quality_ledger旧口径止血与唯一索引-架构.md` §〇~§三；`交付-DS-DE-069-*.md` §六 F-1/F-2；`复核报告-DS-DE-069-测试质量.md` §四；`scripts/de040_quality_ledger.py` L229~L246/L266~L275；DS-DE-008 六步；`01-红线与约束.md` R1/R5/R7/R11；`流转/台账回合编号规则.md`（唯一权威）。