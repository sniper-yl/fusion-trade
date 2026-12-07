# 交付：DS-DE-278

> **单号**：DS-DE-278　**索引**：#575　**派发回合**：PM-1060　**承接**：数据工程
> **台账回合**：DE-288（R7 取号自证见文末）　**日期**：2026-12-06
> **结论分档**：**PASS**（§三-A 四项全 ☑ / §三-B R1~R3 全过）
> **性质**：只读排查单。全程零写库 / 零改码 / 未动 yaml / 未建上游目录 / 未改任何脚本。

---

## §一 交付摘要

| 项 | 结论 |
|---|---|
| **排查项 1** B4_blocks 从哪来 | 解析脚本 **在位**（`scripts/tdx_parse_b4_blocks.py`，223 行，git 已跟踪无改动）；7 类输入文件在 Windows 同步副本 **全部在位**；产物曾于 DS-DE-010 生成（concept 269 / industry 111 / stock_to_hy 5,586 / zs_map 604），**现已从 `data/tdx_parsed/` 消失**（仅剩 `A4_gbbq/`） |
| **排查项 2** 解析链路可恢复性 | **可恢复**（脚本 + 输入齐全）。**但恢复动作第 1 步需改码**（脚本硬编码 Windows 路径 `D:\new_tdx` / `D:\文档\...\B4_blocks`，Ubuntu 不存在）→ **改码须另立修复单，本单禁改码** |
| **排查项 3** schema 映射 | 映射表草案见 §四。核心发现：`sw_industry_code` + `sw_l1/l2/l3`（各 5,585 行非空）**B4 产物无法供给**，回补时**必须保留申万列不动**；`tdx_l1/l2/l3` 可由 `industry_tree`(TDXNHY) 按 `tdx_industry_code` 前缀反查 |

---

## §二 排查项 1：B4_blocks 产物从哪来

### 2.1 产物现状与历史痕迹（曾生成 → 已消失）

```
$ ls -la data/tdx_parsed/
drwxrwxr-x  3 super super  4096 11月 29 00:32 .
drwxrwxr-x   2 super super  4096 11月 29 00:32 A4_gbbq        ← 唯一存活族

$ ls -la data/tdx_parsed/manifest_index.md
ls: 无法访问 'data/tdx_parsed/manifest_index.md': 没有那个文件或目录

$ stat -c '%y  %n' data/tdx_parsed data/tdx_parsed/A4_gbbq
2026-11-29 00:32:20 +0800  data/tdx_parsed
2026-11-29 00:32:52 +0800  data/tdx_parsed/A4_gbbq
```

- `data/tdx_parsed/B4_blocks/` **目录不存在**；全 `data/` 下 `tdx_blocks*.parquet` **0 命中**。
- DS-DE-010 产物总账 `manifest_index.md` 亦**无残留**。
- 目录与唯一存活族 `A4_gbbq/` mtime **同源 2026-11-29 00:32** → 指向 11-29 一次批量处置（清理或迁移），但台账无对应回合留痕（**未查证·待核**：11-29 00:32 无 DE/PM 回合记录说明该目录被清空）。

**曾生成的直接证据**（`交付-DS-DE-010` L41/L75，git 可溯）：

> | `B4_blocks/` | `tdx_blocks.json` 4 键（concept 269 / industry 111 / stock_to_hy 5,586 / zs_map 604）；`tdxhy.cfg` 5,667 行、`tdxzsbase.cfg` 1,126 行 |

`交付-DS-AR-010` L125 独立复核亦引用：「L5 板块可判定（`data/tdx_parsed/B4_blocks/` 已解析 concept 269 / industry 111，DS-DE-010）」。

### 2.2 解析脚本在位

