# 复核单 · `DS-DE-019` 附随独立复核（测试/质量，2026-11-10）

> **性质**：附随已编号 `DS-DE-019` 的独立复核 → **不占 `DS-QA-###` 编号**（`系统线任务派单编号规则.md` §五第 4 条 + §四判别表）。
> **派发**：PM（`PM-047`，2026-11-10 10:5x）｜**承接**：测试/质量｜**复核对象**：`流转/交付-DS-DE-019-stock_st_period建表与灌库-数据工程.md`（mtime **10:48:22**）+ 台账 `## 回合 DE-021`。
> **派单 mtime**：10:14:56（`派单-DS-DE-019-stock_st_period建表与灌库-数据工程.md`）→ 交付 mtime 晚于派单，**R11 时序成立**。
> **自述状态（待你独立验证，不得直接采信）**：S1~S5 全执行、已入库 `admission: system_only`、1,295 区间 / 773 票、七值外 0 行、`source_tag` 空 0、193 GAP 断点、229 无起点、127 未覆盖措辞、三标记齐全。
> **纪律**：只报不改；独立复跑**不采信自述**；生产库只读（`mode=ro` + `PRAGMA query_only=1`）；不写库、不改码、不改交付原文、不代签、不判放行；不占 `DS-QA-###` 号，台账回执按 QA 段正文最大 +1 自取。

---

## 一、复核范围（A/B/C/D 四组）

### A 组 · 交付物与落盘核验（4 项）

| # | 核验项 | 方法 |
|---|---|---|
| A1 | 交付文件存在且 mtime 晚于派单 | `ls -la` 比对派单 10:14:56 < 交付 mtime |
| A2 | 台账回合 `DE-021` 当回合落盘 | `grep -c "^## 回合 DE-021"` 须 = 1；且编号未撞号（DE 段正文最大 `DE-020` → +1） |
| A3 | 新增脚本 4 个在位 | `scripts/fetch_cninfo_st.py` / `create_stock_st_period_table.py` / `build_stock_st_period.py` / `validate_st_period_sources.py` 逐个 `ls -la` + 抽查 import 是否可跑（不必全量重跑取数） |
| A4 | 可复跑命令可执行性 | 至少 `create_stock_st_period_table.py --check` 在副本上可跑通；`build_stock_st_period.py --dry-run` 输出合理 |

### B 组 · 数据事实独立复跑（6 项，**核心**）

| # | 核验项 | 期望值（自述） | 方法（只读） |
|---|---|---|---|
| B1 | 行数 / 票数 / 起止 / 未闭合 | 1,295 / 773 / 2010-02-08~2026-11-04 / 203 | `SELECT COUNT(*), COUNT(DISTINCT code), MIN(start_date), MAX(start_date), SUM(end_date IS NULL) FROM stock_st_period` |
| B2 | status 分布 | `*ST=900 / ST=395` | `GROUP BY status` |
| B3 | 枚举值域 | 七值外 **0 行** | `WHERE status NOT IN ('ST','*ST','SST','S*ST','PT','delisting','normal')` |
| B4 | `source_tag` 必填 | 空值 **0 行** | `WHERE source_tag IS NULL OR TRIM(source_tag)=''` |
| B5 | **前视防护（L23）** | `start_date == ann_date` 行数 = **0**；且抽查 ≥5 行验证 `start_date` 确为 `ann_date` 的下一交易日（对照 `trade_calendar`） | SQL + 逐行对照日历 |
| B6 | **必测样例 `*ST红阳`** | `sz.000525` 2024-12-17 公告 → 行 `start_date=2024-12-18`、`status='ST'`、`ann_date='2024-12-17'`、`basis='cninfo_announcement'`、`source_tag='cninfo_fulltext'`；动作 `delist=REVOKE_FULL / other=KEEP`；Q1 迁移 `*ST → ST` | SQL 查该行 + 对照 `data/cninfo_st/classification_log.json` 原始分类记录 |

### C 组 · 越权与零污染核验（5 项，**红线相关**）

| # | 核验项 | 期望 | 方法 |
|---|---|---|---|
| C1 | 生产库表数变化 | 23 → 24，**唯一新增 = `stock_st_period`**，无消失表 | 与 `data/fingerprint_before_de019.json` 逐表对比 |
| C2 | 逐表指纹零变化 | 除 `stock_st_period`（新增）+ `data_source_registry`（15→16 行，预期回写）外，**其余 22 表行数 + md5 全等** | 逐表 diff；特别核 `stock_st_history`（2,496,693 / `907817725bfddc58f4176494374e1296`）、`stock_daily`（14,196,628 / `6ee29237f8fa87b4a58ea43bb476fbab`）、`trade_calendar`（4,128） |
| C3 | `src/` / `web/` 零改动 | 10:14 后 `src/` 下无 `.py` 被改 | `find src -name "*.py" -newermt "2026-11-10 10:14:00"` 应为空 |
| C4 | 未写进验证层 | 无 `level_tag=validation`；未把本表写进因子/`st_at` 计算路径 | grep `src/factors/`、`src/indicators/`、`data_source_registry` 相关行 |
| C5 | 备份可回滚 | `data/backup_de019/fusiontrader_before_de019_20261110_102232.db` 存在且为**建表前**状态（表数 23、无 `stock_st_period`） | 只读打开备份，`sqlite_master` 核表数 |

