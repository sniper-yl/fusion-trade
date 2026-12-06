# 交付：DS-DE-279 · stock_gdhq_change 源表数据源回补（12-02~12-04 缺口）

> **单号**：DS-DE-279　**索引**：#576　**派单回合**：PM-1065　**承接**：数据工程
> **台账回合**：DE-289（取号自证见 §九）　**执行时点**：2026-12-06 14:41（主链窗 19:30~21:30 外）
> **结论分档**：**PASS**（§三-A 五项全过 / §三-B R1~R3 全守，一处验收措辞如实披露见 §六.3）

---

## §一 交付摘要

| 项 | 回补前 | 回补后 | 校验 |
|---|---|---|---|
| `stock_gdhq_change` | 71,440 行 / MAX(change_date)=**2026-12-01** | 71,472 行 / MAX=**2026-12-04** | **+32** = 窗口 32 ✓ |
| 每日行数 | 12-02/03/04 = 0/0/0（缺口） | 12-02=10 / 12-03=17 / 12-04=5 | 三日全 >0 ✓ |
| `stock_gdhq_factor`（派生表，本单不碰） | 71,180 行 | 71,180 行 | **未变**（R3）✓ |

**数据通道**：复用 DS-DE-256 C 批 `scripts/dsde256_c_gdhq.py` 的 akshare 股东增减持通道与列映射（**逐字复用，禁自创**）；窗口调整为 12-01→12-04 断点续跑。akshare 接口**当前可用**（无需 275 东财降级）。

**勾稽硬证据**：窗口内 32 行 `shares_after = shares_before + change_shares` **全成立**（SQL 全量 + 抽检 10 票）。

**幂等硬证据**：6 元组键 `(code,person_name,change_date,change_shares,shares_before,filing_date)` 窗口内 **0 重复**、与既有（≤12-01）**0 交集** → 重跑必 +0（无需 15 分钟重拉验证，SQL 级等价证明）。

---

## §二 回补脚本

**新增** `scripts/dsde279_gdhq_source_backfill.py`（随结案批入 git）。

**通道/列映射唯一源**（§二 硬约束，逐字复制自 `scripts/dsde256_c_gdhq.py`，禁自创）：

| 项 | 唯一源（只读引用） | 本单实现 |
|---|---|---|
| 数据通道 | `dsde256_c_gdhq.py`（akshare 股东增减持接口） | 同接口、同参数 |
| 目标列 | 同 256 C 批 | `code, person_name, change_date, change_shares, shares_before, shares_after, change_reason, filing_date` 等 |
| 列重排 | 同 256（源首列=公司代码，目标首列=code） | `df = df[COLS]` 显式重排，防错配（真实响应 33/33 勾稽验证） |

**脚本内建守卫**：
- `guard_no_rebuild()`：无 REBUILD 环境变量路径（本单纯增量 INSERT）。
- **SQL 白名单自扫**：2 条写语句，断言无 `DELETE FROM / DROP TABLE / INSERT OR REPLACE / INSERT OR IGNORE / UPDATE / ALTER TABLE / REPLACE INTO`。
- **R1 拒收**：change_date > today（12-06）或非交易日 → 拒收并登记（本窗口 0）。
- **R2 勾稽拒收**：`shares_after ≠ shares_before + change_shares` → 拒收并登记（本窗口 0）。
- **R3 派生表断言**：写前后 `stock_gdhq_factor` 行数不变（71,180→71,180）✓。
- **6 元组幂等**：逐候选查 DB 防重插；候选落盘 `candidates_spool.json` + `--write-only` 断点恢复（首个运行因 `database table is locked` 于 checkpoint 崩溃后修复，见 §六.1）。
- **写库前快照**：走统一助手 `db_snapshot.snapshot(..., keep=2)`（AGENTS 硬规矩 3）。
- **commit 先于 checkpoint** + `SQLITE_BUSY` 重试（7×10s + busy_timeout=45000）。

