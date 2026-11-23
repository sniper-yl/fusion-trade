# 交付 · SL-DE-109 · DA-CMN-14 业绩预告单源复签落库（数据工程）

> **线别**：策略线（dual 数据的策略线那一半）
> **性质**：按守门人 SL-195 裁定落库（admission pending → admitted，业界公告型单源口径复签）
> **承接角色**：数据工程（独立执行会话，非子代理）
> **执行时间**：2026-11-20 14:09~14:11
> **裁定依据**：`裁定-SL-195` §四（改动内容）/ §三（准入 8 问全过）/ §五（越权边界 + 闸 4 回看）

---

## 一、改动范围（仅 DA-CMN-14 相关，零越权）

两处落库改动，**仅触及 DA-CMN-14 策略线 validation + 顶层条目**：

| # | 对象 | 改动 |
|---|---|---|
| A | 资产台账 JSON `data/底座-数据资产台账.json` index 52（DA-CMN-14 顶层条目） | status / health / admission / ruling / last_verified / anchor.note 共 6 字段 |
| B | registry（生产库 `data_source_registry` **元数据表**）`DA-CMN-14-validation` 行 | quality_status `admission: pending → admitted`；notes 追加 SL-195 复签记录 |

> **registry 落点澄清**：任务提到的"registry 的 DA-CMN-14-validation 行"实际落点是生产库 SQLite 的 `data_source_registry` **元数据/登记表**（非业务数据表，非 JSON 文件）。本单改的是该表 validation 行，属任务要求范围；**未写任何业务表**（stock_daily / daily_market_cap / universe_snapshot 等业务表零改动）。

---

## 二、改前改后 diff

### A · 资产台账 JSON（index 52，字节级 unified diff）

```diff
--- 改前（备份）
+++ 改后
@@ DA-CMN-14 条目 @@
    "line_ownership": "dual",
-   "status": "pending",
+   "status": "active",
    "source": "akshare/东财",
     "kind": "registry",
-    "note": "registry: DA-CMN-14-validation=admission: pending(单源,待第二数值源)、DA-CMN-14-exhibit=system_only;DS-DE-075 实登 8 行"
+    "note": "registry: DA-CMN-14-validation=admission: admitted(SL-195按业界公告型单源口径复签,2026-11-20)、DA-CMN-14-exhibit=system_only;DS-DE-075 实登 8 行"
-   "last_verified": "2026-11-18",
+   "last_verified": "2026-11-20",
-   "health": "pending",
-   "admission": "pending",
-   "ruling": "SL-115/PM-287/SL-125(维持 pending);补登于 SL-140"
+   "health": "ok",
+   "admission": "admitted",
+   "ruling": "SL-115/PM-287/SL-125(维持 pending);补登于 SL-140; SL-195按业界公告型单源口径复签(原SL-184/PM-083双源互验口径作废,自创过严纠偏)"
```

**变化条目索引：仅 `[52]`**（脚本自动比对 assets 全 59 条，其余 58 条 + meta 字节零改动）。字节级保真：原文件 indent=1 + CRLF 行尾，写回严格匹配（round-trip 验证字节一致），故"其余条目零改动"在字节层面成立。

### B · registry validation 行

| 字段 | 改前 | 改后 |
|---|---|---|
| quality_status | `admission: pending` | `admission: admitted` |
| notes 长度 | 562 字符 | 1050 字符（追加 488 字符 SL-195 复签记录） |

**notes 追加内容要点**（末尾片段，如实标注、不写禁写字样）：
> …归类加工型A类(须双源互验)→公告型原始披露(单源),对齐业界…策略线 validation admission pending→admitted(准入8问全过)…质量保证替代双源=①披露分级type标签②防未来函数(announce_date≤as_of, forward=0)③巨潮抽检(命中率22.22%,作定期一致性校验非admitted前置)。**如实标注: 单源+业界公告型口径+巨潮抽检, 非双源交叉验证(PM-088: 单源≠已验证)**。原SL-184/PM-083双源互验口径作废(自创过严纠偏)。系统线exhibit行不在本单范围(归PM+架构另单)。

---

## 三、留痕

| 项 | 路径 / 值 |
|---|---|
| 资产台账备份 | `data/slde109/资产台账_backup_slde109_20261120_140847.json` |
| 备份 md5（=改前） | `5a76534b16a40aabf165bfbc3c23247e` |
| 改后 md5 | `ca456fdb64073b54527c708cd35e5d39` |
| diff 留痕 JSON | `data/slde109/diff_slde109_20261120_141143.json` |
| 落库脚本 | `scripts/slde109_dacmn14_readmit.py`（dry-run → apply，含改动范围断言 + 禁写字样校验 + exhibit 零改动断言） |

---

## 四、禁写字样校验（PM-088）

脚本内置断言：`RULING_NEW` 与 `NOTES_APPEND` **均不含「双源交叉验证通过」字样**。如实写"单源 + 业界公告型口径 + 巨潮抽检"，明确标注"单源≠已验证"。校验通过 ✅。

---

## 五、零越权 / 边界声明

- **仅改 DA-CMN-14 相关**：资产台账仅 index 52 六字段 + registry 仅 validation 行；**其余 58 个资产条目字节零改动**。
- **未动系统线 exhibit 行**：`DA-CMN-14-exhibit`（系统线展示行）`quality_status=admission: system_only`、notes 434 字符**改前后完全一致**，脚本断言校验通过。系统线 exhibit 归 PM+架构另单，本单零涉及。
- **未写生产库业务表**：仅改 `data_source_registry` 元数据表 validation 行 + 资产台账 JSON；stock_daily / daily_market_cap / universe_snapshot / stock_yjyg_report 等业务表零改动。
- **不改 src/**：未触任何因子/指标模块（本单只改元数据登记）。
- **不判 gate**：未涉策略线 gate1 判定。
- **未触 OOS**：未涉样本外验证。
- **不升 admission（越权红线）**：本单的 admission 变更**系执行守门人 SL-195 既有裁定**（裁定权归守门人，已裁 pending→admitted），数据工程仅照裁落库，非自行升 admission。
- **不起子代理**：全程单会话。
- **不创建/修改 `复核报告-*.md`**（R11）：无。

---

## 六、闸 4 回看登记（SL-195 §5.2 要求，转交守门人）

本裁定系放宽自创过严口径、对齐业界，须登记**每 10 回合对照**三问：
1. 业绩预告改单源后，是否出现因单源错误导致因子/选股失真？
2. 业界是否出现更高覆盖率免费第二源，可重新升级为双源互验？
3. 披露分级 type 标签是否落实（防预告/快报/正式混用）？

> 此登记属守门人职责，本单仅转交提示，未代为登记。

---

## 七、依据链

- `裁定-SL-195`（守门人裁定：归类公告型单源 + validation 复签 admitted + 8 问全过 + 巨潮降抽检 + 闸 4 回看）；
- `data/底座-数据资产台账.json` DA-CMN-14 条目（DATA-050，index 52）；
- 生产库 `data_source_registry` DA-CMN-14-validation / -exhibit 两行（改前实测）；
- 台账 SL-195（裁定缘由：业界检索证据 E1~E4 + 准入 8 问全过）；
- `01-红线与约束.md` R2 / R6 / R11；PM-088（禁写「双源交叉验证通过」）；
- 留痕：`data/slde109/`（备份 + diff JSON）；`scripts/slde109_dacmn14_readmit.py`。