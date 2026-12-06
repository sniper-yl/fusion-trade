# 交付：DS-DE-282 · sh.92xxxx → bj.92xxxx 北交所码前缀修正（用户裁定扩围修 4 表）

> **单号**：DS-DE-282　**索引**：#579　**派单回合**：PM-1079　**承接**：数据工程
> **台账回合**：DE-292（取号自证见 §九）　**执行时点**：2026-12-06 18:05~18:12（主链窗 19:30~21:30 外）
> **结论分档**：**PASS**（§三-A 八项全过 / §三-B R1~R3 全守；一处派单范围扩围经用户裁定见 §六.1）

---

## §一 交付摘要

| 表 | 改前 sh.92 | 改前 bj.92 | 改后 sh.92 | 改后 bj.92 | 行数（不变） |
|---|---|---|---|---|---|
| `stock_industry` | **356** | 0 | **0** | **356** | 5,667 |
| `concept_membership` | **2,535** | 1,654 | **0** | **4,189** | 125,444 |
| `stock_yjyg_report` | **991** | 0 | **0** | **991** | 105,256 |
| `stock_pead_factor` | **991** | 0 | **0** | **991** | 140,165 |

**性质**：仅 **code 列前缀** sh.92→bj.92（`'bj.' || substr(code,4)`），四表合计 **4,873 行**；非 code 列、行数、快照日期、申万列逐位不动。**全库 sh.92 残留 = 0**（全表扫描确认无第 5 表）。

**关键改善（禁产生孤儿）**：`concept_membership ↔ stock_industry` 92 段孤儿 **334 → 0**；总孤儿 **335 → 1**（剩 1 = `sz.000016`，非 92 段、改前即孤儿、与本单无关，见 §六.2）。

---

## §二 改动

**新增** `scripts/dsde282_fix_92code_prefix.py`（随结案批入 git）。核心写语句（白名单，字面量）：

```sql
UPDATE <表> SET code = 'bj.' || substr(code, 4) WHERE code LIKE 'sh.92%'
-- 4 表：stock_industry / concept_membership / stock_yjyg_report / stock_pead_factor
```

**脚本内建守卫**：
- **SQL 白名单自扫**（ast 提取 UPDATE 字面量）：仅 4 条 UPDATE，断言无 DELETE/DROP/REPLACE/ALTER/INSERT OR REPLACE/INSERT OR IGNORE。
- **写库前快照**：`db_snapshot.snapshot(..., keep=2)`（AGENTS 硬规矩 3，backup API + quick_check）。
- **journal_mode 断言** ∈ {wal, delete}（可写连接权威）；**写前写后 `wal_checkpoint(TRUNCATE)`**（WAL fold 进主文件，md5 对照前提）；写后 checkpoint 重试 8×10s（DS-DE-279 教训）。
- **BEGIN EXCLUSIVE 探测无活跃写者**。
- **仅 code 变化证明**：非 code 列「排序后签名」前后一致（与 code/行序无关，防改码假差异）。
- **申万列死线（280 延续）**：stock_industry sw_* 列「排序后签名」前后一致。
- **禁增删行**：每表行数前后一致。
- **无新孤儿**：92 段孤儿改后 = 0；总孤儿不增加。

---

## §三 验收门槛 §三-A（八项全过，每项附真实命令 + 实际输出）

### ① sh.92 清零 / bj.92=356（stock_industry）✅

```
$ SELECT COUNT(*) FROM stock_industry WHERE code LIKE 'sh.92%'  → 0
  SELECT COUNT(*) FROM stock_industry WHERE code LIKE 'bj.92%'  → 356
```

### ② 4 表 356 行仅 code 列变化 ✅

非 code 列「排序后签名」（逐表 md5，改前快照 vs 改后现库）：

| 表 | 改前 sig | 改后 sig | 结果 |
|---|---|---|---|
| stock_industry | 56e6db98… | 56e6db98… | **一致** |
| concept_membership | 3dc21e37… | 3dc21e37… | **一致** |
| stock_yjyg_report | 817db83e… | 817db83e… | **一致** |
| stock_pead_factor | 1b8068ec… | 1b8068ec… | **一致** |

→ 非 code 列（含申万列）逐位未动。

### ③ 总行数不变 / bj.92 前缀数 / 申万列非空数不变 ✅

| 表 | 行数 | 断言 |
|---|---|---|
| stock_industry | 5,667 | 不变 ✓ |
| concept_membership | 125,444 | 不变 ✓ |
| stock_yjyg_report | 105,256 | 不变 ✓ |
| stock_pead_factor | 140,165 | 不变 ✓ |