### D 组 · 缺口登记真实性核验（5 项）

| # | 核验项 | 期望 | 方法 |
|---|---|---|---|
| D1 | 193 GAP 断点 | `continuity_report.json` 断点数 = 193；每条含 `code/prev_end/expected_next/next_start/explain` | 读 json 计数 + 抽 10 条核对库里是否真的存在该 GAP |
| D2 | 229 无起点 | `pending_queue.json` 中「无起点证据」条数 = 229 | 计数 |
| D3 | 127 未覆盖措辞 | 交付 §三 的未覆盖清单条数 = 127 | 交叉核 `classification_log.json` `UNMAPPED` 计数 |
| D4 | 814 `st_unknown` 代理 | 入库 **0 行** `st_unknown`（或 `unknown`）；814 条仅在待裁定队列 | SQL + json 双核 |
| D5 | **未谎报 / 未称已就绪** | 交付中**不得出现**「已就绪」「完整历史已补齐」「2010 起完整」等表述；须明写「不称已就绪」 | 文本 grep；并核 `DS-AR-009` D1 收口口径（写明卡点、不无限重试） |

---

## 二、必答四问（结论须唯一，逐条给依据）

1. **① 交付物与落盘是否成立**？（A1~A4：文件、回合、脚本、可复跑）
2. **② 数据事实是否与自述一致**？（B1~B6 逐项贴实测值；**特别核 B5 前视防护与 B6 必测样例**——这两项是策略线将来可用的前提）
3. **③ 是否零越权 / 零污染**？（C1~C5 逐项贴指纹与表数；**C2、C5 是写库安全红线**，须给原始输出）
4. **④ 总判定唯一答案**：`可采信` / `有条件采信（列条件）` / `不可采信（列缺陷）`。**不得给「基本可信」这类模糊表述。**

---

## 三、只报不改 · 处置约定

- 发现缺陷**只登记不修改**：不改交付原文、不改库、不改码、不改台账、不代签。
- 缺陷分两类，**必须分列**（`02-角色与分工.md`：功能缺陷与红线触碰不得混为一谈）：
  - **红线触碰**（R1 造数 / R5 口径 / R7 越权 / R11 时序 / L23 前视）：逐条列举证据，一旦成立即为**不可采信**；
  - **功能/登记缺陷**：编号 F-n，逐条给「现象 / 证据 / 影响 / 建议整改」。
- 时点一律以 **mtime** 为准（R11），不采信交付中的自述时间。
- 复核报告落 `流转/复核报告-DS-DE-019-测试质量.md`，mtime 须晚于本复核单。

---

## 四、边界（明确不做）

- 不判放行：你的结论是「采信 / 不采信」，**放行权在 PM 采信 + gate 归守门人**，策略线恢复权在用户。
- 不动缺口裁定：C-1 枚举冲突 / 193 断点 / 229 无起点 / 127 未覆盖措辞 / 79 非 A 股码 / `*ST红阳` 在先段 —— 这些**归架构补口径 + PM 裁定**，你只核「是否如实登记、登记数量是否属实」，**不代裁定、不自行发明第 15 项**。
- 不重跑 S2 全量取数（17 年 CNINFO），只核 `fetch_log.json` 与 `raw_<year>.json` 的完整性；如需抽验，抽 1~2 年即可。
- 不恢复策略线、不判 gate、不动阈值 / α。

---

**依据链**：`派单-DS-DE-019-stock_st_period建表与灌库-数据工程.md`、`交付-DS-DE-019-stock_st_period建表与灌库-数据工程.md`、`05-台账.md` `PM-043` / `PM-047` / `DE-021`、`交付-DS-AR-013` §五（唯一口径）、`交付-DS-AR-012`、`SL-009` §6.2/§6.4、`SL-010` A 块 `DA-CMN-11`、`01-红线与约束.md` L23/R1/R4/R5/R7/R11、AD-023/AD-025/AD-026、`data/fingerprint_before_de019.json` / `_after_create_` / `_after_de019.json`、`data/cninfo_st/*.json`、`scripts/db_fingerprint.py`。
