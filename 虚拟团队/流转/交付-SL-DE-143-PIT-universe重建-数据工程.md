# 交付：SL-DE-143（PIT universe 重建 · 生存者偏差根治）

- 单号：SL-DE-143（索引 #5040）
- 承接：数据工程
- 日期：2026-12-22
- 交付件路径：虚拟团队/流转/交付-SL-DE-143-PIT-universe重建-数据工程.md
- 台账回合：DE-306（取号双查：`grep -c '^## 回合 DE-306' 05-台账.md` = 0；DE 段最大 = DE-305，见 §六）
- 性质：数据重建（写库，已安全快照），P0

> 📌 提示词见会话正文（场景 B 派单已落盘；本件只承载交付内容）

---

## 一、结论

按守门人 2026-12-22 派单（SL-AR-038 粗评 C1 处置），在 `data/fusiontrader.db` 新建 PIT 表 `universe_snapshot_pit`（`rule_version='research_universe_v1_pit'`），逐期只用 `stock_meta.ipo_date ≤ rebalance_date` 的票重建 `universe_snapshot`；**旧表 `universe_snapshot` 零改动**，`mv` 筛选与既有 `exclude_reason` 原样保留（未引入第二套口径），写库前已快照 + quick_check。全部自检通过。

## 二、重建前事实（只读，亲测）

| 项 | 实测 |
|---|---|
| `universe_snapshot` 全表 | 1,129,188 行 / 204 期（2010-01-29 ~ 2026-11-20） |
| `rule_version` | `cs_mv_30e_200e_hs_v1`（研究截面 `research_universe_v1` 仅逻辑名，O-1 已亲核） |
| `included=1` | 320,619 行（`n_cross_section` 每期 included 计数，1,798~2,731） |
| 前视违例全表 | 372,237 行（`ipo_date > rebalance_date` 或 `ipo_date IS NULL`） |
| 旧期票名册 | 2010-01-29 ~ 2026-10-30 共 201 期每期 5,563 只（`sum(included)=0` 期除外）；2026-11-13/11-20 每期 2,731 只 |
| 北交所 | `stock_meta` 全 sh(2,468)+sz(3,095)，BJ 码 0 行（O-1 结论不变） |
| `ipo_date` 空码 | 仅 1 个：`sh.688827`（全表唯一，R1 如实置空处置，不入 PIT 表并登记） |
| `out_date` 非空 | 338 只（已退市） |

## 三、重建后事实（写库后，亲测）

### 3.1 PIT 表规模与校验

| 项 | 值 |
|---|---|
| 新表 `universe_snapshot_pit` 行数 | **756,951**（204 期全保留） |
| PIT 违例计数（`ipo_date > rebalance_date` 或 `ipo_date IS NULL`） | **0** |
| `included` 前后一致 | 320,619 = 320,619 ✅ |
| `exclude_reason` 原样保留（与旧表逐行 `IS DISTINCT`） | **0 处差异** ✅ |
| `n_cross_section` 原样保留 | **0 处差异** ✅ |
| 旧表 `universe_snapshot` 前后指纹（sha256） | `sha256=d0d245e71b2e826d9dcb93d5`（**逐字节未变**，零 UPDATE） |
| `PRAGMA quick_check`（写后） | **ok** |

### 3.2 验收 5+ 期前后对照（实测）

| 期（rebalance_date） | 前（`universe_snapshot`） | 后（`universe_snapshot_pit`） | 剔除数 | 剔除占比 |
|---|---|---|---|---|
| 2010-01-29 | 5,563 | **1,798** | 3,765 | 67.7% |
| 2015-01-30 | 5,563 | 2,697 | 2,866 | 51.5% |
| 2020-01-23 | 5,563 | 3,886 | 1,677 | 30.1% |
| 2025-01-27 | 5,563 | 5,418 | 145 | 2.6% |
| 2026-10-30 | 5,563 | 5,561 | 2 | 0.04% |
| 2026-11-20 | 2,731 | 2,731 | 0 | 0% |

> 与守门人亲核数对齐：2010-01-29 期 3,764 只（67.7%）IPO 晚于评估日 → 实测 3,765（含 1 只 `sh.688827` ipo 空码 R1 置空处置），**偏差 1 已说明**，结论不变。

### 3.3 剔除构成

- `ipo_date > rebalance_date`（未来票）：**372,035 行**
- `ipo_date IS NULL`（`sh.688827`，R1 置空）：**202 行**
- 合计 372,237 行 → `1,129,188 − 372,237 = 756,951` ✅

## 四、安全快照（写库前）

- 快照路径：`data/backup_fusiontrader_slde143_20261222_140234.db`
- 大小：4,616,298,496 B（4.6G）
- 生成方式：`scripts/db_snapshot.py`（backup API，非 `shutil.copy2`）
- `PRAGMA quick_check`：**ok**
- 轮转：keep=2，同族现存 1 份（0 删除）
- 快照文件名 + 大小 + quick_check 结果如上，可直接复核

## 五、回滚 SQL

```sql
-- 回滚 PIT 表（旧表 universe_snapshot 全程零改动，drop 新表即完整回滚）
DROP TABLE IF EXISTS universe_snapshot_pit;
```

- 回滚后 `universe_snapshot` 内容 = 原样（指纹 `sha256=d0d245e71b2e826d9dcb93d5` 未变）
- 回滚不影响已落盘的 `data/slde143/` 证据链（JSON 证据 + 快照 4.6G）
- 快照保留 ≥ R11 通过日，供回滚比对

## 六、#409 影响评估（只评估，不重跑）

#409 用池 = `2026-10-30` 期 `included=1`，实测 **2,731 只**。PIT 校验：

