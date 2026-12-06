# 交付：DS-DE-277

> **单号**：DS-DE-277　**索引**：#568　**派发回合**：PM-1036　**承接**：数据工程
> **台账回合**：DE-287（R7 取号顺延，见文末自证）　**日期**：2026-12-06
> **结论分档**：**PASS**（§三-A 五项全 ☑ / §三-B R1~R3 全过）

---

## §一 交付摘要

新增统一快照助手 `scripts/db_snapshot.py`，用 **sqlite3 backup API** 替代全仓 `shutil.copy2` 裸复制活库，并加**生成时即时轮转**（同族保留最新 keep=2 份）。

| 指标 | 数值 |
|---|---|
| 改造文件（tracked） | **44** 个 `.py`（`git diff --stat` = 44 files, +142/−132） |
| 新增 helper | `scripts/db_snapshot.py`（1 个，未跟踪新文件） |
| 转换调用点 | **78** 处 = `snapshot()` 41 + `replica()` 30 + `restore()` 7 |
| import 形式 | 裸 `import db_snapshot` 40 个（scripts/*.py）+ `from scripts import db_snapshot` 4 个（depth-2 子目录） |
| 涉 `.db` 的 `shutil.copy2` 残留 | **0** |
| 非 DB（json/md/parquet/注释）保持 copy2 | 13 处（逐条登记 §五） |

---

## §二 交付物：`scripts/db_snapshot.py` API

```python
snapshot(db_path, out_dir, prefix="backup", keep=2, verify=True, log_path=None, dest=None) -> Path
replica(src_path, dst_path) -> Path          # 唯一 shutil.copy2 豁免点
restore(src_path, db_path) -> None
```

- **`snapshot`**：`sqlite3.connect(file:...?mode=ro).backup(dst)` 在线一致快照 → 生成 `{prefix}_YYYYmmdd_HHMMSS[NN].db` → **立即轮转**（同族保留最新 keep 份，更旧连 `-shm`/`-wal` 同伴删除，逐文件记日志）→ `PRAGMA quick_check` 抽验，失败即删坏快照并抛错。
  - 家族匹配用精确正则 `_TS_RE = ^\d{8}_\d{6}(_\d{2})?\.db$`，**避免前缀子串碰撞**（`backup` 不吞 `backup_de082`；`backup_cal` 不吞 `backup_dim_*`）。
  - 同秒固定宽 2 位计数器 `_NN`，保证文件名字典序 == 生成先后序。
  - `dest=` 参数：固定名备份（`store_sys_margin.db` / `fusiontrader.db` 这类跨 stage 契约名）用 backup API 覆盖写、不改文件名、不参与轮转（无堆积，每跑覆盖）。
- **`replica`**：从**已闭合静态备份**做字节副本（供 R11 独立复核对拍 md5）。全仓 `shutil.copy2` 唯一豁免点，理由写入 docstring。
- **`restore`**：backup API 反向（src → 活库），替代旧的 `copy2(backup, live)` 直写。

---

## §三 存量调用点全量改造清单

完整逐文件逐行清单落 `data/dsde277/evidence_7_converted_inventory.txt`。分类如下：

| 家族 | 文件 | 转换形态 |
|---|---|---|
| **dsde155 活跃管线** | `dsde155/daily_update.py` L201/L228；`dsde155/dimension_update.py` L176/L220 | snapshot（`backup` / `backup_cal` / `backup_dim_{mapping_id}`）+ replica |
| **六步标准备份→副本→主库** | de082 / de083 / de081 / de080 / de079 / de086 / de077 / de_tdx_daily_incr / dsde117 / dsde227 / slde089 / slde105 / slde106 / slde090r / dsde118 / slde108_market_cap | snapshot + replica（+ 部分含 restore 回滚） |
| **固定名备份（跨 stage 契约，用 `dest=`）** | de043 / de036 / de039 / de035 / de062 | snapshot(dest=固定名) + replica |
| **BACKUP_PATH.txt 间接引用** | de008 / de047 / slde094_daily | snapshot（timestamped）+ replica(读出的静态路径) |
| **固定名/时间戳目录内** | de034（`backup_<stamp>/fusiontrader.db`） | snapshot(dest=) + replica（保留 `if not exists` 守卫） |
| **活库→验证副本直拷** | slde088_fetch（L206）、de043（L180） | snapshot 替代 copy2(live→replica) |
| **SLIM→temp 证据副本** | de041 | snapshot(dest=) |
| **已用 backup API，本单补 replica** | dsde200（L372 backup API 已在）；slde094_fundflow（L153 已在）；dsde222（L103 已在） | replica |
| **斜杠前缀（工具已修）** | de059_ingest_a/c/d | snapshot（`ROOT/data` + 干净前缀 `backup_fusiontrader_de059x`） |

**de059 斜杠前缀修复说明**：原式 `ROOT / f"data/backup_fusiontrader_de059a_{STAMP}.db"`，若把 `data/backup_...` 当 prefix 传入，`_family_glob` 用完整 prefix 比对 `p.name` 会失配 → **轮转永不触发**（堆积 bug 复发）。已拆分为 `out_dir=ROOT/"data"` + `prefix="backup_fusiontrader_de059a"`。

**import 机制修复（关键回归点，见 `evidence_6_import_mechanism.txt`）**：`python scripts/xxx.py` 运行时 `sys.path[0]=scripts/`、**ROOT 不在 path**，`from scripts import db_snapshot` 报 `ModuleNotFoundError: No module named 'scripts'`（已复现）。修复：
- depth-1（`scripts/*.py`，40 个）→ 裸 `import db_snapshot`；
- depth-2（`scripts/dsde155/*`、`scripts/dsde256/*`，4 个）→ `from scripts import db_snapshot` + 前置 `sys.path.insert` ROOT（dsde256 补插）。
- 实测：`python scripts/de082_ingest_xdxr.py` 与 `python scripts/dsde256/r8_backfill_xdxr.py` 均**已过 import 进入业务逻辑**。

---

## §四 验收门槛 §三-A（五项全 ☑）

- [x] **helper 单测**：`python scripts/db_snapshot.py --selftest` → 生成→轮转→`quick_check` ok（贴 `evidence_4_selftest_dryrun.txt`）
- [x] **存量调用点全量改造清单**：`grep -rn 'shutil\.copy2' scripts/ | grep -iE '\.db'` → **0**（贴 `evidence_3_residual_sweep.txt`）
- [x] **实测一轮目录 ≤ keep + 最旧自动清理**（前后 ls 对照，贴 `evidence_5_rotation_ls.txt`）：
  ```
  BEFORE : 0 份
  AFTER#1: 1 份  backup_..._115215.db
  AFTER#2: 2 份  backup_..._115215.db, backup_..._115216.db
  [db_snapshot] 轮转删除 backup_20261206_115215.db（保留最新 2 份）
  AFTER#3: 2 份  backup_..._115216.db, backup_..._115218.db
  [db_snapshot] 轮转删除 backup_20261206_115216.db（保留最新 2 份）
  AFTER#4: 2 份  backup_..._115218.db, backup_..._115219.db
  ```
- [x] **全仓 `shutil.copy2` 仅剩白名单豁免**：豁免 **1 处** = `db_snapshot.replica()` 内部（byte-copy 语义 + 源为已闭合静态备份）；其余 13 处均**非 DB**（§五）
- [x] **取证 `data/dsde277/` 全非零 + 三必答**（§八）：8 个取证文件，均 >1 KB

---

## §五 非 DB `copy2` 排除清单（保持不动，逐条说明）

| 位置 | 内容 | 排除理由 |
|---|---|---|
| `slde094_ingest_fundflow.py:340` | `LEDGER_JSON` → `资产台账_backup_slde094.json` | json，非 DB |
| `dsde120_annotate.py:117` | `LEDGER` → `backup_底座-数据资产台账.json` | json |
| `slde115/116/117/111` | `LEDGER` → `bak` | json（台账 json 备份） |
| `de066_fix_de022.py:59/63` | `DISP`/`DELIV` → `backup`/`deliv_before` | `.md`（派单/交付件文本） |
| `de039_dict_fix.py:174` | `DICT_FILE` → `dst_dict` | `数据字典.md`，文本 |
| `de063_parquet_rqye_null.py:86/104` | `PARQUET_SRC`/`backup_path` → `dst`/`rep` | `.parquet` |
| `de029_isolate_a3.py:107` | 目录遍历 `src`→`dst` | A3_fzline 目录内 parquet 隔离 |
| `dsde213/refresh_calendar.py:176/213` | `CAL_JSON` → `backup`/`tmp` | 日历 json |
| `de048_write.py:59` | 注释提及 `shutil.copy2`（L60 已用 `src.backup()`） | 非调用，代码已合规 |

---

## §六 反例 R1~R3（§三-B 全过）

落 `data/dsde277/evidence_r1_r3.json`（脚本 `run_r1_r3.py`，可重跑）。

### R1 连续生成 keep+2=4 份 → 始终 ≤ keep=2 ✅
`family_sizes_after_each = [1, 2, 2, 2]`；`final_count = 2`（第 2、3 份触发轮转删除最旧）。

### R2 活库带 `-wal` 做快照 ✅（**本单核心理由，硬证据**）
构造 WAL 模式 + `wal_autocheckpoint=0` + **写连接保持打开**（-wal 挂起 61,832 B）：

| 项 | 结果 |
|---|---|
| `wal_file_exists` / `wal_bytes` | `true` / **61,832** |
| `source_rows`（活库真实） | **2000** |
| `copy2_rows`（旧法裸复制主库文件） | **`null` = no such table: t** |
| `backup_api_rows`（新法） | **2000** |
| `backup_api_quick_check_ok` | `true` |
| 判定 | `copy2_torn_or_lost = true`，`backup_api_consistent = true` |

**说明**：`shutil.copy2` 只拷主 `.db`，`-wal` 不随拷 → 连**表结构都丢**（`CREATE TABLE` 尚未 checkpoint 落主库）。backup API 读 WAL → 完整 2000 行。

### R3 零数据改动（禁造数/禁口径变更）✅
```
source_sig   = [3, "2026-12-04", "validation"]
snapshot_sig = [3, "2026-12-04", "validation"]
identical    = true
```
（`index_benchmark` 行数/最大日期/`level_tag` 全等，单口径 `validation` 未引入第三套）

### 附加：双家族前缀碰撞防护 ✅
`backup_cal` × 2 与 `backup_dim_1001` × 2 **各自独立** keep=2，互不误删（`dim_not_eaten_by_cal = true`）。

### 附加：固定名 `dest=` ✅
`same_path = true`，`no_accumulation = true`（目录只有 `live.db` + `store_sys_margin.db`）。

---

## §七 md5 前后对照 + git 边界

### md5（本单零写库，四库均与 DS-DE-275 基线一致）

| 库 | 大小 | md5 | 对照 |
|---|---|---|---|
| `data/fusiontrader.db` | 4,477,050,880 | `f91a91aaf75457798cd77cc30e45095b` | **与 DS-DE-275 零写基线 SAME** |
| `data/store_sys_realtime.db` | 11,056,164,864 | `3eeb4f86e029fde7a64ffe63abbf8701` | **与 DS-DE-275 零写基线 SAME** |
| `data/store_sys_benchmark.db` | 5,918,720 | `b00b05fee28a78a63cb5e82249b11f9e` | **与 DS-DE-275 续令①写后 SAME**（35 行已落） |
| `data/store_sys_margin.db` | 1,374,400,512 | `3c42451d294d4457edec252e9d1b59f2` | DS-DE-275 无基线；mtime `2026-11-27 10:24`，今日未被触碰 |

`find data -name '*.db' -newermt '2026-12-06 00:00'` → 仅 `store_sys_benchmark.db`（DS-DE-275 续令①于 01:13:28 写入 35 行，非本单）。

### git 边界
- 改动 = **44 个 `scripts/**/*.py`**（+142/−132）+ 新增 `scripts/db_snapshot.py`。
- `src/`（口径/内容代码）：**零改动**。`data/`（数据本体）：**零改动**（仅新增 `data/dsde277/` 取证）。
- 分钟库 `store_str_minute_history.db`（87G）：**未触碰**（未读未写未 md5，遵守铁律）。
- de082 实测跑到了 `main()`：崩溃点在 `prepare_data()`（`main()` L147，**早于** `stage_backup`），且其 `DB`/`WORK` 为 Windows 路径 `D:\文档\...`（Ubuntu 不存在）→ **未写任何生产库、未生成新备份文件**（`data/backup_de082/` 为空已核）。

---

## §八 三必答

**① 改了什么**
新增 `scripts/db_snapshot.py`（backup API + 生成时即时轮转 + quick_check）；改造 44 个脚本、78 个调用点（snapshot 41 / replica 30 / restore 7），把 `shutil.copy2` 裸复制活库全部换成 backup API；非 DB 的 13 处 json/md/parquet copy2 保持不动并登记。

**② 为什么这么改**
PM-1034 实测快照堆积 285G 的根因是**无轮转**；dsde155 快照带 `-shm`/`-wal` 佐证 `copy2` 裸复制活库有撕裂风险。本单两层：轮转=**生成时即时清理**（不依赖事后人工）；快照方式=**官方推荐 backup API**（sqlite.org/backup.html）。R2 硬证据：WAL 挂起时 copy2 副本连表结构都丢（`no such table`），backup API 得全量 2000 行。

**③ 如何验证**
selftest（生成→轮转→quick_check）+ 前后 ls 对照（4 轮入库始终 ≤2 份、最旧被删）+ R1~R3 反例 + 双家族碰撞防护 + dest 固定名 + 全仓 `copy2` DB 残留 = 0 + 四库 md5 与 DS-DE-275 基线一致 + `src/`/`data/` 零改动。取证全落 `data/dsde277/`（8 文件非零）。

---

## §九 越权边界声明

- 白名单内：`scripts/db_snapshot.py`（新增）、44 个存量快照调用点、`data/dsde277/`。
- 禁碰项全部遵守：未改数据内容/口径/复权；未碰 `web/`、`orchestrator/`、分钟库本体；快照仍存原位（`data/<目录>/`），仅改生成方式与轮转。
- **未自行 git 提交**（等 PM 结案，预取 PM-1037）。

## §十 遗留与建议（交 PM 裁决，数据工程不越权）

1. **`dest=` 引入的 API 分支**：固定名备份（de043/de036/de039/de035/de062）不参与轮转。若 PM 认为这些站点也该纳入轮转，需单独评估跨 stage 文件名契约（`BACKUP_PATH.txt` / 固定名引用方）——属需求变更，非本单范围。
2. **`import` 机制分裂**：depth-1 裸 `import db_snapshot` 依赖「以 `python scripts/xxx.py` 方式运行」这一既有约定；若未来改用 `python -m scripts.xxx` 运行，depth-1 会失效（需统一加 ROOT insert）。建议 PM 裁决是否统一为 `from scripts import db_snapshot` + 全量补 ROOT insert。
3. **既有堆积清理**：本单只治「新增」，存量 285G 历史快照（PM-1034 已清过一次）不在本单范围；`db_snapshot.rotate(out_dir, prefix, keep)` 公开化后可一次性清历史。
4. **de029 / refresh_calendar 等非 DB copy2**：若后续统一要收敛「一切 copy2 都走助手」，需为 json/md/parquet 另设约定（非 DB，`replica()` 语义不适用）。
5. **DS-DE-277 未碰 DS-DE-275 遗留**：275 的 #1（归档库不灌）/#2/#3/#4（策略线 factor 脚本、industry 产物缺失）仍停手等 PM/用户归口，与本单无交集。

---

## §十一 台账取号自证（DE-287，落盘前 grep）

```
$ grep -nE '^## 回合 (DE-28[0-9]|DE-29[0-9])' 虚拟团队/05-台账.md | tail -5
93753:## 回合 DE-282 · 2026-12-05 · DS-DE-272 交付...
93773:## 回合 DE-283 · 2026-12-05 · DS-DE-273 交付...
93947:## 回合 DE-284 · 2026-12-05 · DS-DE-274 交付...
94253:## 回合 DE-285 · 2026-12-06 · DS-DE-275 交付...
94293:## 回合 DE-286 · 2026-12-06 · DS-DE-275 续令①...

$ grep -n 'DE-287' 虚拟团队/05-台账.md
94326:- **277 派单 R7 取号顺延**：预取 DE-286 已被 275 续令占用 → 277 台账取号顺延 **DE-287**（只增不复用）
```
- 最新 DE 回合 = **DE-286**（L94293）→ 本单顺延 **DE-287**。
- DE-287 唯一出现处 = DE-286 回合内的 R7 顺延注记（L94326），**无 `## 回合 DE-287` 标题** → 号未被占用，可安全落盘（只增不复用）。

*数据工程 · DS-DE-277 · 2026-12-06*