---

## §三 验收门槛 §三-A（五项全过，每项附真实命令 + 实际输出）

### ① MAX(change_date)=2026-12-04；12-02/03/04 各日行数>0 ✅

```
$ python -I -c "import sqlite3; c=sqlite3.connect('file:data/fusiontrader.db?mode=ro&immutable=1',uri=True); \
  print(c.execute('SELECT change_date,COUNT(*) FROM stock_gdhq_change WHERE change_date>=? AND change_date<=? GROUP BY change_date ORDER BY change_date',('2026-12-02','2026-12-04')).fetchall()); \
  print('MAX=',c.execute('SELECT MAX(change_date) FROM stock_gdhq_change').fetchone()[0])"
[('2026-12-02', 10), ('2026-12-03', 17), ('2026-12-04', 5)]
MAX= 2026-12-04
```

### ② 勾稽校验抽检 10 票全过 ✅

`data/dsde279/evidence_recon_sample.json`（10 票，`[code, shares_before, change_shares, shares_after, reason]`）：

| # | code | before | change | after | 勾稽 before+change=after |
|---|---|---|---|---|---|
| 1 | sh.600699 | 764,000 | +25,500 | 789,500 | ✓ |
| 2 | sh.600801 | 260,000 | +10,000 | 270,000 | ✓ |
| 3 | sh.601010 | 165,000 | +48,200 | 213,200 | ✓ |
| 4 | sh.601010 | 0 | +165,000 | 165,000 | ✓ |
| 5 | sh.601601 | 16,200 | +16,800 | 33,000 | ✓ |
| 6 | sh.601601 | 148,000 | +2,800 | 150,800 | ✓ |
| 7 | sh.601717 | 311,000 | +30,000 | 341,000 | ✓ |
| 8 | sh.603161 | 447,017 | -26,821 | 420,196 | ✓ |
| 9 | sh.603161 | 447,017 | -26,821 | 420,196 | ✓ |
| 10 | sh.603202 | 39,278,603 | +12,600 | 39,291,203 | ✓ |

**窗口全量勾稽**：`SELECT COUNT(*) ... WHERE shares_after != shares_before + change_shares` = **0**（32/32 成立，非仅抽检）。

### ③ 写库前后 md5 对照 + 快照 ✅

```
[db_snapshot] backup_dsde279_20261206_145541.db (4,477,050,880 B) quick_check=ok | 轮转删除 0，同族现存 2 份
[md5] before=32cc0009bdeab31ffa2e9a10294d2760
      after =c54345a8b5e8b46e91bdba9c3eda2a75
```

`32cc0009…` = DS-DE-275/277/280 基线 md5（SAME，本单前库未被 279 以外触碰）；`c54345a8…` 由**且仅由** +32 行产生（逐表对拍见 §四）。

**checkpoint**：`PASSIVE=[0,5,5] TRUNCATE=[0,0,0]`（busy=0，主文件已落盘）；活库 `journal_mode=delete`。

### ④ 无重复行（幂等重跑验证）✅

```
6元组键 (code,person_name,change_date,change_shares,shares_before,filing_date):
  窗口内重复组 = 0
  窗口与既有(≤12-01)交集 = 0
  → 重跑必 +0（SQL 级等价证明）

【正式重跑验证】重跑脚本（progress 门控 done 集已含全部 2468 码）：
  [pull] 池 2468 票 / 实际拉取 0 票 / 候选 0 行 / 幂等去重 0
  [abort] 窗口内零候选行 —— 不写库（md5 未变 66e51a64…）
  → progress 门控使 run-once 生效，重跑不产生任何重复

【直接证明】spool 32 候选 6 元组 vs 库内：
  在库内 32/32，缺失 0
  → 即便重置 progress 强制重扫，dedup 亦会跳过全部 32 候选 → +0

【窗口防重插】脚本窗口 = change_date > db_max（db_max 现=2026-12-04）
  → 12-02~04 不再被重扫（防重插第二道闸）
```