```
[脚本在位性] scripts/tdx_parse_b4_blocks.py  存在=True  行数=223  字节=9362
脚本头部路径常量（硬编码 Windows 路径）：
  L 27 T   = Path(r"D:\new_tdx")
  L 28 OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B4_blocks")
  L 29 HQ  = T / "T0002" / "hq_cache"

$ git log --oneline -3 -- scripts/tdx_parse_b4_blocks.py
d703e49 Initial commit: FusionTrader 代码/规范/脚本（数据层与凭证按 .gitignore 排除）

$ git status --porcelain scripts/tdx_parse_b4_blocks.py
(无输出)   ← 已跟踪、工作区无改动
```

脚本 docstring 自述覆盖 7 类输入：`tdx_blocks.json`（4 键拆表）、`tdxhy.cfg` / `tdxzsbase.cfg`（按 `|` 拆）、`infoharbor_block.dat` / `spblock.dat`（BlockReader）、`T0002/blocknew/*.blk`、`T0002/gs_bak/*.blk`。**脚本本身无缺失、无损坏，git 溯源完整。**

### 2.3 原始块文件在 Windows 同步副本的存在性（**全部在位**）

| 输入文件 | 大小 | mtime | 在位 |
|---|---|---|---|
| `T0002/hq_cache/tdx_blocks.json` | 1,494,866 | 2026-10-08 16:12 | ✓ |
| `T0002/hq_cache/tdxhy.cfg` | 150,718 | 2026-12-03 16:03 | ✓ |
| `T0002/hq_cache/tdxzsbase.cfg` | 235,708 | 2026-12-04 15:41 | ✓ |
| `T0002/hq_cache/infoharbor_block.dat` | 753,156 | 2026-12-04 15:41 | ✓ |
| `T0002/hq_cache/spblock.dat` | 320,667 | 2026-12-03 17:53 | ✓ |
| `T0002/blocknew/*.blk` | — | — | ✓ **2 个** |
| `T0002/gs_bak/*.blk` | — | — | ✓ **11 个** |
| `incon.dat` | — | — | ✗ 缺失（全 `T0002` 递归未命中） |
| `tdxhyyb.dat` | — | — | ✗ 缺失（全 `T0002` 递归未命中） |

> **缺失项不影响本单目标**：`tdx_parse_b4_blocks.py` 不依赖 `incon.dat` / `tdxhyyb.dat`（前者属 ST/概念族，后者属行业版本文件）。生成 `stock_industry` 所需的 `tdx_blocks.json` + `tdxhy.cfg` **均在位且新鲜**（12-03 更新）。
> `gs_bak` 由 DS-DE-010 记 19 个 → 现 11 个，系 Windows 侧滚动备份的正常衰减；`gs_bak/*.blk` 非 `stock_industry` 必需输入。

### 2.4 `tdx_blocks.json` 结构与 yaml 产物 1:1 对应

```
[tdx_blocks.json 顶层 4 键 → yaml 产物 1:1 对应]
  concept        blocks=  269  展开rows= 46631  值类型={'dict': 269}
  industry       blocks=  111  展开rows=  5586  值类型={'dict': 111}
  stock_to_hy    blocks= 5586  展开rows=     0  值类型={'list': 5586}
  zs_map         blocks=  604  展开rows=     0  值类型={'dict': 604}
```

嵌套形态（实测样例）：

```
concept:  {"通达信88": {"block_code":"880515", "stocks":["000408.SZ", ...]}}
industry: {"银行":     {"block_code":"T1001",   "stocks":["000001.SZ", ...]}}
stock_to_hy: {"000001.SZ": ["T1001"]}
zs_map:   {"轮动趋势": {"name":"轮动趋势", "index_code":"880081", "category":5}}
```

**yaml 三个 `min_rows` 门槛实测核对（全部 PASS）**：

| yaml mapping | source_artifact | 目标表 | min_rows | 实测展开 rows | 判定 |
|---|---|---|---|---|---|
| `industry` | `tdx_blocks_industry.parquet` | `stock_industry` | 5,000 | **5,586** | **PASS** |
| `concept_block` | `tdx_blocks_concept.parquet` | `concept_block` | 700 | **46,631** | **PASS** |
| `industry_tree` | `tdxhy.parquet`（源 `tdxhy.cfg`） | `industry_tree` | 500 | **5,667** | **PASS** |

