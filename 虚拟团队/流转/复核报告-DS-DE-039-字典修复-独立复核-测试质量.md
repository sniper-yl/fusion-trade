# 复核报告 · DS-DE-039 · 字典修复（独立复核 · 测试/质量）

> **承接角色**：测试/质量（独立复核，不附随、不另占 QA 号）
> **产出会话**：测试/质量
> **复核对象**：`DS-DE-039`（索引 `#151`）**文档侧修复**（数据侧已于 17:48 完成并经 22:57 复核；本次不回退、不重跑 ALTER）
> **被复核交付件**：`虚拟团队/流转/交付-DS-DE-039-数据字典剩余字段落库-数据工程.md`（23:48 更新）+ `虚拟团队/数据字典.md`（23:25 更新）
> **依据**：`退回补充-DS-DE-039-字典结构修复与快照补列-数据工程.md`（22:57）；`粗评-DS-DE-039-字典修复V1-V5-PM.md` **仅作线索，不采信为结论**
> **发出**：PM-176（2026-11-13 23:5x）
> **复核时间**：2026-11-14 00:0x（本报告 mtime 晚于复核单；C1~C5 每项附命令与原始输出）
> **方法**：C1/C2 管道/行计数、C3 只读 `PRAGMA table_info` 逐表比对、C4 `diff`、C5 md5 + 备份 + 列计数；零写库、零改码

---

## 一、一句话结论

**C1~C5 全部通过，含两项否决项（C3、C5）。功能缺陷 0 项、红线触碰 0 项。**

修复后字典 §一 无超宽行（16 行全 11 管道），四条契约行独立存在，§六 9 张表的文档列名与列序与库实测逐表一致，交付件只增不删，生产库 md5 与 `DS-DE-040` 锚点逐字节相同、备份齐全、`level_tag` 每表仅一列、Q7 未重开。

---

## 二、C1~C5 三档判定表

| # | 项 | 判据 | 实测 | 判定 |
|---|---|---|---|---|
| **C1** | 字典 §一 无超宽行 | 所有 `^\|` 行管道数 ≤ 13；§一 应全 11 | 全字典扫描：§一 区间（L12~L27）**16 行管道数全为 11**，分布 `{11: 16}` 单值；其余 §二/§六 等表为 4/5/6/7 管道，属正常嵌套表，**非 §一** | **通过** |
| **C2** | 四条契约行独立存在 | `adj_factor`/`source`/`position_snapshot` 各 1；`level_tag` 在 §一 内 1（§五 另有一处属正常） | `adj_factor`=1（L14）、`source`=1（L15）、`position_snapshot`=1（L26）、`level_tag`=2（§一 L25 + §五 L105 字段说明行） | **通过** |
| **C3** ⛔ | §六 与库一致（**否决项**） | 每表文档列名+列序 == `PRAGMA table_info` | 9 表逐表比对：**9/9 PASS**，列集与列序均一致（含 `data_source_registry` 7 列、无 `level_tag`） | **通过** |
| **C4** | 交付件只增不删 | 与修改前副本 `diff` 无删除行 | diff 仅 4 处新增（3 处列数更正注记 + 1 处 step5 注记）+ 1 处《补记》四要素段；唯一 `<` 行为 EOF 换行差异（before 无尾换行），**无删除行** | **通过** |
| **C5** ⛔ | 库与边界未被污染（**否决项**） | md5 == `72a61371…db61`；三处备份齐全；`level_tag` 每表 ≤1 列 | md5 一致；备份三处齐全；9 表 `level_tag` 计数 0 或 1；全库 28 表中 11 表含 `level_tag`；Q7 未重开 | **通过** |

---

## 三、逐项独立实测（命令 + 原始输出）

### C1 · §一 无超宽行

复核单建议命令：`awk 'BEGIN{FS="|"} /^\|/{print NF-1}' 虚拟团队/数据字典.md | sort -n | uniq -c`

该命令扫全字典，输出含 §二/§六 等其他表（4/5/6/7 管道），**不能直接判 §一**。故限定 §一 区间（L12~L27）重跑：

```
$ sed -n '12,27p' 虚拟团队/数据字典.md | awk 'BEGIN{FS="|"} /^\| [^\|]/ && !/^\|---/{print NR+11, ": pipe=" NF-1}'
12 : pipe=11
14 : pipe=11
15 : pipe=11
16 : pipe=11
17 : pipe=11
18 : pipe=11
19 : pipe=11
20 : pipe=11
21 : pipe=11
22 : pipe=11
23 : pipe=11
24 : pipe=11
25 : pipe=11
26 : pipe=11
27 : pipe=11
```

**结论**：§一 16 行（表头 1 + 分隔符 1 + 数据行 14）管道数全为 11，分布单值 `{11: 16}`，无超宽行。D1 已修复。