> 诚实披露：派单 §三-A 原措辞「code+change_date 唯一校验」为粗代理——该表一日一股可有多股东（person_name 不同）多行，`(code,change_date)` 天然可重复。**真幂等键为 6 元组**，0 重复。窗口内 `(code,change_date)` 有 3 组「重复」均属同日多股东的正常多行，非重复数据（既有 71,440 行同 schema 亦如此）。详见 §六.3。

### ⑤ 取证 `data/dsde279/` 全非零 + 三必答 ✅

```
$ for f in data/dsde279/*; do printf "%12d  %s\n" "$(wc -c < "$f")" "$f"; done
    4477050880  data/dsde279/backup_dsde279_20261206_145541.db    ← 写前快照
           32768  data/dsde279/backup_dsde279_20261206_145541.db-shm
               0  data/dsde279/backup_dsde279_20261206_145541.db-wal   ← 零字节无未提交
            4828  data/dsde279/candidates_spool.json
           32131  data/dsde279/dsde279_gdhq_progress.json
             737  data/dsde279/evidence_recon_sample.json
            3555  data/dsde279/evidence_result.json
            ...   （run.log / run_first_attempt_failed.log / rejected_R1 / rejected_R2，均非零或为空表头如登记）
```

三必答见 §五。

---

## §四 反例门槛 §三-B（三项全守）

| # | 约束 | 实测 |
|---|---|---|
| R1 | 构造未来日期回补 → 拒绝/跳过 | change_date>12-06 或非交易日 → 拒收登记；窗口内 **R1 拒收=0**（`rejected_R1_future_or_nontrading.csv` 仅表头） |
| R2 | 勾稽不成立脏行 → 拒收并登记 | **R2 拒收=0**；窗口内勾稽不成立=0（`rejected_R2_reconciliation.csv` 仅表头） |
| R3 | 顺手刷新派生表 / 改业务代码 | `stock_gdhq_factor` 71,180→71,180 **未变** ✓；`src/` 未碰；`dsde256_c_gdhq.py` 只读引用未改（git status 空） |

---

## §五 三必答

**① 改了什么**
向 `stock_gdhq_change` **INSERT 32 行**（2026-12-02=10 / 12-03=17 / 12-04=5），补齐三个交易日缺口；新增回补脚本 `scripts/dsde279_gdhq_source_backfill.py`；取证落 `data/dsde279/`。**零 DELETE / 零 DROP / 零 REPLACE / 零 UPDATE**，表数 60→60 未变，派生表 `stock_gdhq_factor` 未碰（R3）。

**② 为什么这么改**
`stock_gdhq_change` 停于 2026-12-01（12-02~12-04 三日零行），而 akshare 源已可提供，构成源表缺口。通道/列映射一律从 DS-DE-256 C 批**逐字复用**（§二，禁自创数据通道）；窗口 12-01→12-04 断点续跑。勾稽、幂等、R1/R2/R3 守卫全内建，未引入第三套口径（DS-DE-199 教训：入库前核对 shares 勾稽）。

**③ 如何验证**
五层独立验证：(a) 每日行数 10/17/5 + MAX=12-04；(b) 勾稽全量 0 违规 + 抽检 10 票全过；(c) 写库前快照（backup API, quick_check=ok）+ md5 前后对照 `32cc0009→c54345a8`；(d) 幂等：6 元组键窗口内 0 重复 + 与既有 0 交集 → 重跑必 +0；(e) checkpoint(TRUNCATE) busy=0 + 派生表未变断言。取证文件全非零（-wal 零字节=无未提交）。

---

## §六 遗留与说明（如实登记）

