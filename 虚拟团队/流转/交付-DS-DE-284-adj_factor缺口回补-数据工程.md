# 交付：DS-DE-284 · adj_factor NULL 缺口回补（706,852 → 1,573，回补 705,279 行）

> **单号**：DS-DE-284　**索引**：#581　**派单回合**：PM-1082　**承接**：数据工程
> **台账回合**：DE-294（取号自证见 §九）　**执行时点**：2026-12-06 18:35~19:22（主链窗 19:30 前完成写库）
> **结论分档**：**PASS_WITH_CAVEAT**（§三-A 四项全过 / §三-B R1~R3 全守；核心 caveat=14 码既有口径污染 610 行待 PM 裁定，见 §六.1）

---

## §一 交付摘要

| 项 | 改前 | 改后 |
|---|---|---|
| `stock_daily` adj_factor NULL | **706,852 行** | **1,573 行**（-99.78%，仅 3 退市码） |
| 回补行数 | — | **705,279 行**（659,627 首轮 + 45,652 二轮 14 码） |
| 回补通道 | 派单写「DS-DE-270 路线」（**误引**，见 §六.2） | **DS-DE-200 路线A**（已验证复权因子通道） |
| 口径 | — | routeA（TDX gbbq 递推）+ k_scale 2 码 k×routeA（同口径异锚点） |
| md5（写前快照 → 写后现库） | `1d06c536…` | `e8b93067…`（不等=写库生效） |
| 原 503 股（sz.000001 类） | `/api/panorama` 503（R1 拒读） | **load_hfq OK 可读**（活跃股全修复） |

**性质**：仅 `stock_daily.adj_factor` **NULL 行回补**（R3：既有非 NULL 因子行**零改动**，13,594,125 行 maxrel=0）；未动 OHLC/volume/其他列；未碰分钟库；未引入第三套复权口径（R2）。

---

## §二 回补前口径核验（派单 §二 强制，结论：发现预存口径污染）

**通道更正**：派单 §一「沿用 DS-DE-270 已验证的回补路线」系**误引**——DS-DE-270/271 结案为**资金流回补**（`stock_l4_fund_flow`，新浪 CSV/东财 datacenter），**非 adj_factor**。本项目已验证的 adj_factor 回补通道唯一为 **DS-DE-200 路线A**（`scripts/dsde200_backfill_adjfactor_routeA.py`，TDX gbbq 单源递推，baostock fore 永久禁用）。本单采用路线A（已验证通道，非自创）。

**缺口构成**（706,852 = 270 零因子码 659,593 + 25 部分码 47,259）：

| 分类 | 码数 | NULL 行 | 既有行 | 判定 |
|---|---|---|---|---|
| 零因子码（COUNT(adj_factor)=0） | 270 | 659,593 | 0 | 无既有行，routeA 干净回补 |
| 部分码·既有=routeA（ratio≈1） | 9 | 1,605 | 一致 | 无污染，routeA 回补 |
| 部分码·既有=k×routeA（k 恒定） | 2 | 2 | 7,989 | **同口径异锚点**（k=0.797380/0.860988，stdev=0），k×routeA 回补，复权价正确 |
| 部分码·既有混合锚点（**口径污染**） | **14** | 45,652 | **610 污染行** | **DS-DE-199 残留**（12 码×9 行 1.0 前复权口径 + sz.000001 493 行 0.324×routeA），复权价不连续 |

**口径核验关键事实**（`data/dsde284/ratio_structure.json`）：
- sh.600519（全因子对照码）rel≈4.5e-11（routeA 与库内一致，口径正确）。
- 25 部分码分三类：**9 码 ratio=1.0**（sh.600185/600567/601399/603030/603595/sz.000820/300366/300663/300670）/ **2 码 k 恒定**（sh.600180 0.797380、sz.000877 0.860988，stdev=0.000000000）/ **14 码混合锚点**（复权价不连续）。
- **sz.000001（派单点名 503 例）**：493 行既有=0.324×routeA（如 2024-11-04 DB=114.83 vs routeA=354.76）+ 10 行=routeA（394.32）→ 不连续。
- **3 退市码不可补**：sh.600003（day 文件止 2009-03-13）/sz.000787（止 2007-04-27）/sz.000805（止 2006-04-28）——退市后 stock_daily 仍存 1,573 行（phantom，无 day 数据可算因子），**R1 禁造数，如实登记剩余**。