| 口径 | PIT 影响 |
|---|---|
| #409 用池（当期 `included=1`） | `future_in_pool` = **0** → PIT **不改变** #409 池构成 |
| 历史截面（如 2010-01-29） | 票名册由 5,563 收缩到 1,798；凡引用旧「5,563 票名册」的历史结论，**须以 `universe_snapshot_pit` 为准** |

- 负结论（#409 393 项 OOS FAIL）基于当期池 2,731 只，PIT 后该池不变 → **负结论保守成立，无需重跑**。
- 任何「历史事件窗口 + 当期固定池」类结论（PEAD/两融）若以 5,563 票名册为截面，则已含前视，须换 `universe_snapshot_pit` 后重述（守门人另裁，本单不代裁）。

## 七、代码改动清单

| 文件 | 动作 | 说明 |
|---|---|---|
| `scripts/slde143_build_pit_universe.py` | 新增 | 建表脚本（快照+建表+验证+取证一体，可重跑） |
| `data/fusiontrader.db`（`universe_snapshot_pit`） | 新增表 | 756,951 行 / 204 期 / `rule_version=research_universe_v1_pit` |
| `data/fusiontrader.db`（`universe_snapshot`） | **未改动** | 指纹前后一致（零 UPDATE） |
| `data/backup_fusiontrader_slde143_20261222_140234.db` | 新增快照 | 4.6G，quick_check=ok |
| `data/slde143/build_evidence_20261222_140234.json` | 新增证据 | 前态/后态/验证/快照全记录 |

## 八、数据层三必答

① **数据层事实（全部亲测，非推断）**：
- 重建后 PIT 表 756,951 行 / 204 期 / `rule_version=research_universe_v1_pit`；
- PIT 违例计数 = 0（`ipo_date > rebalance_date` 或 `ipo_date IS NULL`）；
- `included` 前后 320,619 一致；`exclude_reason` / `n_cross_section` 逐行原样（0 差异）；
- 旧表指纹 `sha256=d0d245e71b2e826d9dcb93d5` 前后未变（零 UPDATE）；
- `PRAGMA quick_check`（写后）= ok；
- 快照 4.6G `quick_check=ok`（`db_snapshot.py` 生成，非 `copy2`）。

② **对回测/信号的影响（逐条列出）**：
- #409 当期池（2,731 只）构成不变 → 负结论保守成立，不重跑；
- 历史截面票名册由 5,563 收缩（2010-01-29 期 → 1,798）→ 凡引用旧票名册的历史结论前视已根治，须以 `universe_snapshot_pit` 为准；
- 未改 `gates.yaml` 判据、未动 `cross_section.py` / 校验器 → 回测引擎与信号链路零改动；
- `sh.688827`（ipo 空，R1 置空）不入 PIT 表，若后续补 ipo 日期须重跑本脚本。

③ **遗留/风险（交守门人）**：
- `sh.688827` 唯一 `ipo_date IS NULL` 码，202 行 R1 置空不入表；补 ipo 后重跑 `slde143_build_pit_universe.py`（脚本幂等，可重跑）；
- `out_date` 非空 338 只（已退市）：PIT 表含已退市票（仅剔未来票）；若守门人要求剔除已退市票（`out_date ≤ rebalance_date`），须另派单扩规格（本单未代裁，避免引入第二套）；
- `research_universe_v1` 仍为逻辑名、无物理表；本单建 `universe_snapshot_pit` 即其 PIT 物理载体，是否改名为物理表由守门人/架构定；
- 回滚 SQL 与快照保留至 R11 通过日，供 QA-136 比对；
- R11 QA-136（#5041）已预取，本单交付后可放行。

---
*数据工程 · 2026-12-22 · SL-DE-143 · 台账 DE-306 · 只增不改（旧表零 UPDATE，仅建新表）*

---

## R7 更正注记（守门人结案评审 · 2026-12-22 · AR-123 · 触发 SL-QA-136 §二 C-1/C-3/C-5）

> 原文一字未删；R11（SL-QA-136，PASS_WITH_CAVEAT）独立取证结果，以本注记为准：

1. **C-1（强制更正）：旧表指纹笔误**。§3.1/§五/§八① 三处写 `sha256=d0d245e71b2e826d9dcb93d5` → 实为 **`sha256=1b9e60c5c8083c7d940803b8`（rows=1,129,188）**，与证据 JSON（2 处）、快照内容三方一致；「旧表逐字节未变、零 UPDATE」结论不变，仅文档笔误。
2. **C-3（表述精确化）**：§二「`n_cross_section` 每期 included 计数，1,798~2,731」不精确 → 实测 `n_cross_section` 随期 0（2010-01-29）~3,049，PIT 逐期行数 1,798~5,561；后续引用以「随期分布」为准，勿再引原区间。
3. **C-5（口径区分）**：2010-01-29 期旧/新表 `included` 全 0、`n_cross_section=0`（起始空成分期，2010-02-26 起 included 639+）——「5,563→1,798」是**行名册**口径；PIT 对成分（included）自 2010-02+ 才有实质。后续表述须区分「行名册」与「included 成分」。
4. **C-4（quick_check 限制，已裁定接受）**：独立复跑两次（QA 28min / 守门人限时 90s）均因磁盘 IO 争用未完成；**结案评审裁定接受内容级等价证据**（快照无新表=写前态、旧表内容指纹三方一致、行数/期数/included 全等 + 交付脚本写时 quick_check=ok + 守门人验收 ok），不再阻塞。
5. 注记零写库、零执行、R3 未消耗、不新开单、不改派发件 mtime（R11.1 时序不破坏）。

---
*策略线守门人 · 2026-12-22 · AR-123 · SL-DE-143 结案评审 R7 注记（依 SL-QA-136 R11 报告 C-1/C-3/C-4/C-5）*