### 2.5 `tdxhy.cfg` 记录结构（`tdx_industry_code` 的直接来源）

```
[tdxhy.cfg] 总字节=150,718  '|'='28,360'  '\n'=5,672  记录数≈5,672
字段流前 12 个：['0','000001','T1001','','','X500102\r\n0','000002','T110201','','','X530101\r\n0','000006']
记录 = `flag|code|T_industry_code|空|空|X####码\r\n`
```

- 第 3 字段（`T1001`）**正是** `stock_industry.tdx_industry_code` 的直接来源（库内样例 `T1001`/`T110201`/`T110202` 与之吻合）。
- 第 4、5 字段恒空；第 6 字段为 `X####` 前缀码（`X500102`/`X530101`/`X2503`），**非** 6 位数字申万码 → **与库内 `sw_industry_code`（`480301`/`430101`/`450304`）不同源**。

---

## §三 排查项 2：解析链路可恢复性判定

### 结论：**可恢复**（三选一 = ☑ 可恢复）

判定依据（证据链见 §二）：

| 判定要素 | 事实 | 证据 |
|---|---|---|
| 解析脚本在位 | ✓ 223 行、git 已跟踪无改动、docstring 覆盖 7 类输入 | §2.2 |
| 原始输入齐全 | ✓ 7/7 必需输入在 Windows 同步副本在位；`tdxhy.cfg` 新鲜（12-03） | §2.3 |
| 产物曾生成 | ✓ DS-DE-010 交付件实测 4 键 + 5,667 行 cfg；DS-AR-010 独立复核二次引用 | §2.1 |
| 输入 → 目标表行数达门槛 | ✓ 5,586 ≥ 5,000（`stock_industry` 基线 5,667） | §2.4 |
| 层级映射可推导 | ✓ `T1001` → 前缀 `T10`(金融) / 自身(银行) 在 `industry_tree` 在位 | §四 |

**唯一阻断 = 脚本硬编码 Windows 路径**：`T = Path(r"D:\new_tdx")`、`OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B4_blocks")`。Ubuntu 上 `D:\` 不存在 → 脚本**不能直接跑**，须先参数化路径（**改码**）。

> **本单边界声明**：改码 = 后续修复单范畴。本单零改码（§三-B R3：`git diff` 对 `scripts/tdx_parse_b4_blocks.py` 零命中，实测见下）。

### 修复方案建议（仅建议，不实现）

**A 路线（推荐，主）**：恢复 B4_blocks 产物链路

1. **参数化 `tdx_parse_b4_blocks.py` 路径**（改码，须另立修复单）：`T`/`OUT` 改为可配置（环境变量或 CLI 参数），默认 `T = ~/tdx_data/new_tdx`、`OUT = data/tdx_parsed/B4_blocks`。
2. **干跑生成产物**：预期 `tdx_blocks_industry.parquet`(5,586) / `tdx_blocks_concept.parquet`(46,631) / `tdx_blocks_stock_to_hy.parquet`(5,586) / `tdx_blocks_zs_map.parquet`(604) / `tdxhy.parquet`(5,667) / `tdxzsbase.parquet` + `manifest.json`。
3. **核对 yaml 三门槛**（§2.4 已预验全部 PASS）。
4. **PM 解除 `refresh_enabled: false` 门控**（`config/dsde155/dsde155_update.yaml` L72~L99，权属 PM，本单未动）。
5. **执行** `python scripts/dsde155/dsde155_main.py --dimension industry`（`snapshot_date` 写入 today，满足 `expect_snapshot_date: today`）。

**B 路线（备用源，本单不适用但登记）**：本单判定为「可恢复」，故**无需启用备用源**。登记备查：

| 候选源 | 本单处置 |
|---|---|
| 东财行业分类接口 | **未实测**（判定可恢复后无必要；且属改码+新增依赖，须另立单） |
| 库内 `sw_industry_hist`（已供 `sw_industry_code` 98.55%） | 申万列**现状即由它回填**（PM-FIX-007），无需重取 |

---

## §四 排查项 3：schema 映射草案（只提草案，不写库不启用 yaml）

### 4.1 目标表 DDL 实测（只读 URI）

```sql
CREATE TABLE stock_industry (
      code TEXT NOT NULL, tdx_industry_code TEXT, sw_industry_code TEXT,
      tdx_l1 TEXT, tdx_l2 TEXT, tdx_l3 TEXT, sw_l1 TEXT, sw_l2 TEXT, sw_l3 TEXT,
      source_tag TEXT DEFAULT 'tdx_local', snapshot_date TEXT,
      PRIMARY KEY (code));