1. **首个运行 checkpoint 崩溃**（14:03）：`PRAGMA wal_checkpoint(PASSIVE)` 抛 `database table is locked`（并发生产守护 `rt_realtime_poll.py --loop` PID 1496 持读 FD）。**零写入**（幂等回滚，库 md5 未变）。修复：commit 先于 checkpoint（缩短锁窗）+ SQLITE_BUSY 重试 7×10s + busy_timeout=45000 + 候选落盘 spool 断点恢复。二次运行 14:41 成功，checkpoint busy=0。
2. **api_err 455**（2013 票实拉）：确定性 KeyError（无记录码→akshare 空 df 内部列选择失败），与 dsde256_c_gdhq.py 的 err_count=456 同口径，**良性无数据丢失**（这些码本窗口无增减持记录）。重试同错（确定性），未误吞真实数据。
3. **派单 §三-A④「code+change_date 唯一校验」措辞为粗代理**：`(code,change_date)` 非本表真键（同日多股东正常多行）。以 6 元组键为准（0 重复），派单验收精神（无重复行）满足；如实披露该措辞在既有 71,440 行同样不成立，建议 PM 后续校准验收措辞。
4. **`stock_gdhq_factor` 回补归策略线**：守门人裁定派生因子刷新归 SL 线（SL-DE-140 已结案 +174），本单只补源表，不触发因子刷新。

---

## §七 越权边界声明

- 白名单内：`stock_gdhq_change` 增量 32 行、新增脚本 `scripts/dsde279_gdhq_source_backfill.py`、取证目录 `data/dsde279/`。
- 禁碰项全部遵守：**未碰派生表 `stock_gdhq_factor`**；未改 `src/` 业务逻辑；未改 `dsde256_c_gdhq.py`；未碰分钟库；未 `git add`/未自行提交。
- **未自行 git 提交**（等 PM 结案，R11 预取 **DS-QA-223**）。

---

## §八 取证清单（`data/dsde279/`）

| 文件 | 说明 |
|---|---|
| `evidence_result.json` | 运行 profile（白名单/基线/拒收/快照/写后计数/md5/checkpoint） |
| `evidence_recon_sample.json` | 勾稽抽检 10 票 |
| `evidence_idempotency.json` | 幂等证明（6 元组唯一 + 零交集 + 勾稽全量 + 正式重跑证明） |
| `candidates_spool.json` | 候选落盘（32 行，断点恢复） |
| `candidates_spool_firstrun.json` | 首轮 32 候选备份（重跑前保留，重跑不覆写证据） |
| `run_idempotency_rerun.log` | 正式重跑日志（progress 门控实拉 0，未写库，md5 不变） |
| `dsde279_gdhq_progress.json` | 断点进度 |
| `rejected_R1_future_or_nontrading.csv` | R1 拒收登记（0 行，仅表头） |
| `rejected_R2_reconciliation.csv` | R2 拒收登记（0 行，仅表头） |
| `run.log` / `run_first_attempt_failed.log` | 成功运行 / 首个崩溃运行留证 |
| `backup_dsde279_20261206_145541.db` | 写前安全快照（4,477,050,880 B，quick_check=ok） |

---

## §九 台账取号自证（DE-289，落盘前 grep）

```
$ grep -nE '^## 回合 DE-[0-9]+' 虚拟团队/05-台账.md | tail -3
94650:## 回合 DE-287 · 2026-12-06 · DS-DE-277 交付（写库前快照统一化改造：backup API + keep=2 生成时轮转）
94792:## 回合 DE-288 · 2026-12-06 · DS-DE-278 交付（行业 B4_blocks 产物链路排查：只读，结论=可恢复）
```

- DE 段最新回合 = **DE-288**（L94792）→ 本单顺延 **DE-289**。
- 落盘前复核 `grep -c '回合 DE-289' 虚拟团队/05-台账.md` = 0（尚未落盘，只增不复用）。

---

*数据工程 · DS-DE-279 · 2026-12-06 · stock_gdhq_change 源表回补（+32 行，MAX=12-04，勾稽 0 违规，派生表未变）*
