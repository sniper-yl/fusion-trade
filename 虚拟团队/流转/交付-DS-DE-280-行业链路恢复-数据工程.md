# 交付：DS-DE-280 · 行业链路恢复（B4 解析改码→重产→回补→门控待解除）

> **单号**：DS-DE-280　**索引**：#577　**派单回合**：PM-1074　**承接**：数据工程
> **台账回合**：DE-290（取号自证见 §九）　**执行时点**：2026-12-06 14:44~15:00（主链窗 19:30~21:30 外）
> **结论分档**：**PASS**（§三-A 五项全过 / §三-B R1~R3 全守；两处如实登记见 §六）

---

## §一 交付摘要

| 步 | 内容 | 结果 |
|---|---|---|
| **1 改码** | `scripts/tdx_parse_b4_blocks.py` L27-28 硬编码 Windows 路径 → 参数化（`TDX_SRC`/`B4_OUT` 环境变量） | ✅ 解析逻辑零改动（git diff 仅路径行 + `import os`），Ubuntu 侧可跑 |
| **2 重产** | 改码后脚本重产 B4_blocks 四产物 | ✅ concept **269** / industry **111** / stock_to_hy **5,586** / zs_map **604**（全与 278 历史量级一致） |
| **3 回补** | stock_industry（停 11-11）+ zs_index 关联更新 | ✅ stock_industry 5,230 行 + zs_index 604 行 → `snapshot_date=2026-12-06`；**申万列 5,585 行前后逐位一致** |
| **4 门控** | yaml `industry.refresh_enabled` 解除 | 🔒 **本单不含**（权属 PM，交付验收后执行） |

**内容零变更硬证据**：共同码 5,230 的 `tdx_industry_code` + `tdx_l1/l2/l3` 用源（stock_to_hy）+ `industry_tree`(TDXNHY) 前缀反查重算，与库内现状 **0 差异**（ind/l1/l2/l3 全 0）→ 回补本质为 **snapshot_date 刷新**（11-11→12-06），行业映射内容本身未变。

---

## §二 步骤 1：路径参数化（解析逻辑零改动）

**改动**（`git diff scripts/tdx_parse_b4_blocks.py`，共 27 行 diff）：

```diff
+import os
-T = Path(r"D:\new_tdx")
-OUT = Path(r"D:\文档\WorkBuddy\FusionTrader\data\tdx_parsed\B4_blocks")
+# DS-DE-280 路径参数化（仅路径来源；解析逻辑零改动）：
+#   TDX_SRC：通达信原始数据根（Windows 侧 D:\new_tdx；Ubuntu 侧 = ~/tdx_data/new_tdx 同步副本）
+#   B4_OUT ：B4_blocks 产物输出目录（仓库内 data/tdx_parsed/B4_blocks）
+T = Path(os.environ.get("TDX_SRC", "/home/super/tdx_data/new_tdx"))
+OUT = Path(os.environ.get("B4_OUT", str(Path(__file__).resolve().parent.parent / "data" / "tdx_parsed" / "B4_blocks")))
```

**零改动证明**：diff 其余行（`do_json` / `do_pipe_cfg` / `do_block_dat` / `do_blk_dir` / `main` 全部解析与落盘逻辑）**零改动**；`HQ = T / "T0002" / "hq_cache"` 由参数化 `T` 派生。`git diff` 逐行核查无任何非路径行（§三-B R3）。

**Ubuntu 侧可跑（贴命令+输出）**：

```
$ python scripts/tdx_parse_b4_blocks.py          # 默认 TDX_SRC=/home/super/tdx_data/new_tdx（Ubuntu 同步副本）
...
"outputs": {"tdx_blocks_concept.parquet": {"rows": 269, ...},
            "tdx_blocks_industry.parquet": {"rows": 111, ...},
            "tdx_blocks_stock_to_hy.parquet": {"rows": 5586, ...},
            "tdx_blocks_zs_map.parquet": {"rows": 604, ...}, ...}
```

---