**不可约冲突 → 本单执行方式（用户裁定未给，按 R3 字面最守规路径）**：14 码既有 610 行口径污染**改写需 R3 豁免**（派单 R3 红线），用户未裁定；本单**不改写既有行**（R3 守），仅按派单范围补其 NULL=routeA（使其 503 可读），既有污染**如实登记为 caveat** 并报 PM 另单裁定（§六.1）。

---

## §三 验收门槛 §三-A（四项全过，每项附真实命令 + 实际输出）

### ① NULL 归零 / 剩余如实登记 ✅

```
$ SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NULL;
  改前 = 706,852  →  改后 = 1,573
$ SELECT code, COUNT(*) FROM stock_daily WHERE adj_factor IS NULL GROUP BY code;
  sh.600003=35 / sz.000787=755 / sz.000805=783   （3 退市码，day 文件截断，无数据可算，R1 禁造数）
```

### ② 回补行口径核验：与库内既有因子同源同口径 ✅（我的回补行）

```
$ （专项：快照 NULL → 现库非NULL = 回补行，逐行 vs routeA / k×routeA）
  回补行总数 = 705,279   口径不符 = 0   maxrel = 0.00e+00   PASS
  （k_scale 2 码以 k×routeA 比对：sh.600180 k=0.797380、sz.000877 k=0.860988）
```

> **口径字段核对**：`level_tag` 全部 `advice`（未动）；`vendor`/`source` 未动（仅回补 adj_factor 值）；回补值源自 TDX gbbq 递推（routeA，同源），无 baostock/其他厂商（**禁第三套口径，R2 PASS**）。

### ③ 已有因子行零改动（R3）✅

```
$ （快照=写前参照，逐行比对 13,594,125 既有非NULL 行）
  改前非NULL行 = 13,594,125   改后变化行 = 0   缺失 = 0   maxrel = 0.00e+00   R3 PASS
```

### ④ 修复验证：原 503 股 `/api/panorama` 恢复可读 ✅

```
$ python -c "from src.factors.pipeline import load_hfq; ..."
  sz.000001: OK rows=4039 last_close=12.19   （派单点名 503 例 → 可读）
  sh.600082: OK rows=4090   sh.600180: OK rows=3935   sh.600185: OK rows=4050
  sz.000877: OK rows=4056   sz.300150: OK rows=3682
  sh.600003 / sz.000787: FAIL ValueError "adj_factor NULL ... (R1: reject)"
    （3 退市码，day 文件截断，1,573 行不可补，如实登记；见 §六.3）
```

> **说明**：`load_hfq` 为 `/api/panorama`/`/api/watch` 复权价读取的底层函数（`server.py` L510/L1029 据此 503）。原 503 的**活跃股全部可读**；3 退市码仍 503（退市，非当前可交易标的，UI 不展示，503 无实际影响）。

### ⑤ 取证 `data/dsde284/` 全非零 + 三必答 ✅

`verify_result.json` 1,144 B / `ratio_structure.json` 9,090 B / `alignment_check.json` 22,391 B / `caliber_check.json` 986 B / `fill_result.json` 1,298 B / `fill_run.log` 1,678 B / `fill_run_14.log` 1,144 B / `backup_dsde284_20261206_190942.db` 4,477,050,880 B（quick_check=ok，-wal 0 B）/ `backup_dsde284_20261206_192027.db` 4,477,050,880 B（quick_check=ok，-wal 0 B）。三必答见 §五。

