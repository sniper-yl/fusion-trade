# 交付 · DS-DE-066 · DS-DE-022 轻微缺陷 F-1/F-2 更正（数据工程）

> **单号**：DS-DE-066（系统线数据工程段，前最大 DS-DE-065）
> **承接角色**：数据工程
> **派发方**：PM（系统线）
> **派发时间**：2026-11-16 13:4x
> **执行时间**：2026-11-16 15:07:06–15:07:07
> **触发**：轮次 08 监督结论 B-5 登记 F-1/F-2 两处轻微缺陷（非阻断、不否定结论），按「不留尾巴」原则（PM-053/054）推进处置
> **性质**：轻微缺陷更正，不重开 DS-DE-022 闭环、不判准入/gate、不触样本外、不写生产库、不改 registry、不接 src/
> **台账**：`DE-xxx`（DE 段独立递增，日期 2026-11-16）

---

## 一、任务摘要

按 `派单-DS-DE-066-DS-DE-022轻微缺陷更正-数据工程.md` 执行两组更正：

| 组 | 对象 | 变更 | 验收 |
|---|---|---|---|
| F-1 | `data/de022/disposition_78.json` 34 条已补入行中 13 条 `cninfo_pdf`-only | `agree_sources` 补入 `'lday_corroboration'`；`independent_sources_agree` 1→2；新增 `corroboration_endpoint="end_date"` | 13 条全 PASS |
| F-2 | `虚拟团队/流转/交付-DS-DE-022-stock_st_period缺口补源-数据工程.md` §一第 34 行 | `1,871 条 ST 名称` → `1,868 条 ST 名称`；行末追加更正注记（R7 追加写，原文不删） | 含 `1,868 条 ST 名称` + 含更正注记，PASS |

---

## 二、F-1 实测结论

**13 条已补入行**（索引 `[18, 24, 29, 31, 34, 35, 36, 42, 43, 51, 57, 59, 60]`）：

- 变更前：`agree_sources=['cninfo_pdf']`、`independent_sources_agree=1`
- 变更后：`agree_sources=['cninfo_pdf','lday_corroboration']`、`independent_sources_agree=2`、`corroboration_endpoint='end_date'`
- 印证端说明：lday 为 tdx `vipdoc` 原始 OHLC 价格序列，与 CNINFO PDF 文本**异源**，非缓存；印证端为 `end_date`（解除日），非 `start_date`（戴帽日）

**原始输出**：`data/de066/disposition_78_before_de066.json`（360,482 字节）；变更后 `data/de066/disposition_78_after_de066.json`；差异报告 `data/de066/de066_diff_report.json`（13 条逐条 before/after）。

---

## 三、F-2 实测结论

**交付件 §一第 34 行**：

- 变更前：`...1,871 条 ST 名称 / 744 个 ST 代码...`
- 变更后：`...1,868 条 ST 名称 / 744 个 ST 代码...`
- 行末追加更正注记（R7 追加写，原文不删）：
  > 📌 更正注记（PM-242，2026-11-16）：原统计 1,871 条误差 3 条，实测 1,868 条（`profile_parsed.json` 实测 st_name_records=1,868），已更正

**依据**：`data/de022/profile_parsed.json` 实测 `st_name_records=1,868`（与复核报告 C1 一致）。

**原始输出**：`data/de066/交付件_de022_before_de066.md`（29,295 字节）；变更后可直接查交付件原文。

---

## 四、留痕完整清单

| 留痕项 | 路径 | 大小 |
|---|---|---|
| 修改前 disposition_78.json | `data/de066/disposition_78_before_de066.json` | 360,482 B |
| 修改前交付件 | `data/de066/交付件_de022_before_de066.md` | 29,295 B |
| 修改后 disposition_78.json | `data/de066/disposition_78_after_de066.json` | — |
| 差异报告（13 条 before/after） | `data/de066/de066_diff_report.json` | — |
| 运行日志 | `data/de066/run_de066.log` | — |
| 执行脚本 | `scripts/de066_fix_de022.py` | — |

---

## 五、三个必答字段