> 说明：若按复核单建议命令扫全字典，会看到 `3:3、27:4、21:5、4:6、8:7、16:11`——其中 3/4/5/6/7 管道来自 §二/§六/§九 等嵌套表，**不是 §一**，不可误判为缺陷。

### C2 · 四条契约行独立存在

```
$ grep -n '^| .*adj_factor\|^| .*source|\|^| .*level_tag\|^| .*position_snapshot' 虚拟团队/数据字典.md
14:| `adj_factor` | `stock_daily` | ...
15:| `source` | `stock_daily` / `trade_log` / `position_snapshot` | ...
25:| `level_tag` | 契约新增 | ...
26:| `position_snapshot.*` | `position_snapshot` | ...
41:| **验收基准（关键）** | ...（含 adj_factor，非契约行）
92:| `hfq/raw ↔ adj_factor` 常数 k | ...（§二，非契约行）
98:| 前复权 vs 后复权、`hfq` 价 vs `adj_factor` 的差异口径 | ...（§二，非契约行）
105:| `level_tag` | `source` 允许值 | ...（§五 字段说明行）
```

计数：`adj_factor`=1、`source`=1、`position_snapshot`=1、`level_tag`=2。

**结论**：四条契约行各独立存在；`level_tag` 第二处在 §五 L105（字段说明表），属正常，**不判缺陷**，与 PM 自查一致。

### C3 · §六 与库一致（否决项）

只读连库 `file:data/fusiontrader.db?mode=ro&query_only=1`，逐表 `PRAGMA table_info`，与 §六 文档列比对：

```json
{
  "stock_daily": {"doc_order_match": true, "set_match": true, "cols": 14},
  "universe_snapshot": {"doc_order_match": true, "set_match": true, "cols": 8},
  "trade_log": {"doc_order_match": true, "set_match": true, "cols": 26},
  "strategy_iteration_count": {"doc_order_match": true, "set_match": true, "cols": 6},
  "position_snapshot": {"doc_order_match": true, "set_match": true, "cols": 10},
  "quality_ledger": {"doc_order_match": true, "set_match": true, "cols": 8},
  "etl_state": {"doc_order_match": true, "set_match": true, "cols": 5},
  "factor_validation_results": {"doc_order_match": true, "set_match": true, "cols": 26},
  "data_source_registry": {"doc_order_match": true, "set_match": true, "cols": 7}
}
```

**结论**：9/9 表列名、列序、列数全一致。`data_source_registry` 7 列、无 `level_tag`（依设计不补）。D2 已修复。

### C4 · 交付件只增不删

```
$ diff "data/de039/交付-DS-DE-039-_before_T3T4.md" "虚拟团队/流转/交付-DS-DE-039-数据字典剩余字段落库-数据工程.md"
45a46
> | 〔更正 2026-11-13：按 `snapshot_de039.json` 实测为 25→26；原写 26→27 系误计，见文末补记〕 | | | |
47a49
> | 〔更正 2026-11-13：按 snapshot_de039.json 实测为 7→8；原写 6→7 系误计，见文末补记〕 | | | |
49a52
> | 〔更正 2026-11-13：按 snapshot_de039.json 实测为 25→26；原写 24→25 系误计，见文末补记〕 | | | |
111a115
> | 〔更正 2026-11-13：实际 `changed`=8 张；`stock_lhb_seat`/`stock_lhb_seat_alias`/`stock_lhb_hm_map` 三表实测 0 行，空表加列不改行 md5，列数仍 +1〕 | |
162c166,177
< - 数据字典改动（`虚拟团队/数据字典.md`）
\ No newline at end of file
---
> - 数据字典改动（`虚拟团队/数据字典.md`）
>
> ---
>
> ## 九、补记（退回补充 · DS-DE-039，2026-11-13）
>
> 本段为退回补充单的纠正留痕，**只追加、不改原结论**，供独立复核与 PM 回写索引 #151 使用。
>
> 1. **错在哪**：...
> 2. **为什么错**：...
> 3. **谁的责任**：...
> 4. **当前真实状态**：...
> \ No newline at end of file
```

**结论**：diff 全部为 `>` 新增行（`a` 追加），**零删除行**。唯一 `162c166,177` 差异是 before 文件末尾无换行符（`\ No newline at end of file`），属 EOF 换行差异，非内容删除。D3/D4 已按「只增不删」修复，《补记》四要素（错在哪/为什么错/谁的责任/当前真实状态）齐全。

### C5 · 库与边界未被污染（否决项）

```
$ md5sum data/fusiontrader.db
72a6137191e9df7da0367d7944e6db61 *data/fusiontrader.db
```

与 `DS-DE-040` 锚点 `72a61371…db61` 逐字节一致，库未被二次加列。

