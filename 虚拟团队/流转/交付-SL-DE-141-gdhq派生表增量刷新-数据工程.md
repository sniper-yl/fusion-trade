# 交付：SL-DE-141 · gdhq 派生表增量刷新（12-02 → 12-04，+32 行）

> **单号**：SL-DE-141　**索引**：#5017（见 §六.1 索引行缺口登记）　**派单回合**：SL-301 预取（守门人立单）　**承接**：数据工程
> **台账回合**：SL-301（取号自证见 §九）　**执行时点**：2026-12-06 22:41~22:44（主链窗 19:30~21:30 之后，无冲突）
> **结论分档**：**PASS**（§三-A 全部通过 / §三-B R1~R3 全守；三处诚实登记见 §六，均不涉口径）

---

## §一 交付摘要

| 项 | 改前 | 改后 |
|---|---|---|
| `stock_gdhq_factor`（派生表，F-138 增减持强度） | **71,180 行**，MAX(change_date)=**2026-12-01** | **71,212 行**，MAX(change_date)=**2026-12-04** |
| 增量行数 | — | **+32 行**（12-02:10 / 12-03:17 / 12-04:5） |
| 源表 `stock_gdhq_change` | 71,472 行，MAX=12-04（DS-DE-279 已回补，只读引用） | 同左（**未动**，只读 mode=ro&immutable=1） |
| MIN(change_date) | 2005-05-15 | 2005-05-15（**不变**） |
| md5（写前快照 → 写后现库） | `7a3c3323…` | `8a34cb35…`（不等=写入生效，DIFF 仅本表增量可解释） |

**性质**：仅 `stock_gdhq_factor` **增量 INSERT 32 行**（12-02~12-04 窗口，源表有效行数=32）；既有 ≤12-01 行 **71,180 行全行零改动**（写前快照逐行对拍 equal=true）；未动 dzjy 链、未动源表、未动生产库其他表；公式逐字复用 `build_gdhq_factor.py`（禁自创、无第三套口径，R2）。

**归口**：PM-1091 裁定——gdhq 源表缺口归系统线（DS-DE-279 已闭环），**派生表刷新归策略线**（本单）。本单为 SL-DE-140 已验证链路（QA-118 PASS）的增量续跑，窗口参数化至 12-02~12-04。

---

## §二 口径唯一源（派单 §二 强制：公式从既有 build 脚本提取，禁自创）

公式唯一源 = `data/slde138/build_gdhq_factor.py`（只读引用，**禁改动**，mtime 未变、git status 零改动）。本单脚本 `scripts/slde141_refresh_gdhq.py` **import slde140.build_gdhq 逐字复用**（slde140 为 QA-118 PASS 验证脚本，其 build_gdhq 与 build_gdhq_factor.py L108-113 逐字一致），未重写任何口径：

| 列 | 口径（照抄 build_gdhq_factor.py） | 实测 |
|---|---|---|
| `direction` | L108 `np.sign(change_shares).astype(int)`（+1 增持/-1 减持/0 零变动） | +1=**23** / -1=**9** / 0=**0**（合计 32） |
| `strength_ratio` | L109-111 `change_shares/shares_before.replace(0,nan)`（分母 0/NULL → NaN/NULL） | 可算 **23** 行，**9 行**分母=0 → NULL（R1 零填充） |
| `strength_amount` | L112 `change_shares × avg_price`（带符号） | 32 行全部可算（含 9 行分母 0 行） |
| `factor_value` | L113 `strength_ratio` 原值（未截面标准化） | = strength_ratio（23 行值 / 9 行 NULL） |
| `as_of` | L83-86 `filing_date`（逐行 assert 相等，禁以 change_date 冒充） | 32 行 as_of=filing_date（如 sh.601601 12-03 change_date → as_of 12-04 = filing_date） |
| 异常排除 | L90-103 `filing_date < change_date` 源异常登记排除（不代修） | 窗口内 **0 行**（登记文件仅表头，113 B） |

> **复权/第三套口径注**：gdhq 链为**事件因子**（非复权价），本单不涉及 adj_factor/复权口径，无第三套复权口径引入（R2 不适用，未触发 DS-DE-199 教训域）。

---

## §三 验收门槛 §三-A（全部通过，每项附真实命令 + 实际输出）

### ① 刷新结果：MAX=12-04，窗口插入 = 源表有效行数 32 ✅