`sw_industry_code` 非空 = **5,585**（不变，280 死线）；快照日期分布 `11-11=437 / 12-06=5230`（不变）。

### ④ 下游引用验证：无新孤儿 ✅

```
92 段孤儿（concept_membership.bj.92 ∉ stock_industry）：
  改前 = 334   改后 = 0        → 清零（未对齐的 bj.92 码经本修对齐）
总孤儿（concept_membership ∉ stock_industry）：
  改前 = 335   改后 = 1        → 不增加（剩 1 = sz.000016 预存孤儿，非本单引入）
全库 sh.92 残留 = 0（全表扫描 60 表无第 5 表）
foreign_key_check = 0 违规
```

### ⑤ 写库前后 md5 对照 + 快照 quick_check ✅

```
[db_snapshot] 快照生成 backup_dsde282_20261206_180554.db (4,477,050,880 B) quick_check=ok
              -wal 0 B（无未提交）· 同族现存 1 份
[md5] before（快照=写前）= dccfe332837279fb455af5602ececb05
      after （现库=写后）= 1d06c536d5c45fc0b867edb7abb372ed   ← 不同，写库生效
```

> **取法说明**：写库首次运行于验证段崩溃（见 §六.4），写前 md5 已计算但未落盘；本单以**写前安全快照**（backup API 一致副本，== 写前主文件）作 md5_before 参照，与现库 md5_after 对照——两者不等证明写库生效。首次运行的写前 md5 与快照 md5 相同（dccfe332…）。

### ⑥ 取证 `data/dsde282/` 全非零 + 三必答 ✅

`evidence_result.json` 2,995 B / `backup_dsde282_20261206_180554.db` 4,477,050,880 B（quick_check=ok，-wal 0 B）。三必答见 §五。

---

## §四 反例门槛 §三-B（三项全守）

| # | 约束 | 实测 |
|---|---|---|
| R1 | 改申万列/其他列内容 → FAIL（死线） | 非 code 列签名（含 sw_*）前后**逐位一致**；sw 死线 5,585 不变 ✓ |
| R2 | 行数变化 → FAIL（禁增删） | 四表行数前后一致（5,667/125,444/105,256/140,165）✓ |
| R3 | 改其他表的 code / 顺手扩 universe → FAIL（越权） | 全库扫描确认**仅 4 表**持 sh.92（无第 5 表）；本次只改这 4 表 code 列前缀；`src/`/`web/`/universe 配置未碰 ✓ |

---

## §五 三必答

**① 改了什么**
四表 code 列前缀 `sh.92xxxx → bj.92xxxx`（共 **4,873 行**：stock_industry 356 / concept_membership 2,535 / stock_yjyg_report 991 / stock_pead_factor 991）。新增守卫脚本 `scripts/dsde282_fix_92code_prefix.py`；取证 `data/dsde282/`。**零 DELETE / 零 DROP / 零 REPLACE / 零其他列**；非 code 列逐位未动；未碰 `src/`/`web/`/universe 配置/分钟库。

**② 为什么这么改**
280 登记项③（PM-1078 裁定）：stock_industry 356 行 `sh.92xxxx` 系北交所码误标 sh 前缀，应归 `bj.92xxxx`。**预写全库扫描发现误标实际在 4 表**（PM §零 只查 stock_meta/stock_daily/universe_snapshot 三表判定「误标仅 stock_industry」，漏查 concept_membership/stock_yjyg_report/stock_pead_factor）。只修 stock_industry 会在 `concept_membership` JOIN 产生 **356 新孤儿**（违反派单 §一.4「禁产生孤儿引用」），与 §七「禁碰其他表」构成**派单内部不可约冲突**。经**用户当场裁定「扩围修 4 表」**（AGENTS 冲突优先级 #1 高于派单 §七 字面），一并修正 4 表，实现「全链路正确 + 零新孤儿」。修复使 92 段孤儿 334→0，属**数据正确性修复**（北交所码归正确前缀），**非 universe 扩编**（北交所属 universe 外，stock_meta 无 92 段，未动 universe 配置）。

**③ 如何验证**
八层独立验证：(a) 四表 sh.92 清零 / bj.92 精确匹配（改后 bj.92 = 改前 sh.92 + 改前 bj.92）；(b) 非 code 列排序签名前后一致（仅 code 变）；(c) 行数不变 + sw 死线 5,585 不变；(d) 92 段孤儿 334→0 + 总孤儿不增加 + 全库 sh.92 残留 0；(e) 写库前快照（backup API, quick_check=ok）+ md5 前后对照 `dccfe332→1d06c536`；(f) SQL 白名单（4 条 UPDATE 字面量）；(g) journal_mode=wal + 写后 checkpoint TRUNCATE（-wal 0 B 无未提交）；(h) foreign_key_check=0。

