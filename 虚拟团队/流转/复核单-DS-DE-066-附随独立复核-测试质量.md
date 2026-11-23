# 附随独立复核单 · DS-DE-066 · DS-DE-022 轻微缺陷 F-1/F-2 更正（测试/质量）

> **派单**：`虚拟团队/流转/派单-DS-DE-066-DS-DE-022轻微缺陷更正-数据工程.md`（mtime 2026-11-16 14:31:17）
> **交付**：`虚拟团队/流转/交付-DS-DE-066-DS-DE-022轻微缺陷更正-数据工程.md`（mtime 2026-11-16 15:07:19）
> **编号**：**附随独立复核，不占 `DS-QA-###` 编号**
> **线别**：系统线（AD-026 双线并行，不挂策略线前置、不判 gate1）
> **复核角色**：测试/质量（真独立会话，不采信数据工程自述、不采信 PM 粗评）
> **📌 提示词见会话正文，本文件只留占位注记**

---

## 一、复核对象

DS-DE-022 复核报告 §六 登记的两处轻微缺陷（F-1/F-2，均非阻断）的更正执行结果。**不重开 DS-DE-022 闭环**，只核本次更正是否真实、口径是否正确、是否零越界。

| 组 | 交付自述 | 独立核验要点 |
|---|---|---|
| **F-1** | `data/de022/disposition_78.json` 13 条 `cninfo_pdf`-only 行：`agree_sources` 补 `'lday_corroboration'`、`independent_sources_agree` 1→2、新增 `corroboration_endpoint`="end_date" | 直读 JSON：13 条是否**都**改到位；是否**只改这 13 条**（其余 65 条不得变动）；`lday_corroboration.json` 中对应 13 条 status 是否确为 `corroborated`/`partially_corroborated`（印证成立，非编造） |
| **F-2** | 交付件 `交付-DS-DE-022-…md` §一第 34 行 `1,871` → `1,868`，行末追加更正注记 | 正文是否为 `1,868`；注记是否在文且为 R7 追加（原文上下文未被删除）；`data/de022/profile_parsed.json` 的 `st_name_records` 实测是否确为 **1,868**（原 1,871 系误记） |
| 留痕 | `data/de066/`：before/after JSON、diff_report、run log、before 交付件快照 | 五件是否在盘；`de066_diff_report.json` 的 13 条 before/after 是否与直读 JSON 一致 |
| 零越界 | 未写生产库、未改 registry、未接 src/、未动指标/gate | 生产库 mtime 应无 15:07 异动；registry 行数与 md5 未变；`src/` 无 15:0x 改动 |
| 边界 | DS-DE-022 已结案状态不重开 | 索引 #193 状态仍为「已结案」；本单只改文档层 |

## 二、PM 已做独立只读核验（供参考，复核方须独立复跑，不得照抄）

- **F-1 直查实**：`disposition_78.json` 共 78 条，其中 **13 条**含 `agree_sources` 内有 `'lday_corroboration'`，**13 条** `corroboration_endpoint="end_date"`，**13 条** `independent_sources_agree=2`，无不符项（`bad_indep=[]`）。抽样 `n=19 sh.600610`：`agree_sources=['cninfo_pdf','lday_corroboration']`、`indep=2`、`endpoint='end_date'`。
- **F-2 直查实**：交付件第 34 行正文已是 `1,868 条 ST 名称`；`1,871` 现存 **1 处**，位于第 35 行更正注记内（「原统计 1,871 条误差 3 条，实测 1,868 条」）——**属 R7 追加注记的正常引用，非正文残留**。请复核方独立确认此判读。
- **留痕**：`data/de066/` 5 件齐（before JSON 360,482B / after JSON 321,846B / diff_report 13 条 / run log / before 交付件 29,295B）。
- **零越界**：`data/fusiontrader.db` mtime 停在 11-15 13:55:30、`store_sys_margin.db` 停 11-15 15:48:34，**均无 11-16 15:07 异动**。
- **mtime 时序**：派单 14:31:17 < 脚本 15:06:54 < 留痕与成品 15:07:07 < 交付 15:07:19（R11 满足）。

**PM 发现的一处瑕疵（非数据工程责任，须复核方知悉并独立确认）**：交付件 §九 原将「提示词」全文落盘，违 `PM-225` 口径。PM 已在 §九 追加更正注记（R7，原文不删），说明该段落仅存档留痕、不构成执行依据，且**不记入数据工程责任**（成因系 PM 派单后承接方照录）。请复核方独立确认该注记在文，并在报告中登记此项为「流程瑕疵·已由 PM 追加注记闭合」。

## 三、R11 时序与纪律

- 本复核报告 mtime 须晚于交付件（15:07:19）与本复核单
- 首屏署名「产出会话：测试/质量（真独立会话，非 PM/数据工程/守门人自兼、非编排子代理）」
- 全程只读：不改 `disposition_78.json`、不改任何交付原文、不写库
- 不判准入、不判 gate、不触样本外
- 须附可复跑证据（读 JSON 的脚本片段 + 实测输出、grep 命令、mtime 比对）

## 四、交付预期

`虚拟团队/流转/复核报告-DS-DE-066-测试质量.md`：F-1（13 条 + 是否误改其余）/F-2（正文 + 注记 + profile_parsed 实测）/留痕/零越界/边界 逐项「独立核验方式 + 实测值 + 判定」，最终结论（放行 / 放行带瑕疵登记 / 不放行）。