## §三 步骤 2：重产 B4_blocks 四产物（行数与 278 对照）

| 产物 | 278 历史 | 本次 | 对照 |
|---|---|---|---|
| `tdx_blocks_concept.parquet` | 269 | **269** | ✓ |
| `tdx_blocks_industry.parquet` | 111 | **111** | ✓ |
| `tdx_blocks_stock_to_hy.parquet` | 5,586 | **5,586** | ✓ |
| `tdx_blocks_zs_map.parquet` | 604 | **604** | ✓ |

产物落 `data/tdx_parsed/B4_blocks/`（仓库内 data/，不入 git）；另生成 `tdxhy.parquet` 5,672 / `tdxzsbase.parquet` 1,126 / `blk_blocknew` 2 / `blk_gs_bak` 11 / `manifest.json`（`admission=pending`，`generated_at=2026-12-06 14:44`）。四产物 md5：concept `8e04a81e…` / industry `885bef50…` / stock_to_hy `e83f72a9…` / zs_map `431516d4…`。

---

## §四 步骤 3：stock_industry / zs_index 回补

### 4.1 回补口径（唯一依据 278 §4.3 + 280 派单 §一 步3）

- **权威源** = `tdx_blocks_stock_to_hy.parquet`（tdx_blocks.json 展开态），非 `tdxhy.cfg`——两源对 **82 码**行业归属不一致，而 stock_to_hy 与库内现状 **0 不一致**，证明库内现状为 stock_to_hy 系（§六.1）。
- `code`：`000001.SZ` → `sz.000001`（278 §4.3）。
- `tdx_l1/l2/l3`：`industry_tree`(taxonomy=TDXNHY) 按 `tdx_industry_code` 前缀反查——level1=`code[:3]`、level2=`code[:5]`、level3=自身若为 level3 码。**全量校验 5,230 共同码 0 不一致**（ind/l1/l2/l3 全 0）→ 查找规则与库内现状完全一致，回补零内容风险。
- `sw_industry_code/sw_l1/sw_l2/sw_l3`：**保留现值不动**（死线，B4 产物无法供给）。
- `snapshot_date`：`2026-12-06`（today，满足 `expect_snapshot_date: today`）。
- 全集差（源有库无 356 / 库有源无 437）**不 INSERT 不 DELETE**，如实登记交 PM（278 §4.4 #4）。

### 4.2 写库（`scripts/dsde280_backfill_industry.py --write`）

```
[content_proof] 共同码 5230: ind=0 l1=0 l2=0 l3=0  → 内容零变更
[db_snapshot] backup_dsde280_20261206_145921.db (4,477,050,880 B) quick_check=ok
[UPDATE] stock_industry 5230 行 + zs_index 604 行 → snapshot_date=2026-12-06
[checkpoint] PASSIVE=[0,5,5] TRUNCATE=[0,0,0]（busy=0）
[verify] rows 5667→5667 / 604→604 不变; MAX 双 2026-12-06; sw 死线 PASS; zs 内容不变; 5230/5230 bump
[PASS] stock_industry 5667→5667, MAX=2026-12-06; zs_index 604→604, MAX=2026-12-06; sw 死线 PASS
```

### 4.3 验收 §三-A 逐项

**① stock_industry MAX(snapshot_date)=最新 + 申万列 5,585 行前后逐列一致** ✅

| 项 | 写库前（快照 ATTACH） | 写库后 | 对照 |
|---|---|---|---|
| `stock_industry` 行数 | 5,667 | 5,667 | ✓ 不变 |
| MAX(snapshot_date) | 2026-11-11 | **2026-12-06** | ✓ 最新 |
| `sw_industry_code` 非空 | 5,585 | 5,585 | ✓ |
| `sw_l1/sw_l2/sw_l3` 非空 | 5,585/5,585/5,585 | 5,585/5,585/5,585 | ✓ |
| 申万列内容 md5 | `eb489391…` | `eb489391…` | ✓ **逐位一致** |

