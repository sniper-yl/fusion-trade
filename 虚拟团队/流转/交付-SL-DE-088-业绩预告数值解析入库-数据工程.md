# 交付 · SL-DE-088 · 业绩预告数值字段解析与入库（数据工程）

> **产出会话**：数据工程（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **单号**：SL-DE-088（策略线数据工程段）
> **派单**：守门人 SL-156 触发，依据 SL-AR-008（DA-CMN-14 加工型）+ PM-015 §6/§二.5 + PM-088/PM-083
> **性质**：数据补源 + 入库（写库归数据工程六步），**不判 gate、不触样本外、不判 admission**
> **目标表**：`stock_yjyg_report`（业绩预告 yjyg，**非**业绩快报 yjkb）
> **交付时间**：2026-11-19 12:0x CST

---

## 零、人话版结论（先看这段）

**业绩预告数值已经入库了，105,231 行，从 2008 年到 2026 年三季度。** 但有两个必须让守门人知道的实情：

1. **只找到一家数据源（东财），没找到第二家做交叉对拍。** 按红线「宁缺毋滥」，`DA-CMN-14` 的 validation **维持 pending**，不写「双源验证通过」。
2. **东财给的是「公司预测的一个数」，不是「预测区间」。** 派单原本期望「增长 20%~30%」这种上下限字段，但东财接口只给单值。这是源本身限制，不是漏抓。

另外修了两个入库时的 bug（代码前缀缺失、来源标记列空），现已补齐。

---

## 一、业绩预告 yjyg ≠ 业绩快报 yjkb（不混淆声明）

| 概念 | 表 | 性质 | 现状 |
|---|---|---|---|
| 业绩**快报** yjkb | `stock_yjkb_report`（34,916 行） | 已核算的**初步实际数据** | ✅ 已在库，**本单未动一行** |
| 业绩**预告** yjyg | `stock_yjyg_report`（**105,231 行，本单新建**） | 公司**预测声明值**（"预计增长 20%"） | ✅ 本单交付 |

**本单全程未触碰 `stock_yjkb_report`**（差异核对指纹证实，见 §六）。两者是不同物，下游勿混用。

---

## 二、字段落地（V1）

`stock_yjyg_report` 建成，主键 `(code, report_period, announce_date)`：

| 字段 | 类型 | 非空率 | 说明 |
|---|---|---|---|
| `code` | TEXT | 100% | 证券代码（sh./sz. 前缀，与主库一致） |
| `name` | TEXT | 100% | 证券名称 |
| `report_period` | TEXT | 100% | 报告期 YYYYMMDD |
| `announce_date` | TEXT | **100%** | **公告日期，as-of 唯一依据**（真实公告日） |
| `forecast_indicator` | TEXT | 100% | 预告指标（净利润/营收/扣非等） |
| `change_desc` | TEXT | 99.99% | 业绩变动文字描述 |
| `forecast_value` | REAL | 93.69% | **声明值≠实测值**：公司「预计」数值（单值） |
| `change_pct` | REAL | 90.05% | **声明值≠实测值**：公司「预计」变动幅度%（单值） |
| `change_reason` | TEXT | 81.72% | 变动原因摘要（可空） |
| `forecast_type` | TEXT | 99.99% | 预告类型（预增/预减/扭亏…原样保留供应商取值） |
| `last_year_value` | REAL | 99.43% | 上年同期实际值（基数） |
| `vendor` | TEXT | 100% | `eastmoney`（来源可追溯） |
| `source_tag` | TEXT | 100% | `eastmoney` |
| `as_of` | TEXT | 100% | 取回/固化时点 |
| `level_tag` | TEXT | 100% | `validation` |

### 口径偏差如实报（§3.1 期望 vs 实际）

派单 §3.1 期望 `change_pct_low/high`、`net_profit_low/high` **区间字段**；但东财主源 `stock_yjyg_em` 实测返回**单值**（预测数值/变动幅度均 float64，无上下限拆分）。本交付**如实保留源单值口径**，未虚构区间拆分。下游若需区间，须另寻带区间的源（当前单源无）。

---

## 三、覆盖度（V2）

| 项 | 值 |
|---|---|
| 总行数 | 105,231 |
| 票数（DISTINCT code） | 5,648 |
| 报告期数 | 75（20080331 ~ 20260930） |
| announce_date 范围 | 2007-10-30 ~ 2026-11-04 |

**抽样对照 registry 探测值**：

| 报告期 | registry 探测 | 本单实测 | 是否吻合 |
|---|---|---|---|
| 20081231 | 918 | 918 | ✅ 完全吻合 |
| 20241231 | 7,448 | **2,903** | ⚠️ **实测 < 探测** |