```
$ sqlite3 data/fusiontrader.db "SELECT COUNT(*),MAX(change_date),MIN(change_date) FROM stock_gdhq_factor"
  写前（快照备份_slde141_20261206_224244.db）= 71,180 / MAX=12-01 / MIN=2005-05-15
  写后（现库）                                = 71,212 / MAX=12-04 / MIN=2005-05-15
$ sqlite3 data/fusiontrader.db "SELECT change_date,COUNT(*) FROM stock_gdhq_factor WHERE change_date>='2026-12-02' GROUP BY change_date"
  12-02:10 / 12-03:17 / 12-04:5  （合计 32 = 派单 §一 源表有效行数 32，逐一吻合）
```

### ② 公式一致：五列（direction/strength_ratio/strength_amount/factor_value/as_of）逐列一致 ✅

```
$ python scripts/slde141_refresh_gdhq.py --dry-run   （只算不写，build_gdhq 重算）
  src_rows=32  anomaly_rows=0  ok_rows=32  direction={+1:23,-1:9,0:0}  ratio_computable=23  skip_registered=9
$ （写后重算 32 行 vs 库内 32 行，五列逐行比对，NaN≡None 归一）
  32/32 全匹配：0 缺行 / 0 值不符  （库内恰 32 行 = build_gdhq 32 行，多重集对拍 value_diff=0）
  （9 行 strength_ratio/factor_value=NULL（分母 0）；其余 23 行数值逐位一致；as_of=filing_date 32/32）
```

### ③ 既有行零改动：≤12-01 行数 71,180 与 MIN 不变；快照逐行对拍 equal=true ✅

```
$ python -c "... 快照 backup_slde141_20261206_224244.db vs 现库，全列元组逐行比对（含重复行，ORDER BY 稳定）"
  快照 ≤12-01 = 71,180 行   现库 ≤12-01 = 71,180 行
  全行一致 = True   （快照独有=0 / 现库独有=0 / 共同但值变=0）
  MIN(change_date) = 2005-05-15（前后不变）
```

### ④ 登记对账：shares_before=0/NULL→NULL 登记；filing<change 异常登记；极端登记——登记数与入库数对账 ✅

```
$ ls data/slde141/  （登记文件）
  gdhq_source_anomaly_registry.csv   113 B（仅表头，0 行）   ← filing<change 源异常 0
  gdhq_r4_skip_registry.csv        1,145 B（9 行）           ← shares_before=0 跳过 9 行
  gdhq_extreme_registry.csv          178 B（仅表头，0 行）    ← |ratio|>5 / 金额≥1e9 极端 0
$ sqlite3 ... "SELECT COUNT(*) FROM stock_gdhq_factor WHERE strength_ratio IS NULL AND change_date>='2026-12-02'"
  9   ← 与 skip_registered=9 对账吻合（实际入库 NULL=登记数）
```

### ⑤ R1 零填充：分母 0/NULL 如实 NULL，禁插值禁倒推 ✅

```
  9 行 shares_before=0（sh.688262 张海滨/王廷平/汪建强/钱建宇/蒋斌/龚小刚/陈石/艾方 + 等）
  → strength_ratio/factor_value = NULL（如实），direction=+1 / strength_amount=change_shares×avg_price 仍如实入库
  无插值、无倒推、无造数（R1 守）
```

### ⑥ 写库合规：写前快照走 db_snapshot.py + md5 前后对照 + checkpoint(TRUNCATE) ✅

```
$ python -c "from scripts.db_snapshot import snapshot; ..."   （唯一助手，禁裸 cp/copy2）
  snapshot → data/slde141/backup_slde141_20261206_224244.db（4,477,050,880 B，quick_check=ok，-wal 0 B）
$ md5：before=7a3c3323394ff4df2033db552f9a3857 → after=8a34cb35121c06da145a13dc44ab75d9（DIFF，仅本表增量可解释）
$ PRAGMA wal_checkpoint(TRUNCATE) → [0,0,0]；现库 -wal = 0 B（无未提交内容）
  对账：71,180 + 32 = 71,212（before+n=after）✅；表数前后不变（未建/未删表）
```

### ⑦ 取证：data/slde141/ 逐文件 wc -c 非零 + 三必答齐全 ✅