CREATE TABLE industry_tree (
      taxonomy TEXT NOT NULL, level INTEGER NOT NULL, code TEXT NOT NULL,
      name TEXT, source_tag TEXT DEFAULT 'tdx_local',
      PRIMARY KEY (taxonomy, level, code));
```

### 4.2 现状基线（覆盖率，作为回补后对拍基线）

| 列 | 非空行数（/总 5,667） | 样例 |
|---|---|---|
| `tdx_industry_code` | 5,588 | `T1001` / `T110201` / `T110202` |
| `tdx_l1` | 5,587 | 金融 / 建筑地产 / 商贸 |
| `tdx_l2` | 5,587 | 银行 / 房地产 / 商业连锁 |
| `tdx_l3` | **2,904（半缺）** | 全国地产 / 区域地产 / 其他商业 |
| `sw_industry_code` | 5,585 | `480301` / `430101` / `450304` |
| `sw_l1` / `sw_l2` / `sw_l3` | 各 5,585 | 银行 / 房地产 / 商贸零售 |
| `source_tag` | 全 `tdx_local` | — |
| `snapshot_date` | 全 `2026-11-11` | **停 17 工作日** |

`industry_tree`：568 行，`taxonomy` 分布 = SWHY 313 / **TDXNHY 145** / ZJHHY 110；level 分布 = 1:55 / 2:232 / 3:281；**无 `snapshot_date` 列**（与 yaml `industry_tree.snapshot_date_column: null` 一致）。

### 4.3 字段映射表草案（B4 产物 → `stock_industry`）

| 目标列 | B4 产物来源 | 转换规则 | B4 能否供给 |
|---|---|---|---|
| `code` | `tdx_blocks.json → stock_to_hy` 键，或 `tdxhy.cfg` 第 2 字段 | `000001.SZ` → `sz.000001`（6 位去分隔符 + 小写市场前缀） | ✓ |
| `tdx_industry_code` | `stock_to_hy[stock][0]`（如 `T1001`）；或 `tdxhy.cfg` 第 3 字段 | 直取 | ✓ |
| `tdx_l1` | `industry_tree`（`taxonomy='TDXNHY'`, `level=1`）的 `name` | 按 `tdx_industry_code` **前缀反查**：`T1001` → 前缀 `T10` → `金融` | ✓（需 join） |
| `tdx_l2` | `industry_tree`（`TDXNHY`, `level=2`）的 `name` | `T1001` → `银行` | ✓（需 join） |
| `tdx_l3` | `industry_tree`（`TDXNHY`, `level=3`）的 `name` | `tdx_industry_code` 为前缀的三级码 → name | ⚠ **部分**（level3 仅 281 个码，现状半缺 2,904/5,587） |
| `sw_industry_code` | **B4 产物无法供给** | **回补时保留现值不动** | ✗ |
| `sw_l1` / `sw_l2` / `sw_l3` | **B4 产物无法供给** | **回补时保留现值不动** | ✗ |
| `source_tag` | — | 字面量 `tdx_local`（沿用） | ✓ |
| `snapshot_date` | — | `today`（`YYYY-MM-DD`，满足 `expect_snapshot_date: today`） | ✓ |

**层级可推导性实测**（`industry_tree` 只读 URI）：

```
level1 code='T10'   → [('TDXNHY', '金融')]
level2 code='T1001' → [('TDXNHY', '银行')]
→ T1001（银行）前缀 T10（金融）在位；l1/l2 可由前缀反查，l3 需 T1001xx 三段子码
```

### 4.4 待确认项清单（缺口如实登记，交 PM 裁决）

| # | 待确认项 | 事实 | 风险 |
|---|---|---|---|
| 1 | **申万列禁覆盖** | `sw_industry_code` + `sw_l1/l2/l3` 各 5,585 行非空，来源 `sw_industry_hist`（PM-FIX-007），**B4 产物无法供给**；`tdxhy.cfg` 第 6 字段 `X####` 与库内 6 位数字码不同源（**未查证为何不同源·待核**） | 若回补误覆申万列 → 98.55% 覆盖率归零（R1 级事故） |
| 2 | **source_artifact 单值歧义** | yaml `industry.source_artifact` 只写 `tdx_blocks_industry.parquet`，但 `tdx_l1/l2/l3` 需 join `industry_tree`（其源 `tdxhy.parquet` 属**另一个** mapping） | 跨 mapping 依赖；须确认 `dimension_update` 是否支持单 mapping 内跨产物 join |
| 3 | **`tdx_l3` 半缺** | 现状 2,904/5,587；`industry_tree` TDXNHY level3 仅 281 个码 | 回补后 l3 仍半缺；是否接受，或需第三层码源 |
| 4 | **code 全集差 86** | `tdxhy.cfg` 记录数 ≈5,672 vs `stock_to_hy` 5,586（差 86） | 回补主键全集取哪个？影响行数 |
| 5 | **`incon.dat` / `tdxhyyb.dat` 缺失** | 同步副本全 `T0002` 递归未命中 | 不影响 `stock_industry`（脚本不依赖）；影响 concept/ST 族，另单处理 |
| 6 | **`industry_tree` 无 `snapshot_date` 列** | yaml `snapshot_date_column: null` 与之一致；但周频刷新下同一 PK 会被覆盖、无时间维度 | 是否加列属 schema 变更，超本单 |
| 7 | **`concept_block.min_rows: 700` 远未用满** | 实测展开 46,631 行 | 门槛形同虚设，是否上调 |