申万列**全量**（5,667 行 × 4 列）快照 vs 现库逐行比对 = `sw_rows_identical: true`（含抽样 10 行展示 sh.600000/600004/600006…，见 `step3_sw_compare.json`）。

**② zs_index 关联更新 + 写库前后 md5 对照** ✅

- `zs_index` 604→604 行，MAX(snapshot_date) `2026-12-02→2026-12-06`；`block_code+block_name` 内容哈希前后一致（`zs_content_unchanged: true`，604 码与当前 zs_map 产物 0 集合差 / 0 名称不一致）。
- md5：写库前 `c54345a8b5e8b46e91bdba9c3eda2a75`（= DS-DE-279 写后，本单前基线）→ 写库后 `66e51a641ae2020e741da553ac783d2c`。
- 快照在线一致性：`PRAGMA quick_check = ok`，`journal_mode = delete`，快照 md5 `cb2a2ce3…`。

**③ 取证 `data/dsde280/` 全非零 + 三必答** ✅

```
$ for f in data/dsde280/*; do printf "%12d  %s\n" "$(wc -c < "$f")" "$f"; done
    4477050880  data/dsde280/backup_dsde280_20261206_145921.db   ← 写前快照
           32768  data/dsde280/backup_dsde280_20261206_145921.db-shm
               0  data/dsde280/backup_dsde280_20261206_145921.db-wal   ← 零字节无未提交
            2085  data/dsde280/evidence_step3.json
            1068  data/dsde280/step1_git_diff.txt
             472  data/dsde280/step2_rowcount_compare.json
             ...
```

三必答见 §五。

---

## §五 三必答

**① 改了什么**
`scripts/tdx_parse_b4_blocks.py` **路径参数化**（L28-35，仅路径来源行 + `import os`，解析逻辑零改动）；重产 `data/tdx_parsed/B4_blocks/` 四产物（269/111/5,586/604，与 278 一致）；`stock_industry` **UPDATE 5,230 行** + `zs_index` **UPDATE 604 行** `snapshot_date→2026-12-06`（零内容变更，见 ②）；新增回补脚本 `scripts/dsde280_backfill_industry.py`；取证落 `data/dsde280/`。**零 INSERT / 零 DELETE / 零 DROP / 零 REPLACE**，申万列未动。

**② 为什么这么改**
278 排查结论：B4 链路**可恢复**，唯一阻断 = 脚本硬编码 Windows 路径（`D:\new_tdx`）。① 参数化使脚本可在 Ubuntu 同步副本上运行；② 重产恢复四产物；③ 回补把 `stock_industry`（停 11-11）/`zs_index` 刷新至 today。**申万列（5,585 行）B4 产物无法供给，必须保留现值**——DS-DE-199 口径教训同源（禁引入第三套行业口径），故死线保留 + 内容零变更（重算 0 差异证明现状已是正确映射，无需改内容，只需刷新快照日期）。不 INSERT 新码（356 源有库无）：全集扩编（北交所/IPO）属 278 §4.4 #4 待 PM 裁决，本单不越权。

**③ 如何验证**
四层独立验证：(a) **git diff 逐行**——仅路径参数化行，解析逻辑零改动（R3）；(b) **重产行数对照**——四产物与 278 历史量级全一致；(c) **申万列死线**——写库前快照 ATTACH vs 现库，5,667 行×4 列逐行比对 `identical=true` + 非空 5,585 前后一致 + 内容 md5 逐位一致 `eb489391…`；(d) **内容零变更证明**——5,230 共同码用源+industry_tree 重算 tdx 列，0 差异。md5 前后 `c54345a8→66e51a64`，checkpoint busy=0，快照 quick_check=ok。

---

## §六 遗留与说明（如实登记）

