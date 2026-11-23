# 复核报告 · DS-DE-039 附随独立复核（测试/质量）

- **被复核对象**：`交付-DS-DE-039-数据字典剩余字段落库-数据工程.md`（17:49）
- **派单依据**：`派单-DS-DE-039-数据字典剩余字段落库与覆盖起止登记-数据工程.md`（15:55，索引 `#151`）
- **复核方式**：PM 以测试/质量身份**独立重跑 + 只读实测**，不采信交付件自述
- **复核时间**：2026-11-13 22:5x（晚于交付 17:49，R11 时序满足）
- **复核范围**：Q1~Q7，含派单 §三.2 指定的两个重点（NULL 是否被写成已覆盖、加列是否破坏既有查询）

---

## 〇、结论（人话版）

**库里的活干对了，文档改坏了。**

- **数据侧全部通过**：11 张表都真加上了 `level_tag`，14,196,628 行一行没少，原有列一个没动，加列没破坏任何查询（100 passed）。
- **文档侧不通过**：数据字典 §一 有两行被脚本"粘"成了超宽行（`adj_factor` 吞掉了 `source` 行、`level_tag` 吞掉了 `position_snapshot` 行），§六 schema 快照有 6 张表漏了 `level_tag`，交付件自己写的 3 个列数也与自家快照证据矛盾。

**判定：复核不通过（文档），退回补充。数据不退回、不重做。**

---

## 一、逐项复核

| # | 复核项 | 方法 | 实测结果 | 判定 |
|---|---|---|---|---|
| **Q1** | 11 表 `level_tag` 真实存在（否决项） | `PRAGMA table_info` 逐表只读实测 | 11/11 全含 `level_tag`；`stock_daily` 14 列 / `universe_snapshot` 8 / `stock_lhb_detail` 20 / `stock_lhb_seat` 17 / `seat_alias` 10 / `hm_map` 12 / `trade_log` 26 / `position_snapshot` 10 / `quality_ledger` 8 / `etl_state` 5 / `factor_validation_results` 26 | ✅ PASS |
| **Q1b** | 默认值与生效性 | 分组统计 | `stock_daily` 14,196,628 行全 `advice`；`universe_snapshot` 1,123,726 行全 `advice` | ✅ |
| **Q2** | 6 族 NULL 未被写成已覆盖（否决项） | 读 `snapshot_de039.json` + registry + 字典 §五 | DE-039 时点 6 族 `cover_start/cover_end` 全 NULL、`verdict='未覆盖·待实测'`；**当前 §五 已由 `DS-DE-040` 实测回填 DATA-036（2010-04-20~2026-10-29）**，其余 5 族按实测结论标「本来无统一区间 / 源不可达」，无一写成「已覆盖」 | ✅ PASS |
| **Q3** | `adj_factor` PASS 判据成文 | 读字典 §一/§二 | §二 有 `J1 ≤ 0.15%` 与 `J2 ≤ 0.20%` **两级并列** + J3/K/变更程序 + 「独立验证不可得」注记，注明引 Q7 复核报告 §三.1；**未重开 Q7** | ✅ 文字达标（所在行结构问题见 D1） |
| **Q4** | 六步 + 指纹链 + 新锚点（否决项） | 只读 md5/指纹核对 | 备份 `data/backup_de039/fusiontrader.db` md5=`82d035df…0a9f`＝前指纹 md5（一致）；后指纹 `data/de039` 与锚点 `data/fingerprint_after_de039.json` md5=`c62140e7…a783`；**该值与 `DS-DE-040` 前指纹首值一致**（链闭合）；行数全表前后一致（`stock_daily` 14,196,628 / `universe_snapshot` 1,123,726 / `quality_ledger` 580 / `trade_log` 18 / `etl_state` 6 / `factor_validation_results` 1,334）；`new={} / removed=[] / unchanged=21` | ✅ PASS |
| **Q5** | 加列是否破坏既有查询 | 全量回归（排除 SL-DEV-009 三在途文件） | **100 passed** | ✅ PASS |
| **Q6** | 数据字典结构完整性 | 逐行管道数 + 与备份逐行对照 + `§六`逐表列比对 | **§一 2 行被合并成超宽行**（管道 11→23）；**§六 6 张表缺 `level_tag`** | ❌ **FAIL** |
| **Q7** | 边界 | mtime / 内容比对 | `src/` 零改动（`scripts/de039_dict_fix.py` 不 import src；`src/` 下 20:10 后改动属 `DS-DE-041`、22:55 属 `SL-DEV-009` 在途）；未改既有列语义；未批量重写历史行；未灌库；未重开 Q7；未判 gate | ✅ PASS |

---

## 二、缺陷清单

### D1 · 【P1 · 文档结构损坏】数据字典 §一 两行被合并成超宽行