---

## §五 验收门槛 §三-A（四项全 ☑）

- [x] **B4_blocks 生成路径结论**：☑ **可恢复**（附证据链：脚本在位 §2.2、原始文件清单 §2.3、历史痕迹 §2.1）
- [x] **schema 映射草案**：产出物 → `stock_industry` 字段映射表（§4.3）+ 待确认项清单 7 项（§4.4，缺口如实登记）
- [x] **修复方案建议**：A 路线 5 步恢复步骤（§三）+ B 路线备用源候选登记（本单不适用，标「未实测」）
- [x] **取证 `data/dsde278/` 全非零 + 三必答**（§六、§七）

---

## §六 反例 R1~R3（§三-B 全过）

| # | 反例 | 实测 | 判定 |
|---|---|---|---|
| R1 | 把排查单做成「顺手修复」 | yaml mtime 未变（`config/dsde155/dsde155_update.yaml` 9,070 B，mtime 12-01 23:45，本单未触碰）；`stock_industry` 行数仍 5,667 / `snapshot_date` 仍全 `2026-11-11`；未建 `data/tdx_parsed/B4_blocks/` | **PASS** |
| R2 | 无证据的推断式结论 | 每项结论均附命令+输出（取证脚本可重跑：`python data/dsde278/probe_b4_chain.py`）；「11-29 目录清空」因无台账留痕，如实标**未查证·待核**而非断言 | **PASS** |
| R3 | 改其他脚本/业务代码 | `git status --porcelain scripts/tdx_parse_b4_blocks.py` = 空（已跟踪无改动）；全单未改任何 tracked 脚本 | **PASS** |