1. **权威源选择**：`stock_to_hy`（tdx_blocks.json）与 `tdxhy.cfg` 对 **82 码**行业归属不一致（如部分股票在 tdxhy.cfg 归 A 行业、tdx_blocks.json 归 B）。以 `stock_to_hy` 为权威源——它与库内现状 **0 不一致**（证明库内现状是 stock_to_hy 系），`tdxhy.cfg` 的 82 码差异为**源级观察**（两 B4 产物不完全一致），登记待 PM 评估（是否属 tdxhy.cfg 解析口径问题，超本单）。
2. **全集差（278 §4.4 #4 待 PM 裁决）**：源有库无 **356**（352 北交所 `bj.92xxxx` + 4 SH/SZ：sh.601059/sh.601198/sz.000016/sz.301139）；库有源无 **437**（397 sh + 38 sz；多为 `sh.92xxxx` 北交所码误标市场前缀 + B股 `sh.9009xx` + 部分科创板）。**本单不 INSERT 不 DELETE**，行数不变（5,667）。其中 **357 库有源无码带申万值**（属 sw-5,585），本单未触碰（snapshot_date 保持 11-11，sw 保留）。
3. **存量市场前缀误标（预存在，非本单引入）**：`stock_industry` 有 ~397 个 `sh.92xxxx`（北交所码误标为 sh 前缀），`tdxhy.cfg` 记为 `bj.92xxxx`。**本单不代修**（改 code PK 属 schema/数据裁决，超范围），如实登记交 PM。
4. **`tdx_l3` 半缺**：TDXNHY level3 仅 76 码（278 §4.4 #3），回补后 l3 仍部分 NULL（如 T1001 银行无 level3 子码），与现状一致，未改。
5. **步骤 4（yaml 门控解除）未执行**：权属 PM，交付验收后由 PM 解除 `industry.refresh_enabled`（§一 步4）。DE 全程未改 yaml（mtime 仍 12-01 23:45）。

---

## §七 越权边界声明

- 白名单内：`scripts/tdx_parse_b4_blocks.py`（仅路径行）、`data/fusiontrader.db`（stock_industry/zs_index）、`data/tdx_parsed/B4_blocks/`、`scripts/db_snapshot.py`（快照调用）、`data/dsde280/`、新增 `scripts/dsde280_backfill_industry.py`。
- 禁碰项全部遵守：**未碰申万列**；未删 stock_industry 既有行；**未改 yaml**；未改其他脚本（`scripts/tdx_parse_b4_blocks.py` 仅路径行，其余脚本零改动）；未碰 src/、web/；未碰分钟库；未 `git add`/未自行提交。
- **未自行 git 提交**（等 PM 结案，R11 预取 **DS-QA-224**）。

---

## §八 取证清单（`data/dsde280/`）

| 文件 | 说明 |
|---|---|
| `step1_git_diff.txt` | 路径参数化 diff（仅路径行 + import os，27 行） |
| `step2_rowcount_compare.json` | 四产物重产行数 vs 278 历史对照 |
| `step3_sw_compare.json` | 申万列写库前（快照 ATTACH）vs 现库逐行比对 + 抽样 |
| `evidence_step3.json` | 回补完整 profile（universe/content_proof/snapshot/checkpoint/verify/md5） |
| `backup_dsde280_20261206_145921.db` | 写前安全快照（4,477,050,880 B，quick_check=ok，keep=2） |

---

## §九 台账取号自证（DE-290，落盘前 grep）

```
$ grep -nE '^## 回合 DE-[0-9]+' 虚拟团队/05-台账.md | tail -2
94792:## 回合 DE-288 · 2026-12-06 · DS-DE-278 交付（行业 B4_blocks 产物链路排查：只读，结论=可恢复）
（DE-289 由 DS-DE-279 交付回合占用，见该回合）
```

- DE 段 DE-289 已由 DS-DE-279 占用 → 本单顺延 **DE-290**。
- 落盘前复核 `grep -c '^## 回合 DE-290' 虚拟团队/05-台账.md` = 0（尚未落盘，只增不复用）。

---

*数据工程 · DS-DE-280 · 2026-12-06 · 行业链路恢复（路径参数化→重产四产物→stock_industry/zs_index 回补 snapshot 12-06，申万列死线保留，内容零变更）*