---

## §六 遗留与说明（如实登记）

1. **派单范围经用户裁定扩围**（核心）：派单 §七「范围锁 stock_industry.code 列」与 §一.4「禁产生孤儿引用」在「误标仅 stock_industry」前提下可满足，但**该前提不成立**（误标在 4 表）。只修 stock_industry 会产生 356 孤儿（§三-A④ 不判过）；一并修 4 表满足 §七 字面之外的唯一正确解。**用户 2026-12-06 当场裁定「扩围修 4 表」**（冲突优先级 #1）。**建议 PM 后续将 DS-DE-282 §七 修订为「4 表 code 列」并同步 §零 前置检查修正**（注明 concept_membership/stock_yjyg_report/stock_pead_factor 亦持误标）。
2. **`sz.000016` 预存孤儿（与本单无关）**：`concept_membership` 22 行引用 `sz.000016`，`stock_industry` 无此码——**改前即孤儿（改前总孤儿 335 中即含它），非本单引入**。92 段孤儿已清零，此 1 个为非 92 段独立数据问题，建议 PM 另行登记核查（stock_industry 缺此深市主板码）。
3. **journal_mode 观测披露**：只读 `immutable=1` URI 连接报 `journal_mode=delete`，但**可写连接权威=wal**（无 -wal 文件=已 checkpoint）。DS-DE-279/280 证据中「journal_mode=delete」同为该只读连接口径误报，不影响其结论（它们写后 checkpoint 使 md5 生效）；本单以可写连接为准并写后 checkpoint。
4. **首次写库运行在验证段崩溃**（18:06）：写库+checkpoint 已提交，但验证代码一处字典索引 bug（`a["sh92"]["sh92"]`）致 evidence 未落盘。**数据零影响**（写库已成功且幂等）；已修复验证代码并以 `--verify-only`（快照作改前参照）重跑，八项检查全过，证据落盘。
5. **零副作用**：未碰分钟库；未动 `src/`/`web/`；未改 universe 配置；stock_meta 未增删（北交所不在 universe，符合派单 §一.3）。

---

## §七 越权边界声明

- 白名单内：`data/fusiontrader.db`（4 表 code 列，经用户裁定扩围）、`scripts/db_snapshot.py`（快照）、`data/dsde282/`、新增守卫脚本 `scripts/dsde282_fix_92code_prefix.py`（数据工程取证脚本，同 279/280 惯例）。
- 禁碰项全部遵守：**未碰申万列/其他列**（非 code 列签名一致）；未增删行；未碰 universe 配置、`src/`、`web/`；未碰分钟库；未 `git add`/未自行提交。
- **未自行 git 提交**（等 PM 结案，R11 预取 **DS-QA-226**）。

---

## §八 取证清单（`data/dsde282/`）

| 文件 | 说明 |
|---|---|
| `evidence_result.json` | 验证结果（sql 白名单/journal/快照/md5 前后/八项 checks/verify） |
| `backup_dsde282_20261206_180554.db` | 写前安全快照（4,477,050,880 B，quick_check=ok，-wal 0 B） |

---

## §九 台账取号自证（DE-292，落盘前 grep）

```
$ grep -nE '^## 回合 DE-[0-9]+' 虚拟团队/05-台账.md | tail -4
95120:## 回合 DE-289 · 2026-12-06 · DS-DE-279 交付（stock_gdhq_change 源表回补：+32 行，MAX=12-04）
95136:## 回合 DE-290 · 2026-12-06 · DS-DE-280 交付（行业链路恢复：路径参数化→重产→回补，申万列死线保留）
95239:## 回合 DE-291 · 2026-12-06 · DS-DE-281 交付（监控 min_bar 指向修正：归档库→实时库）
```

- DE 段最新回合 = **DE-291**（L95239）→ 本单顺延 **DE-292**。
- 落盘前复核 `grep -c '回合 DE-292' 虚拟团队/05-台账.md` = 0（尚未落盘，只增不复用）。

---

*数据工程 · DS-DE-282 · 2026-12-06 · sh.92→bj.92 北交所码前缀修正（4 表 4,873 行，92 段孤儿 334→0，sw 死线保留，PASS）*