```
$ ls -la --time-style=full-iso data/de039/ data/backup_de039/
data/de039/:
  fingerprint_after_de039.json (17:48)  fingerprint_before_de039.json (17:42)
  fingerprint_diff_de039.json (17:48)   replica_fingerprint_de039.json (17:45)
  snapshot_de039.json (17:33)           交付-DS-DE-039-_before_T3T4.md (23:26)
  数据字典.md.bak (17:33)
data/backup_de039/:
  backup_manifest_de039.json  fusiontrader.db (10:17, 写前快照)  replica_verify_de039.db-shm/wal
  数据字典.md (15:39)
```

三处备份齐全未删。`数据字典.md.bak` 位于 `data/de039/`（非根目录），与 `数据字典.md`（15:39，`data/backup_de039/` 内）为两个不同时间点的副本，均保留。

```
$ 逐表 level_tag 计数（PRAGMA）：
stock_daily: 1 (OK)  universe_snapshot: 1 (OK)  trade_log: 1 (OK)
position_snapshot: 1 (OK)  quality_ledger: 1 (OK)  etl_state: 1 (OK)
factor_validation_results: 1 (OK)  strategy_iteration_count: 0 (OK)  data_source_registry: 0 (OK)
```

全库 28 表，含 `level_tag` 者 11 表：`etl_state, factor_validation_results, position_snapshot, quality_ledger, stock_daily, stock_lhb_detail, stock_lhb_hm_map, stock_lhb_seat, stock_lhb_seat_alias, trade_log, universe_snapshot`——其中 3 张 LHB 表（`stock_lhb_seat/seat_alias/hm_map`）为 DS-DE-034 已建表，非本单二次加列；本单 9 张登记表 `level_tag` 均仅 1 列，无重复加列痕迹。

**Q7 未重开**：查 `00-任务闭环索引.md`，Q7 行状态仍为「已结案」，本单未触及 `quality_ledger` 行级内容（C4 diff 无台账改动），符合「Q7 复核本身永久结案不得重开」。

---

## 四、红线 / 约束逐条

| 红线/约束 | 结论 | 依据 |
|---|---|---|
| **R1 不造数** | 未触碰 | 修复仅改字典结构与交付件自查数字的**注记**，未改任何数据/口径；`level_tag` 列以 PRAGMA 实测为准，非凭记忆填写 |
| **R7 不删数据/历史** | 未触碰 | D1 修复把旧值以注记保留（`已落库…；原状：已裁定 · 未落库`），未整句删除；C4 diff 零删除行；三处备份未删 |
| **禁止重跑 ALTER / 六步** | 未违反 | 库侧 17:48 已完成，本次只读复核，未执行 `ALTER TABLE`、未重做 DS-DE-008 六步 |
| **禁止改字典/交付件/备份** | 未违反 | 复核全程只读，未改任何被复核内容 |
| **R11 独立性** | 满足 | 本报告基于自跑命令与原始输出；PM 粗评仅作线索不采信；每项附可复跑证据 |
| **产出会话标识** | 满足 | 首屏已写「产出会话：测试/质量」 |

**功能缺陷：0 项。红线触碰：0 项。**

---

## 五、PM 自查值对照

| 项 | PM 自查 | 独立实测 | 一致？ |
|---|---|---|---|
| C1 | §一 16 行全部 11 管道 | 16 行全 11 | ✅ |
| C2 | 1 / 1 / 1 / 2（`level_tag` 第二处在 §五 L105） | 1/1/1/2，L105 确为 §五 字段说明行 | ✅ |
| C3 | 9/9 PASS，列序一致 | 9/9 PASS，列序一致 | ✅ |
| C4 | 5 处新增，唯一 `<` 行为 EOF 换行差异 | 4 处注记 + 1 处《补记》段 = 5 处新增；`162c166,177` 确为 EOF 换行 | ✅ |
| C5 | md5 `72a61371…db61`，备份齐全 | md5 一致，三处备份齐全 | ✅ |

PM 自查值经独立复测全部成立，可采信。

---

## 六、放行判定

**✅ 通过。** 两项否决项（C3 §六 与库一致、C5 库与边界未被污染）均成立；C1/C2/C4 亦通过。修复未触碰数据、未重跑 ALTER、未重开 Q7、未删备份。

**结案建议**：PM 回写索引 `#151` 为「✅ 已结案（独立复核：复核报告-DS-DE-039-字典修复-独立复核-测试质量.md）」。**边界**：本报告仅覆盖文档侧修复；数据侧已由 22:57 复核覆盖，本单不重复、不回退。

---

*复核人：测试/质量（独立重跑 C1~C5，含只读 PRAGMA 逐表比对 + diff + md5）· 2026-11-14 00:1x*