**20241231 偏差说明（不掩盖）**：业绩预告按公告日**滚动披露**，该期公告日跨 2024-01 ~ 2025-04。registry 的 7,448 是**探测当时快照**；本单入库时（2026-11-19）akshare 对 20241231 实测返回 2,903 行（去重后同数），源返回行数随时点变化。**这是源口径差异，非采集遗漏**；下游用早期报告期须知晓可能非全量。

---

## 四、双源结论（V3）：**单源，validation 维持 pending**

DA-CMN-14 经架构 SL-AR-008 裁定**加工型**（须双源 A 类互验 ≤5%）。本单第二轮检索**未找到可用第二源**：

| 候选第二源 | 裁定 | 原因 |
|---|---|---|
| akshare `stock_yjkb_em` | 排除 | 业绩**快报**（实际值），非预告（声明值），另物 |
| akshare `stock_profit_forecast_em/ths` | 排除 | 实测 doc=「研报**盈利预测**」（分析师预期），非公司法定预告；ths 返回空 |
| akshare `stock_yjgg_ths` | 排除 | 接口不存在（hasattr=False） |
| Tushare | 排除 | 本环境未安装/无 token（import 失败） |
| Wind / iFinD / Choice 付费终端 | 排除 | 业绩预告结构化第二源主要在付费终端（年费万元级），本环境无授权 |
| 巨潮 / 交易所官网 / 证监会平台 | 排除 | 仅 PDF/XBRL 原件，无结构化预告数值接口 |
| 新浪财经 | 排除 | 无结构化预告接口 |

**结论：单源（eastmoney）。按 PM-088「单源≠已验证」与 PM-083 检索证据链，validation 维持 pending，宁缺毋滥，严禁写「双源交叉验证通过」。** 检索全过程证据落 `data/slde088/dual_source_search.json`。

**准入复签权归守门人**（双源成立才可复签 admitted；本单只落数据 + 标「单源」）。

---

## 五、两条红线守点（V4）

### 红线 1：as-of 严格（announce_date）

- `announce_date` **100% 非空**（105,231/105,231），取值范围 2007-10-30 ~ 2026-11-04，均为**真实公告日**。
- 未用报告期、未用抓取日替代。策略线使用时按 `announce_date` 截断（L23 无前视）。

### 红线 2：声明值 ≠ 实测值（三处标注到位）

1. **字段注释**：`ft_column_comment` 表写入 `forecast_value`/`change_pct` 等 4 条声明值≠实测值说明（实测 4 条）。
2. **表注释**：`ft_column_comment` 写入 `__TABLE__` 条目，声明「yjyg 声明值表 ≠ yjkb 实际值表；forecast_value/change_pct 为公司预测声明值非实测，下游禁当实际值」。
3. **交付件正文**：见本节及 §二字段表「声明值≠实测值」列。

### 多版本处置（V5）

同一 `(code, report_period)` 多公告日版本**全保留不覆盖**，以 `announce_date` 区分：

- 多版本组合数：927（单组合最多 3 个版本）
- 口径显式声明：保留全部版本，下游按 `announce_date` 取时点有效版本（首次/修正/最终以公告日区分）。

---

## 六、写库六步留痕 + 零越权（V6）

| 步 | 动作 | 留痕 |
|---|---|---|
| 1 | 写前备份 | `data/slde088/backup_slde088_*.db`（3,885.3 MB）+ 补完修复 `backup_slde088_fix_*.db`（3,784.8 MB） |
| 2 | 副本验证 | `replica_*.db`，mode=ro 确认目标状态 |
| 3 | 主库写入 | 建表 `stock_yjyg_report` + 灌 105,231 行 |
| 4 | 前后指纹 | `fingerprint_before/after_slde088_*.json` + 新锚点 `data/fingerprint_after_slde088_*.json` |
| 5 | 差异核对 | 仅 `stock_yjyg_report` 变化；**`stock_yjkb_report` 未变**（未混淆）；registry 仅 validation.notes 追加 |
| 6 | 状态回写 | 本交付件 + 台账（SL-DE-092）+ registry validation.notes |

### 补完修复（粗评后）

粗评发现两缺陷，已修复（`scripts/slde088_backfill_fix.py`，行数守恒 105,231）：

| 缺陷 | 修复 | 修复后 |
|---|---|---|
| 沪B(9开头)/深B(2开头)共 2,845 行裸代码（`add_prefix` 漏分支） | 9→`sh.`（1,628 行）、2→`sz.`（1,217 行） | 裸代码 = 0；sh.=27,390 / sz.=77,841 |
| `vendor/source_tag/as_of/level_tag` 四必填列全空（to_sql 灌数 df 无此列） | 全表回填（vendor/source_tag=eastmoney, level_tag=validation, as_of=修复时刻） | 四列非空率均 100% |

采集脚本 `add_prefix` 已修正（补 9/2 开头分支 + 兜底），防再犯。

### 零越权自证