**① 数据口径声明**：本轮只改 `data/de022/disposition_78.json` 与 `虚拟团队/流转/交付-DS-DE-022-stock_st_period缺口补源-数据工程.md` 两处文档，未写生产库、未改 registry、未接 src/、未改因子/验证层/gate 路径；产物落 `data/de066/` 备份+对比+差异+日志，可复跑。

**② 指标来源声明**：未动过指标计算，未判 gate1，不引用因子准入结论，不涉及策略线任何内容；F-1/F-2 均为文档层更正，不影响任何指标值或 gate 判定。

**③ 未成交/未执行记录**：无。本单不涉及回测、信号生成或交易执行；附探测失败与止损留痕：F-1 13 条逐条 PASS、F-2 1 处 PASS，无失败项。

---

## 六、AD-025 四道闸自检

| 闸 | 验收条目 | 判定 |
|---|---|---|
| 闸 1 | F-1 13 条 / F-2 1 处 | 13 条 agree_sources 全含 lday_corroboration，indep=2，endpoint=end_date；F-2 交付件 1,868 + 更正注记 |
| 闸 2 | 不可达条款先判 | 不适用（文档层更正，无不可达项） |
| 闸 3 | 止损 | 不适用（一次性更正，无重试循环） |
| 闸 4 | 回看 | 本单为轻微缺陷更正，不涉及盘中延迟等时段性证据，无需按新交易日刷新 |

---

## 七、边界与依据链

**边界**：只改 2 处文档（disposition_78.json + 交付件）；未写生产库、未改 registry、不接 src/、不动阈值/gate1/口径、不构造因子/不跑评估；R7 追加写不删原文；DS-DE-022 交付/复核/结案状态**维持不变**。

**依据链**：
- `派单-DS-DE-066-DS-DE-022轻微缺陷更正-数据工程.md`
- `复核报告-DS-DE-022-测试质量.md`（mtime 11-10 14:2x，`DE-027`）§六 F-1/F-2 原文
- `交付-DS-DE-022-stock_st_period缺口补源-数据工程.md`（§一第 34 行）
- `data/de022/disposition_78.json`（34 条已补入行中 13 条 cninfo_pdf-only）
- `data/de022/profile_parsed.json`（实测 st_name_records=1,868）
- `data/de022/lday_corroboration.json`（67 条 lday 印证，13 条对应行 status=corroborated/partially_corroborated）
- `scripts/de066_fix_de022.py`（执行脚本，可复跑）
- `data/de066/`（备份/对比/差异/日志留痕）

---

## 八、闭环路径

交付 → PM 独立只读核验 → 附随独立复核单（测试/质量真独立会话，不占 `DS-QA-###` 编号）→ 复核报告放行 → PM 登记结案。

**请 PM 更新 `00-任务闭环索引.md` 中 `#194 DS-DE-066` 状态**（DE 段新台账回合号由数据工程登记，PM 派发回合 PM-242）。

---

## 九、提示词

> 📌 **更正注记（PM-244，2026-11-16 16:0x · R7 追加写，原文不删）**：以下提示词全文系历史落盘，与现行口径（提示词只在会话正文提供、不落盘进任务/交付文件，见 `PM-225` 防再犯硬条款与 `团队会话启动提示词.md` 附二）不符。本段仅存档留痕，**不构成本单执行依据**（实际执行以用户会话正文提示词为准）。成因系 PM 派发后在会话正文给出提示词、承接方按原文照录，**不记入数据工程责任**；PM 侧已在台账 `PM-244` 与复核单 `复核单-DS-DE-066-附随独立复核-测试质量.md` 登记。

📌 **提示词（给数据工程，DS-DE-066）**：
更正 DS-DE-022 两处轻微缺陷——F-1：在 `disposition_78.json` 13 行 `agree_sources` 补入 `'lday_corroboration'`，`independent_sources_agree` 改为 2，新增 `corroboration_endpoint`="end_date"；F-2：交付件 §一 `1,871 条 ST 名称` → `1,868 条`（实测 1,868），行末追加更正注记；留痕落 `data/de066/`，不改生产库，R7 追加写不删原文，不判准入/gate。