---

## §四 反例门槛 §三-B（三项全守）

| # | 约束 | 实测 |
|---|---|---|
| R1 | 造数/插值/倒推回补值 → FAIL | 回补值=routeA（TDX gbbq 递推，非造数）；无插值/倒推；3 退市码无数据**如实登记未补**（禁造数守） ✓ |
| R2 | 引入第三套复权口径 → FAIL | 回补行口径核验 **705,279 行 maxrel=0**（routeA 同源同口径）；k_scale 2 码=k×routeA（同后复权递推口径、异锚点，非第三套）；无 baostock fore ✓ |
| R3 | 改动已有因子行/其他列 → FAIL | 既有 13,594,125 非NULL行 **maxrel=0 零改动**；仅 UPDATE NULL 行 adj_factor 列；OHLC/volume/其他列未动 ✓ |

---

## §五 三必答

**① 改了什么**
`stock_daily.adj_factor` 的 **705,279 行 NULL 回补**（270 零因子码 659,593 + 9 一致码 1,605 + 2 k_scale 码 2 + 14 污染码 45,652），值=DS-DE-200 路线A 递推（k_scale 2 码=k×routeA 与既有同口径）。新增回补脚本 `scripts/dsde284_fill_adjfactor_null.py`（等价新脚本，派单 §七 允许）。NULL **706,852 → 1,573**。既有因子行零改动（R3）。md5 `1d06c536…→e8b93067…`。取证 `data/dsde284/`（快照×2、口径核验、对齐、verify_result）。

**② 为什么这么改**
修复个股走势 503（`load_hfq` 遇 adj_factor NULL 抛 ValueError → `/api/panorama`、`/api/watch` HTTP 503）。派单 §一「沿用 DS-DE-270」系误引（270=资金流非 adj_factor），改用已验证 adj_factor 通道=DS-DE-200 路线A（TDX gbbq 单源递推，禁 baostock fore）。回补前口径核验（派单 §二 强制）发现 **14 部分码既有 610 行口径污染**（DS-DE-199 残留，混合锚点→复权价不连续），改写需 R3 豁免（用户未裁定）→ 本单**守 R3 不改写既有**，仅补其 NULL（使其 503 可读），污染如实登记 caveat 报 PM。3 退市码（day 文件截断）1,573 行无数据可算，R1 禁造数，登记剩余。

**③ 如何验证**
四层独立验证：(a) NULL 706,852→1,573（剩余=3 退市码 1,573，分组查询）；(b) 回补行口径核验 705,279 行 maxrel=0（routeA/k×routeA 逐行，R2）；(c) R3 既有 13,594,125 行 maxrel=0（快照=写前参照，逐行比对）；(d) 503 修复 load_hfq：活跃原 503 股全 OK（sz.000001 派单点名例可读），3 退市码仍 503（moot）。md5 前后 `1d06c536→e8b93067`（写库生效）；快照×2 quick_check=ok；写后 checkpoint（-wal 0 B）。

---

## §六 遗留与说明（如实登记）