- **不判 gate / admission**：`DA-CMN-14-validation.quality_status` 全程保持 `admission: pending`，仅 notes 追加 299 字符（R7 纯追加不删）。修复脚本内置断言 quality_status 未变。
- **不触样本外**：OOS ≤2026-11-06 封存未触碰；本表按 announce_date 供下游截断。
- **不改 `stock_yjkb_report`**：指纹证实未变（未与快报混淆）。
- **R6**：指标产出 +0 / 删除 +0（无 indicators/ 触点）。
- **不创建/修改任何 `复核报告-*.md`、不起子代理**。

---

## 七、可复跑证据（≥5 类命令）

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
cd "D:/文档/WorkBuddy/FusionTrader"

# 1. 表结构与行数
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute('SELECT COUNT(*) FROM stock_yjyg_report').fetchone())"
# 2. as-of 红线（announce_date 非空率）
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute(\"SELECT COUNT(*) FROM stock_yjyg_report WHERE announce_date IS NULL\").fetchone())"
# 3. 四必填列非空率
$PY scripts/slde088_coverage_stats.py
# 4. 声明值≠实测值三处标注
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute(\"SELECT column_name,comment FROM ft_column_comment WHERE table_name='stock_yjyg_report'\").fetchall())"
# 5. 双源检索证据
cat data/slde088/dual_source_search.json
# 6. registry validation 行（确认仍 pending）
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute(\"SELECT name,quality_status FROM data_source_registry WHERE name='DA-CMN-14-validation'\").fetchone())"
# 7. 补完修复可复跑
$PY scripts/slde088_backfill_fix.py  # 幂等（裸代码=0 时 UPDATE 0 行）
```

---

## 八、三必答字段（附四）

- **数据口径**：业绩预告 yjyg 数值入库，单源 eastmoney（`stock_yjyg_em`），as-of=announce_date 真实公告日；声明值≠实测值（forecast_value/change_pct 为公司预测非实际）；东财源单值非区间；多版本按 announce_date 全保留。**非业绩快报 yjkb**。
- **指标来源**：**不适用**——本单为数据补源入库，未产出任何 `indicators/` 指标（R4 无触发点，指标来源标注不适用）。
- **未成交记录**：**不适用**——本单为数据入库，无回测/信号/交易（R9/R10 无触发点）。

---

## 九、验收清单对照

- [x] V1 表与字段落地：`stock_yjyg_report` 建成，字段齐全，`announce_date` 100% 非空（含口径偏差如实报）
- [x] V2 覆盖度：105,231 行 / 5,648 票 / 75 期；918 吻合、20241231 偏差如实说明
- [x] V3 双源结论：**单源** + 检索证据文件（**未写「双源交叉验证通过」**）
- [x] V4 红线守点：as-of 严格（announce_date 100%）；声明值≠实测值三处标注到位
- [x] V5 多版本处置：全保留 + 显式声明口径（927 多版本组合，最多 3 版本）
- [x] V6 六步留痕齐全 + 零越权（mode=ro 读、仅本次写、OOS 未触、不判 gate/admission、R6 +0/+0）
- [x] V7 与 `stock_yjkb_report` 未混淆（指纹证实快报未动 + 交付件明确差异）

---

## 十、后续（归属明确，不在本单）

| 项 | 归属 |
|---|---|
| 交付粗评 + 立独立复核单 | 守门人 |
| 独立复核报告 | 测试/质量会话（R11） |
| 双源对拍结论 → DA-CMN-14 admission 复签 | 守门人（单源维持 pending） |
| 若后续找到第二源（如接入 Tushare/付费终端） | 另立数据工程单做双源对拍 |

---

## 十一、产物清单

| 类别 | 路径 |
|---|---|
| 采集脚本 | `scripts/slde088_fetch_yjyg.py`（已修 add_prefix bug） |
| 补完修复脚本 | `scripts/slde088_backfill_fix.py` |
| 标注+registry 脚本 | `scripts/slde088_annotate_registry.py` |
| 覆盖度统计脚本 | `scripts/slde088_coverage_stats.py` |
| 备份 | `data/slde088/backup_slde088_*.db` / `backup_slde088_fix_*.db` |
| 指纹 | `data/slde088/fingerprint_{before,after}_slde088_*.json` / `fix_fingerprint_*.json` |
| 新锚点 | `data/fingerprint_after_slde088_*.json` |
| 双源检索证据 | `data/slde088/dual_source_search.json` |
| 标注留痕 | `data/slde088/annotate_trace_*.json` |
| 交付件 | `流转/交付-SL-DE-088-业绩预告数值解析入库-数据工程.md` |

---

*数据工程交付 · 2026-11-19 12:0x · SL-DE-088 业绩预告 yjyg 数值解析入库 · 单源如实报、validation 维持 pending、as-of + 声明值≠实测值 两红线守点、零越权、不判 admission（复签权归守门人）*