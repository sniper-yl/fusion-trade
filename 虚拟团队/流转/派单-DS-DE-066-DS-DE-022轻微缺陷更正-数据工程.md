# 派单 · DS-DE-066 · DS-DE-022 轻微缺陷 F-1/F-2 更正（数据工程）

> **单号**：DS-DE-066（系统线数据工程段，前最大 DS-DE-065，落盘前 `grep -c "DS-DE-066"`=0 未占用）
> **承接角色**：数据工程
> **派发方**：PM（系统线）
> **派发时间**：2026-11-16 13:4x
> **触发**：轮次08 监督结论 B-5 登记 F-1/F-2 两处轻微缺陷（非阻断、不否定结论），按「不留尾巴」原则（PM-053/054）推进处置。
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**（待数据工程执行交付）

---

## 一、背景与事实（复核报告原文）

DS-DE-022 复核报告（`复核报告-DS-DE-022-测试质量.md`，mtime 2026-11-10 14:2x，`DE-027`）§六 缺陷登记两项轻微缺陷（非阻断、不否定结论，标「可采信」）：

| 缺陷 | 现状 | 影响 | 建议（原文） |
|---|---|---|---|
| **F-1** | `agree_sources`/`independent_sources_agree` 对 13 条仅 `cninfo_pdf` 行记为单源（值 1），未把 lday 价格印证登记进结构化字段；印证端为 `end_date` 而非 `start_date` | 自动化读者会误判 13 行仅单源 | 补登 `agree_sources` 含 `'lday_corroboration'` 并注明印证端（`end_date`）；或于 `disposition_78.json` 增加 `corroboration_endpoint` 字段 |
| **F-2** | 交付件 §一称 profile ST 名称 1,871 条，`profile_parsed.json` 实测 `st_name_records=1,868`（差 3） | 不影响解析正确性（0 坏日期） | 交付文字与实测对齐 |

---

## 二、任务内容（两组）

### 任务 1 · F-1：补登 `agree_sources` 含 `lday_corroboration` + 标注 `end_date`

- **对象**：`data/de022/disposition_78.json`（78 条逐条结论表）中 `agree_sources` / `independent_sources_agree` 字段
- **范围**：13 条 `agree_sources=['cninfo_pdf']` 的行（见复核报告 §六 F-1），需在 `agree_sources` 中补入 `'lday_corroboration'`，并在新增字段 `corroboration_endpoint` 标记印证端为 `end_date`（lday 印证的是解除日，非戴帽日）
- **不动**：21 条双源行（已含 `szse_change`/`tdx_profile`）、其余字段
- **留痕**：`data/de066/` 目录——修改前备份、修改前后 JSON 对比、差异报告、运行日志
- **验收**：13 行 `agree_sources` 均含 `'lday_corroboration'`、`independent_sources_agree`=2、`corroboration_endpoint`="end_date"；原文件备份留存 `data/de066/`。

### 任务 2 · F-2：修正交付件 §一 ST 名称统计 1,871 → 1,868

- **对象**：`交付-DS-DE-022-stock_st_period缺口补源-数据工程.md` 交付件文件
- **变更**：§一第 34 行（渠道链实测表格）中 `1,871 条 ST 名称` → `1,868 条 ST 名称`（与 `profile_parsed.json` 实测 `st_name_records=1,868` 对齐）
- **留痕**：R7 追加写，原文不删，行末追加更正注记：`> 📌 更正注记（PM-242，2026-11-16）：原统计 1,871 条误差 3 条，实测 1,868 条（`profile_parsed.json` 实测），已更正`
- **验收**：交付件 §一表格显示 `1,868 条 ST 名称`，行末有更正注记。

---

## 三、验收标准（5 项）

1. `disposition_78.json` 中 13 行 `agree_sources` 均含 `'lday_corroboration'`、`independent_sources_agree`=2、`corroboration_endpoint`="end_date"；
2. 交付件 §一渠道链表格显示 `1,868 条 ST 名称`，行末有更正注记；
3. 两处留痕完整：`data/de066/` 备份/对比/差异/日志；
4. 全程零越界：不改生产库、不改 registry、不判准入/gate、不触样本外；
5. R7 追加写原则：原文不删、仅追加注记/字段。

---

## 四、边界与红线

- **不改生产库数据**，不改 `data_source_registry`，不改 `src/` / `web/`，不改因子/验证层/gate 路径；
- **不判准入终判/不判 gate/不触样本外**——轻微缺陷更正不重开 DS-DE-022 闭环；
- **不构造因子/不跑评估**；
- R7 追加写：原文不删、仅追加注记/字段；
- DS-DE-022 交付/复核/结案状态**维持不变**，本单仅更正轻微缺陷。

---

## 五、闭环路径

交付 → PM 独立只读核验 → 附随独立复核单（测试/质量真独立会话，**不占 `DS-QA-###` 编号**）→ 复核报告放行 → PM 登记结案（报告未到账前不结案）。

---

## 六、编号与记账

- 派单号 DS-DE-066（系统线数据工程段，前最大 DS-DE-065）
- 台账回合：数据工程执行后登记 DE 段新回合；PM 派发回合 PM-242
- 索引行：#194（前最大 #193）

---

## 七、提示词

📌 **提示词（给数据工程，DS-DE-066）**：
更正 DS-DE-022 两处轻微缺陷——F-1：在 `disposition_78.json` 13 行 `agree_sources` 补入 `'lday_corroboration'`，`independent_sources_agree` 改为 2，新增 `corroboration_endpoint`="end_date"；F-2：交付件 §一 `1,871 条 ST 名称` → `1,868 条`（实测 1,868），行末追加更正注记；留痕落 `data/de066/`，不改生产库，R7 追加写不删原文，不判准入/gate。