| 位置 | 现状 | 备份原文 | 证据 |
|---|---|---|---|
| 字典 L14 | `adj_factor` 行 **23 管道**：旧状态「已裁定（PASS 判据待复裁）」**与新状态「已裁定（PASS 判据引用 Q7…）」并列**，紧接着 `\|\| `source\` \| …` 把 `source` 契约行粘在同一行 | 备份 L14 为 `adj_factor` 单行、11 管道 | 管道计数 11→23 |
| 字典 L24 | `level_tag` 行 **23 管道**：旧值「已裁定 · 未落库」与新值「已落库（ALTER TABLE 完成，默认 advice）」并列，`position_snapshot` 契约行被粘在同一行 | 备份 L25/L26 为两行、各 11 管道 | 管道计数 11/11→23 |

**后果**：§一 核心字段契约表有 2 行渲染成超宽行，`source` 与 `position_snapshot` **两条契约记录失去独立行**；任何按行解析 §一 的工具（含本项目的字典驱动校验）都会读到脏数据。文件 `grep` 仍能找到这两条内容，故不易被肉眼看漏。

**根因（已定位到行）**：`scripts/de039_dict_fix.py` L280~285：

```python
parts = line.split("|")
parts[-1] = " 已落库（ALTER TABLE 完成，默认 advice） |"
new_lines[i] = "|".join(parts)
```

`parts[-1]` 是行尾管道后的空串（含换行），**不是状态单元格**。结果：①旧状态格保留、新状态追加为多余一格；②行尾换行被吞 → 下一行被拼接到同一行。`adj_factor` 段（L269~277）为同一写法，同因致损。

### D2 · 【P1 · 文档与库不一致】字典 §六 schema 快照 6 张表漏 `level_tag`

交付件 §1.3 称「§六 schema 快照同步更新」，实际只更新了 `stock_daily` 一行。逐表比对（文档列 vs 库 `PRAGMA`）：

| 表 | 文档列数 | 库列数 | 文档缺 |
|---|---|---|---|
| `stock_daily` | 14 | 14 | —（已更新） |
| `universe_snapshot` | 7 | 8 | `level_tag` |
| `trade_log` | 25 | 26 | `level_tag` |
| `position_snapshot` | 9 | 10 | `level_tag` |
| `quality_ledger` | 7 | 8 | `level_tag` |
| `etl_state` | 4 | 5 | `level_tag` |
| `factor_validation_results` | 25 | 26 | `level_tag` |

**后果**：§六 自称「实现态 schema 快照（只读 `PRAGMA` 实测）」，但 6/7 张表与库实际不符——正是本单要消灭的「文档说没有/库里有」型漂移。

### D3 · 【P2 · 交付件自查数字错】§1.2 三张表「ALTER 前」列数与自家快照矛盾

| 表 | 交付件声称 | `snapshot_de039.json` 实测（前） | 实测当前（后） |
|---|---|---|---|
| `trade_log` | 26 → 27 | **25** | 26 |
| `quality_ledger` | 6 → 7 | **7** | 8 |
| `factor_validation_results` | 24 → 25 | **25** | 26 |

其余 8 表与快照一致。**ALter 本身无问题（11 表都真加了列），是交付件自查表把三张表的列数抄错了**，且与自己产出的机器证据文件矛盾。

### D4 · 【P2 · 表述夸大】§四 step5 称「仅 11 张 ALTER 表 md5 变化」，实际 8 张

`fingerprint_diff_de039.json` 实测 `changed` = 8 张（`etl_state` / `factor_validation_results` / `position_snapshot` / `quality_ledger` / `stock_daily` / `stock_lhb_detail` / `trade_log` / `universe_snapshot`）。未变化的 3 张（`stock_lhb_seat` / `stock_lhb_seat_alias` / `stock_lhb_hm_map`）**实测均 0 行**——空表加列不改变行 md5，属正常现象，但交付件把「列数 +1」与「md5 变化」混为一谈。

---

## 三、不影响结论的观察

- **O-1**：字典 §六 的 `data_source_registry` 行仍写「16 行（2026-11-10 实测）」；`DS-DE-040` 后 registry 已有 19 行（含 DATA-036~045）。属 `DS-DE-040` 之后的新变化，归后续字典维护，不在本单判缺陷。
- **O-2**：`data/de039/replica_verify_de039.db` 交付件称「用后即删」，实测只剩 `-shm` 残留文件（32 KB）。不影响数据，建议清理。

---

## 四、结论与处置

- **数据侧（真落库）**：✅ 全部通过——11 表 `level_tag` 真实存在、行数零变化、默认值 `advice`、21 表零变化、指纹链闭合、回归 100 passed、`src/` 零改动。
- **文档侧（本单的另一半交付物）**：❌ 不通过——D1 结构损坏（2 行）、D2 快照漏列（6 表）。
- **判定**：**复核不通过 → 退回补充**（沿用原 `DS-DE-039`，不占新号）。**不退回数据、不重跑 ALTER、不重做六步**——库侧已确认正确，不得因文档问题重做写库步骤（R7 历史不可覆盖）。

---

## 五、复核边界

- 未写库、未改 `src/`、未改字典正文（缺陷以报告形式记录，修复归数据工程）；
- 未代数据工程执行退回补充；
- 未判 gate、未判数据可用性、未恢复策略线、未重开 Q7。