```
$ cd data/slde141 && for f in *; do wc -c "$f"; done
  backup_slde141_20261206_224244.db 4,477,050,880 / -shm 32,768 / -wal 0（checkpoint 证明，期望 0）
  evidence_dry_run.json 1,128 / evidence_profile.json 985 / gdhq_source_anomaly_registry.csv 113
  gdhq_r4_skip_registry.csv 1,145 / gdhq_extreme_registry.csv 178
  三必答见 §五（指标来源 / 数据口径 / 未成交记录登记）
```

---

## §四 反例门槛 §三-B（四项全守）

| # | 约束 | 实测 |
|---|---|---|
| R1 | 造数/插值/倒推 → FAIL | 32 行全由 build_gdhq 从源表实算（非造数）；9 行分母 0 → 如实 NULL（禁插值禁倒推）✓ |
| R2 | 引入第三套口径 → FAIL | 公式逐字 import slde140.build_gdhq（= build_gdhq_factor.py L108-113），无自创、无新口径；gdhq 为事件因子，不涉复权 ✓ |
| R3 | 改动既有行/其他表 → FAIL | 既有 ≤12-01 行 71,180 行**全行一致（0 变化）**；仅 INSERT 32 行；dzjy 链/源表/生产库其他表未动 ✓ |
| R3-B | 禁 DELETE/DROP/REPLACE/UPDATE | 脚本自扫仅 1 条 INSERT 写语句；`git diff` 检查脚本零 DELETE/DROP/REPLACE/UPDATE ✓ |

---

## §五 三必答

**① 改了什么**
`stock_gdhq_factor` **+32 行**（12-02~12-04 窗口，12-02:10/12-03:17/12-04:5），值=build_gdhq 从源表 `stock_gdhq_change`（DS-DE-279 已回补至 MAX=12-04）实算；`direction` +1=23/-1=9/0=0；`strength_ratio`/`factor_value` 23 行可算值 + 9 行 NULL（分母 0）；`strength_amount` 32 行全算；`as_of`=filing_date 32/32；`source`=post_close。MAX(change_date) 12-01→12-04；总数 71,180→71,212。既有 ≤12-01 行零改动（71,180 全行一致）。md5 `7a3c3323…→8a34cb35…`。新脚本 `scripts/slde141_refresh_gdhq.py`（等价参数化续跑，派单 §二 允许）。取证 `data/slde141/`。

**② 为什么这么改**
gdhq 派生表（F-138 增减持强度）滞后源表 3 个交易日：源表 12-04（DS-DE-279 闭环）而派生表止 12-01。PM-1091 裁定派生表刷新归策略线（守门人域）。本单为 SL-DE-140 已验证链路（QA-118 PASS）增量续跑：源补齐后把窗口参数化至 12-02~12-04，**增量 INSERT only**（禁 DROP/重建，SL-DE-140 约定），公式从 `build_gdhq_factor.py` 提取单一源（禁自创，DS-DE-199 教训）。回补不构成 gate 放行、不改变 F-138 rejected 结论、不消耗试验次数、不新启预注册（派单 §一 边界）。

**③ 如何验证**
四层独立验证：(a) 窗口 32 行入库（12-02:10/12-03:17/12-04:5，与源表有效行数逐日吻合），MAX=12-04、MIN 不变；(b) **公式一致**——写后重算 32 行 vs 库内 32 行五列多重集对拍 `value_diff=0`（NaN≡None 归一，同 SL-DE-140 诚实登记②口径）；(c) **既有零改动**——快照 vs 现库 ≤12-01 全列元组逐行对拍 71,180 行 `equal=true`；(d) **登记↔入库对账**——skip 9（分母 0）→ 入库 strength_ratio IS NULL=9 吻合；异常 0 / 极端 0（登记文件仅表头）。md5 前后 DIFF（写库生效）；快照 quick_check=ok；checkpoint(TRUNCATE) -wal=0 B。

---

## §六 遗留与说明（三处诚实登记）