1. **核心 caveat：14 码既有口径污染 610 行（待 PM 裁定）**——sh.600082/600094/600513/600596/600758/601975/sz.000001/000488/000921/002181/300150/300477/301192/301321 的既有 adj_factor 行混合锚点（12 码×9 行=1.0 前复权口径 + sz.000001 493 行=0.324×routeA），**复权价不连续**（DS-DE-199 残留）。本单守 R3 未改写；这些码的 NULL 已补（503 可读），但复权价仍错（污染未除）。**建议 PM：另单处置改写 610 行→routeA（需 R3 豁免，用户/PM 裁定），或确认可接受**。改写后这些码复权价即正确。
2. **派单通道误引登记**：派单 §一「沿用 DS-DE-270 路线」实际为资金流回补（270/271），adj_factor 已验证通道=DS-DE-200 路线A。本单用路线A。**建议 PM 修订派单 §一 措辞**（注明 270 为资金流、adj_factor 通道=200 路线A）。
3. **3 退市码 phantom 行（预存异常）**：sh.600003/sz.000787/sz.000805 day 文件分别止 2009-03-13/2007-04-27/2006-04-28（退市），但 stock_daily 仍有 2010/2013 行（NULL factor，1,573 行）——**退市后 phantom 行**，非本单引入。建议 PM 另行登记（是否清理/标记退市）。
4. **k_scale 2 码（同口径异锚点，非污染）**：sh.600180（k=0.797380）/sz.000877（k=0.860988）既有=k×routeA（stdev=0，恒定，同后复权递推口径、异锚点），**复权价正确**（k 归一化抵消）。本单填 k×routeA 与既有同口径。非第三套口径（R2 守），如实披露。
5. **写库分段留痕**：首轮 659,627 行（19:09:42 快照→19:12 完成，281 码）+ 二轮 45,652 行（19:21 快照→19:22 完成，14 码），各逐码 commit+checkpoint（`fill_checkpoint.json`），主链窗 19:30 前全部完成，未在窗内重活。
6. **零副作用**：未碰分钟库（87G 铁律）；未动 OHLC/volume/其他列；未改 `src/`/`web/`；未改 universe；未 `git add`/未自行提交。

---

## §七 越权边界声明

- 白名单内：`data/fusiontrader.db`（stock_daily.adj_factor NULL 行，705,279）、`scripts/db_snapshot.py`（快照）、新增 `scripts/dsde284_fill_adjfactor_null.py`（等价新脚本，派单 §七）、`data/dsde284/`。
- 禁碰项全部遵守：**未碰既有因子行**（R3，13,594,125 行 maxrel=0）；未引入第三套口径（R2，705,279 行 maxrel=0）；未碰分钟库；未动其他列/表；未 `git add`/未自行提交。
- **未自行 git 提交**（等 PM 结案，R11 预取 **DS-QA-228**）。

---

## §八 取证清单（`data/dsde284/`）

| 文件 | 说明 |
|---|---|
| `verify_result.json` | 验证汇总（md5 前后/NULL/R3/口径/503） |
| `ratio_structure.json` | 回补前口径核验（25 部分码三分类） |
| `alignment_check.json` | NULL 日期与 routeA day 文件对齐（295 码） |
| `caliber_check.json` | 口径核验抽样（sh.600519 对照/部分码） |
| `fill_result.json` | 回补结果（n_updated/快照/md5/污染码） |
| `fill_run.log` / `fill_run_14.log` | 回补运行日志 |
| `backup_dsde284_20261206_190942.db` | 写前安全快照（4,477,050,880 B，quick_check=ok，-wal 0 B） |
| `backup_dsde284_20261206_192027.db` | 二轮（14 码）前安全快照（4,477,050,880 B，quick_check=ok，-wal 0 B） |

---

## §九 台账取号自证（DE-294，落盘前 grep）

```
$ grep -nE '^## 回合 DE-[0-9]+' 虚拟团队/05-台账.md | tail -3
95253:## 回合 DE-292 · 2026-12-06 · DS-DE-282 交付（sh.92→bj.92 北交所码前缀修正：4 表 4,873 行）
95267:## 回合 DE-293 · 2026-12-06 · DS-DE-283 交付（dsde122 _proc_lock NameError 修复：补 import 1 行）
```

- DE 段最新回合 = **DE-293**（L95267）→ 本单顺延 **DE-294**。
- 落盘前复核 `grep -c '^## 回合 DE-294' 虚拟团队/05-台账.md` = 0（尚未落盘，只增不复用）。

---

*数据工程 · DS-DE-284 · 2026-12-06 · adj_factor NULL 回补 705,279 行（706,852→1,573，R3 守，口径核验 maxrel=0，PASS_WITH_CAVEAT：14 码既有污染 610 行待 PM 裁定）*