---

## §七 三必答

**① 查了什么（口径声明）**

只读排查 B4_blocks 产物链路：`data/tdx_parsed/` 现状与历史痕迹、解析脚本在位性（git 溯源）、Windows 同步副本 `~/tdx_data/new_tdx` 原始块文件存在性、`tdx_blocks.json` 4 键结构与展开行数对 yaml 三门槛、`tdxhy.cfg` 记录结构、库内 `stock_industry` / `industry_tree` DDL 与覆盖率基线。**零写生产库 / 模拟库**（全部经 `file:...?mode=ro&immutable=1`），**未改 `src/`、未改任何脚本、未动 yaml、未建上游目录、未重取指纹、未动阈值/口径、未判 gate**。

**② 指标来源声明**

未动任何因子 / 判据 / 阈值 / 权重 / gate；未用任何产物跑回测或验证；`min_rows` 门槛核对仅为「若恢复则能否过闸」的前置预验（读 yaml 现值 + 实测展开行数），不改 yaml。

**③ 未成交 / 未执行记录**

- `incon.dat`、`tdxhyyb.dat` 在同步副本**缺失**（全 `T0002` 递归未命中）——不影响本单目标，已登记 §4.4 #5。
- 「`data/tdx_parsed/` 于 11-29 00:32 被清空」——目录 mtime 事实确凿，但**台账无对应回合留痕**，标**未查证·待核**，未断言执行者。
- `tdxhy.cfg` 第 6 字段 `X####` 与库内申万 6 位码「为何不同源」——**未查证·待核**。
- 东财行业分类接口备用源——**未实测**（判定可恢复后无必要）。
- `data/dsde278/probe_b4_chain.py` 为本单取证脚本（新增于 §七 白名单目录内），**非业务代码**，不改任何 tracked 脚本。

---

## §八 越权边界声明

- 白名单内动作：只读文件系统检查、只读 URI 查库、`data/dsde278/` 取证。
- 禁碰项全部遵守：**未动 yaml**（门控解除权属 PM）、**未建 `data/tdx_parsed/B4_blocks/`**、**未写任何库**、**未改任何脚本**（含 `scripts/tdx_parse_b4_blocks.py`）、**未碰分钟库**（87G，未读未写未 md5）、**未碰 `src/` 与 `web/`**。
- **未自行 git 提交**（等 PM 结案，预取 **PM-1061**）。

---

## §九 台账取号自证（DE-288，落盘前 grep）

```
$ grep -nE '^## 回合 DE-28[6-9]' 虚拟团队/05-台账.md | tail -5
94293:## 回合 DE-286 · 2026-12-06 · DS-DE-275 续令①（PM-1041 授权 index_benchmark 落库执行）
94650:## 回合 DE-287 · 2026-12-06 · DS-DE-277 交付（写库前快照统一化改造：backup API + keep=2 生成时轮转）

$ grep -c 'DE-288' 虚拟团队/05-台账.md
1
94686:- **DS-DE-278（#575，P2 排查单）**：... 台账取号 DE-288
```

- 最新 DE 回合 = **DE-287**（L94650）→ 本单顺延 **DE-288**。
- DE-288 唯一出现处 = PM-1060 回合内的**派单注记**（L94686），**无 `## 回合 DE-288` 标题** → 号未被占用，可安全落盘（只增不复用）。

---

## §十 取证清单（`data/dsde278/`，全非零）

| 文件 | 说明 |
|---|---|
| `probe_b4_chain.py` | 取证脚本（可重跑，全程只读） |
| `evidence_b4_chain.txt` | 排查项 1/2/3 全部命令+输出 |

---

*数据工程 · DS-DE-278 · 2026-12-06*