1. **索引 #5017 行缺口（守门人簿记待补）**：派单 §十 锁定「索引 #5017」，但索引策略线任务表**实测止于 #5016（SL-DE-140 结案），无 #5017 行**；`01-任务变更流水.md` 亦无 SL-DE-141 登记（止于 PM-1095/DS-DE-286 已派发）。**本单属策略守门人线，我不代改其索引/流水**，仅如实登记：**建议守门人补录索引 #5017 行（状态=执行中/待复核）与变更流水登记**。本单执行与交付不受影响（派单已就位、SL-301 预取、证据齐全）。
2. **evidence_profile.json 写库运行中断重建**：原 `--write` 运行已提交 INSERT（快照/登记/写库完成），但**进程在 md5 后、profile 落盘前中断**（证据文件当时缺失）。已用**快照（写前参照）与现库实态**重建 `evidence_profile.json`（985 B），md5 before/after、对账 71,180+32=71,212、checkpoint 均为**实测算出**（非编造）；重建注记 `recovered=true`。
3. **初验伪影已澄清（非数据缺陷）**：初版验证曾报「20,947 既有行变 / 11 新行不符」，经**全列元组逐行对拍（含重复行、ORDER BY 稳定、NaN≡None 归一、边界修正）**澄清为**验证脚本伪影**——① 初版 dict 键塌缩（`(code,person,date,…)` 键在重复主键下低估计数，致 70,487 vs 71,180）；② NaN≠None 比较误报（pandas NaN 永不等于自身）；③ 边界过滤误含 12-01 行。**数据结论以修正后为准：既有 71,180 全行一致、32 新行 value_diff=0**（同 SL-DE-140 诚实登记① 的多重集对拍修正口径）。

---

## §七 越权边界声明

- 白名单内：`data/fusiontrader.db`（stock_gdhq_factor 增量 INSERT 32 行）、`scripts/db_snapshot.py`（快照）、新增 `scripts/slde141_refresh_gdhq.py`（派单 §二 允许参数化续跑）、`data/slde141/`。
- 禁碰项全部遵守：**未碰 dzjy 链**（SL-DE-140 已闭环）；**未碰源表 stock_gdhq_change**（全程 mode=ro&immutable=1）；**未碰生产库其他表**（表数前后不变、仅本表增量）；**未改 `data/slde138/build_gdhq_factor.py`**（只读引用，mtime/git 零改动）；**未重跑 gate1、未消耗 OOS、未改预注册、未改变 F-138 rejected 结论（SL-296）**。
- **未自行 git 提交**（等守门人结案，R11 预取 **SL-QA-119**，写库变更强制 R11）。

---

## §八 取证清单（`data/slde141/`）

| 文件 | 说明 |
|---|---|
| `backup_slde141_20261206_224244.db` | 写前安全快照（4,477,050,880 B，quick_check=ok，-wal 0 B，写前基线 71,180 行） |
| `evidence_dry_run.json` | dry-run 结果（src 32/anomaly 0/ok 32/skip 9/极端 0/direction 分布） |
| `evidence_profile.json` | 写库 profile（md5 前后、对账、checkpoint；重建见 §六.2） |
| `gdhq_source_anomaly_registry.csv` | filing<change 源异常登记（0 行，仅表头） |
| `gdhq_r4_skip_registry.csv` | shares_before=0 跳过登记（9 行） |
| `gdhq_extreme_registry.csv` | |ratio|>5 / 金额≥1e9 极端登记（0 行，仅表头） |

---

## §九 台账取号自证（SL-301，落盘前 grep）

```
$ grep -nE '^## 回合 SL-[0-9]+' 虚拟团队/05-台账.md | tail -3
94877:## 回合 SL-298 · 2026-12-06 · SL-DE-140 交付（dzjy/gdhq 派生因子表增量回补 +605/+174，重叠日 diff=0）
94898:## 回合 SL-299 · 2026-12-06 · SL-DE-140 受理+粗评 PASS 档① + 派 R11 SL-QA-118（守门人）
95000:## 回合 SL-300 · 2026-12-06 · SL-DE-140 结案评审通过 → 结案（守门人）
```

- SL 段最新回合 = **SL-300**（L95000）→ 本单顺延 **SL-301**（派单预取吻合）。
- 落盘前复核 `grep -c '^## 回合 SL-301' 虚拟团队/05-台账.md` = **0**（尚未落盘，只增不复用）。

---

## §十 待守门人（后续流程）

交付 → 守门人受理+粗评 → 派 R11 复核单（**SL-QA-119** 预取，写库变更强制）→ 独立复核报告 → 结案评审 → 守门人 git 提交（策略线，锁定 #5017/SL-301/SL-QA-119）。**请守门人补录索引 #5017 行与变更流水登记**（§六.1）。gdhq 派生表 MAX=12-04，与源表对齐，无进一步缺口。

---

*数据工程 · SL-DE-141 · 2026-12-06 · gdhq 派生表增量刷新 +32 行（12-02~12-04，MAX=12-04，公式一致 value_diff=0，既有 71,180 行零改动，PASS）*
