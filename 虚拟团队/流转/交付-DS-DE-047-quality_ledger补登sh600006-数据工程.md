# 交付 · DS-DE-047 · quality_ledger 补登 sh.600006（数据工程）

- **编号**：`DS-DE-047`（索引 #7 Q7 唯一开放缺陷补登）
- **交付方**：数据工程
- **交付时间**：2026-11-14 13:37
- **依据**：`派单-DS-DE-047-quality_ledger补登sh600006-数据工程.md`（PM，11-14 12:5x）；架构授权 `口径补丁-DS-AR-015 §四 L769`；权威事实源 `复核报告-阶段1-复权验证Q7-测试质量.md` §2.6 / §六-4
- **一句话**：向 `quality_ledger` 补登 `sh.600006` 一行（字段与既有行同构、值全部有据不伪造），走完 DS-DE-008 六步，diff 仅 `quality_ledger` 一表变化，新锚点 `fingerprint_after_de047.json` 落地。Q7 复核本身未重开。

---

## 一、补登行（字段同构 + 值全部有据）

| 列 | 值 | 依据 |
|---|---|---|
| `id` | 583（INTEGER PRIMARY KEY 自动分配） | 库自增 |
| `ts` | `2026-11-14T13:36:08` | 登记时点（NOT NULL 无默认，按既有行「登记时点 ISO 时间戳」同构补齐） |
| `code` | `sh.600006` | 派单 / 架构授权标的 |
| `trade_date` | `2025-07-17` | Q7 报告 §2.6：该票 2025-07-17 有 0.05 元分红事件 |
| `issue_type` | `adjfactor_backfill` | 与既有 580 行 adjfactor_backfill 行**同构**（架构授权「字段与既有行同构」） |
| `detail` | `COMPUTABILITY:dividend_event_missed_in_backfill@2025-07-17` | Q7 报告 §2.6/§六-4：AD-016 保留 18 票回填未计入该分红事件 → 库内因子至今漏算；detail 沿用既有行 `前缀:描述@日期` 结构 |
| `resolved` | `0` | 漏算缺陷未解决（同构，既有 adjfactor_backfill 行均 0） |
| `level_tag` | `advice` | 同构 + 三标记不变（派单 §四） |

**不伪造声明**：所有字段值均可追溯到 Q7 复核报告与既有行同构约定，无凭空填值。

---

## 二、DS-DE-008 六步执行

| 步 | 内容 | 结果 |
|---|---|---|
| ① 备份 | `data/backup_de047/fusiontrader_before_de047_20261114_133534.db`（3.42 GB） | ✅ 可回滚 |
| ② 副本验证 | `replica_verify_de047.db` 跑同一 INSERT：`before=580 after=581（+1）` | ✅ 全过 |
| ③ 主库写入 | 主库 INSERT（`rowcount` 补登 1 行），补登前 dup 检查确认 `sh.600006` 不存在（防重复） | ✅ |
| ④ 前后指纹 | `data/de047/fingerprint_before.json` / `fingerprint_after.json`（全表 rows + quality_ledger 内容 md5） | ✅ |
| ⑤ 差异核对 | `data/de047/diff.json`：`changed=['quality_ledger']`、`580→581` | ✅ **PASS 仅 1 表变** |
| ⑥ 新锚点 | `data/fingerprint_after_de047.json`（as_of **2026-11-14T13:36:11**，28 表） | ✅ |

- **V-零污染**：diff 证明其余 27 表 rows 前后全等，仅 `quality_ledger` 一表 +1 行。
- **V-补登行存在**：`SELECT * FROM quality_ledger WHERE code='sh.600006'` → id=583 全字段在库。
- **V-幂等**：脚本启动即 dup 检查（code+trade_date），重跑跳过 INSERT。

---

## 三、执行中的两个脚本缺陷（已修，如实留痕）

首跑 INSERT 失败（**主库零污染**，被 NOT NULL 约束回滚）：
1. **列名/值数量错位**：占位符按全列生成、值按排除 id 生成 → `8 values for 7 columns`；
2. **漏 NOT NULL 的 `ts` 字段**：`NEW_ROW` 未含 `ts` → `NOT NULL constraint failed: quality_ledger.ts`。

**修**：抽 `_build_insert()` 统一按 PRAGMA 实测列构造，自动补齐 NOT NULL 无默认的 `ts`（=登记时点）。**修后重跑六步全过**。首跑误生成的伪锚点已删除、陈旧备份已清理，避免与现行锚点混淆。

---

## 四、边界声明（零越权）

- **只碰 `quality_ledger` 一表一行**：diff 证明其余 27 表零变化；未碰 `stock_st_period`/`stock_daily`/`trade_calendar`/`market_cap`；
- **不重开 Q7 复核**：Q7 复核已永久结案，本单仅执行架构授权的补登动作（派单 §四）；
- **写库走 DS-DE-008 六步**，不简化不跳步；
- **三标记不变**：补登行 `level_tag=advice`，未触碰 `admission`/`validation` 相关；
- **独立复核由测试/质量独立会话产出**，本交付不自兼、不自产复核报告（R11/`SL-050`）；
- 不判 gate、不进阶段 3、不触样本外。

---

## 五、验收对照

| # | 派单验收项 | 实测 | 判定 |
|---|---|---|---|
| 1 | 补登行 | `sh.600006` id=583 在库，字段与既有行同构 | ✅ |
| 2 | 写库安全 | 六步全执行、前后指纹、新锚点落盘 | ✅ |
| 3 | 零污染 | 仅 `quality_ledger` 一表变化（diff PASS） | ✅ |
| 4 | 独立复核 | 待测试/质量独立会话出报告（本交付不自产） | ⏳ 待独立复核 |
| 5 | 不重开 Q7 | 仅执行授权补登，未重开 Q7 复核流程 | ✅ |

---

## 六、证据清单

| 文件 | 内容 |
|---|---|
| `data/backup_de047/fusiontrader_before_de047_20261114_133534.db` | 可回滚完整备份（3.42 GB） |
| `data/backup_de047/replica_verify_de047.db` | 副本验证库（580→581） |
| `data/de047/fingerprint_before.json` / `fingerprint_after.json` | 前后指纹 |
| `data/de047/diff.json` | 差异核对（changed=1） |
| `data/fingerprint_after_de047.json` | **新锚点**（as_of 13:36:11，28 表） |
| `scripts/de047_load.py` | 六步脚本（分阶段、幂等、dup 检查） |

---

## 七、锚点失效声明与提醒

- 按 `AR-002`，**旧锚点 `data/fingerprint_after_de008_v4.json` 自本锚点（13:36:11）起失效**，引用须带基准时点。现行唯一指纹锚点 = `data/fingerprint_after_de047.json`。
- Q7 缺陷（索引 #7）经本补登后**事实层面已闭合**，但**闭环回写索引 #7 与台账由 PM 在独立复核通过后执行**（本交付不改索引）。
- 独立复核建议重点：补登行字段同构性、detail 值与 Q7 报告 §2.6 一致、零污染（diff 仅 1 表）、幂等（重跑不重复）。

---

*本单交付后：PM 核验 + 附随独立复核（测试/质量）→ Q7 缺陷闭环回写索引 #7。*
