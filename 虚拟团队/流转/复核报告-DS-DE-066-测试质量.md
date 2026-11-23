# 复核报告 · DS-DE-066 · DS-DE-022 轻微缺陷 F-1/F-2 更正 · 独立只读核验（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/数据工程/守门人自兼、非编排子代理）
> **对应复核单**：`虚拟团队/流转/复核单-DS-DE-066-附随独立复核-测试质量.md`（mtime 2026-11-16 16:04:51）
> **复核对象**：`虚拟团队/流转/交付-DS-DE-066-DS-DE-022轻微缺陷更正-数据工程.md`（数据工程，mtime 2026-11-16 16:05:45；正文完成于 15:07:19，§九 注记为 PM-244 追加）
> **对应派单**：`派单-DS-DE-066-DS-DE-022轻微缺陷更正-数据工程.md`（mtime 2026-11-16 14:31:17）
> **报告时点**：2026-11-16 16:2x
> **编号**：附随独立复核，**不占 `DS-QA-###` 编号**
> **性质**：轻微缺陷更正的独立质量判定——只核「更正是否真实、是否只改该改的、是否零越界」，不判准入/gate、不触样本外、不重开 DS-DE-022 闭环
> **R11**：本报告由测试/质量真独立会话出具，PM/数据工程不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改 `disposition_78.json`、未改任何交付原文、未写任何库、未改 registry、未触样本外。核验仅读既有 JSON / 日志 / 交付件文本 / 索引 / 台账。

---

## 二、逐项独立实测（对应任务 ①~⑥）

### ① F-1：直读 `data/de022/disposition_78.json`

| 核查点 | 预期 | 独立实测 | 判定 |
|---|---|---|---|
| 总行数 | 78 | 78 | ✅ |
| 含 `lday_corroboration` 的行数 | 13 | **13** | ✅ |
| 命中索引 | `[18,24,29,31,34,35,36,42,43,51,57,59,60]` | **完全一致** | ✅ |
| 13 条 `agree_sources` | `['cninfo_pdf','lday_corroboration']` | 13/13 全一致 | ✅ |
| 13 条 `independent_sources_agree` | 2（原 1） | 13/13 = 2 | ✅ |
| 13 条 `corroboration_endpoint` | `'end_date'` | 13/13 = `end_date` | ✅ |
| **其余 65 条未被误改** | before/after 逐行全等 | **完全未变（True）** | ✅ |
| 实际变化行集合 | 恰为 13 目标行 | `set(changed) == target` True | ✅ |

**逐条实测清单（13 条，n / code / endpoint）**：
```
idx=18 n=19  sh.600610  indep=2 endpoint=end_date
idx=24 n=25  sh.600319  indep=2 endpoint=end_date
idx=29 n=30  sh.600401  indep=2 endpoint=end_date
idx=31 n=32  sh.600403  indep=2 endpoint=end_date
idx=34 n=35  sh.601106  indep=2 endpoint=end_date
idx=35 n=36  sh.600815  indep=2 endpoint=end_date
idx=36 n=37  sh.600654  indep=2 endpoint=end_date
idx=42 n=43  sh.600615  indep=2 endpoint=end_date
idx=43 n=44  sh.600615  indep=2 endpoint=end_date
idx=51 n=52  sh.603322  indep=2 endpoint=end_date
idx=57 n=58  sh.600387  indep=2 endpoint=end_date
idx=59 n=60  sh.603039  indep=2 endpoint=end_date
idx=60 n=61  sh.600388  indep=2 endpoint=end_date
```
**逐条变化字段核**（抽样 3 条确认仅三字段变，无其他字段扰动）：`agree_sources: ['cninfo_pdf']→['cninfo_pdf','lday_corroboration']`、`independent_sources_agree: 1→2`、`corroboration_endpoint: None→'end_date'`。

**判定：✅ 通过**（13 条全到位、其余 65 条零扰动、无越界改动）。

### ② `lday_corroboration.json` 对应 13 条 status 印证真实

| 核查点 | 实测 | 判定 |
|---|---|---|
| items 总数 | 67（dict，键 `n<号>_<code>_<date>`） | — |
| `status_counts` | corroborated 30 / partially_corroborated 18 / board_not_applicable 16 / contradicted 1 / target_out_of_file_range 2 | — |
| 13 条对应 status | **全部为 `corroborated` 或 `partially_corroborated`**（13/13 OK） | ✅ |

**逐条实测（code → 匹配 status）**：
```
sh.600610 → partially_corroborated (n19/n20)
sh.600319 → corroborated (n25)
sh.600401 → corroborated (n30)
sh.600403 → corroborated (n32)
sh.601106 → partially_corroborated (n35)
sh.600815 → corroborated (n36)
sh.600654 → corroborated (n37)
sh.600615 → corroborated (n43) / partially_corroborated (n44)
sh.603322 → partially_corroborated (n52)
sh.600387 → corroborated (n58)
sh.603039 → partially_corroborated (n60)
sh.600388 → corroborated (n61)
```
**判定：✅ 通过**——13 条印证状态真实存在且为支持性状态（corroborated/partially_corroborated），**印证真实未编造**。lday 源为 `D:/new_tdx/vipdoc/{sh,sz}/lday/*.day` 原始 OHLC（异源非同缓存），rule 明示「仅印证候选日期，不从无 ST 标记日反推（R1）」。

### ③ F-2：交付件 `交付-DS-DE-022-stock_st_period缺口补源-数据工程.md` §一第 34/35 行

| 核查点 | 预期 | 独立实测 | 判定 |
|---|---|---|---|
| 第 34 行正文 | `1,868 条 ST 名称` | 第 34 行 = `...4,920 条 / 0 坏日期 / 1994-11-01~2026-11-10 / **1,868 条 ST 名称** / 744 个 ST 代码...` | ✅ |
| 第 35 行 R7 更正注记在文 | 有 | `> 📌 更正注记（PM-242，2026-11-16）：原统计 1,871 条误差 3 条，实测 1,868 条（profile_parsed.json 实测 st_name_records=1,868），已更正` | ✅ |
| 全文 `1,871` 出现次数 | 仅 1 处（注记内） | **1 处**，行号 35（注记内） | ✅ |
| 全文 `1,868` 出现 | 正文 + 注记 | 2 处（L34 正文、L35 注记） | ✅ |
| `profile_parsed.json` 实测 | `st_name_records=1,868` | **`st_name_records = 1868`** | ✅ |
| R7 原文不删 | before 快照第 34 行应为 `1,871` | `data/de066/交付件_de022_before_de066.md` L34 = `...1,871 条 ST 名称...`（原文保留） | ✅ |
| before 快照无注记 | 0 | grep "更正注记" = **0** | ✅ |

**判定：✅ 通过**——正文已更正为 1,868、注记在文且为 R7 追加（原文上下文完整保留在 before 快照中）、`1,871` 仅存于注记引用内**非正文残留**、`profile_parsed.json` 实测值一致。

### ④ 留痕 `data/de066/` 五件齐 + diff 13 条与直查一致

| 留痕项 | 路径 | 实测 | 判定 |
|---|---|---|---|
| 改前 JSON | `disposition_78_before_de066.json` | 360,482 B（mtime 11-10 15:41） | ✅ |
| 改后 JSON | `disposition_78_after_de066.json` | 321,846 B（15:07） | ✅ |
| 差异报告 | `de066_diff_report.json` | 4,467 B，`total_modified=13`，items 13 条 | ✅ |
| 运行日志 | `run_de066.log` | 1,734 B，15:07:06~15:07:07 全流程 | ✅ |
| 改前交付件 | `交付件_de022_before_de066.md` | 29,295 B（11-10 15:48） | ✅ |
| 执行脚本 | `scripts/de066_fix_de022.py` | 6,697 B（15:06:54，早于执行 15:07:06） | ✅ |

**diff 报告逐条对拍（7 字段 × 13 条）**：`agree_sources` / `indep` / `endpoint` / `before_agree_sources` / `before_indep` / `code` / `n` **全部与直读 JSON 一致（True）**；`after 备份 == 主 JSON`（True）。

**判定：✅ 通过**——五件齐（另加执行脚本）、diff 与直查零偏差。

### ⑤ 零写库 + registry 未变

| 核查点 | 预期 | 独立实测 | 判定 |
|---|---|---|---|
| `data/fusiontrader.db` mtime | 无 11-16 15:07 异动 | **2026-11-15 13:55:30**（早于本单 1 天） | ✅ |
| `data/store_sys_margin.db` mtime | 无异动 | **2026-11-15 15:48:34** | ✅ |
| registry md5 | 基线 `aa0f524be32e25bad161e231598f469b` | **完全一致** | ✅ |
| registry 行数 / 状态 | 185 / 138 deprecated + 47 draft | **185 / {'deprecated':138,'draft':47}** | ✅ |

**⚠️ 额外发现（如实登记，非本单责任）**：`src/factors/validation.py` mtime = **2026-11-16 15:29:03**，md5 = `4cc89630df61c142`（≠ 11-15 SL-QA-019 复核记录的 FROZEN 基线 `bea048a090fa8951`）。
**归属核定**：该改动时间 **15:29:03 晚于本单执行时点（15:07:06–15:07:07）22 分钟**，且与台账 `SL-091`（15:0x 守门人派单 `SL-DEV-023` 补齐 G5/G6/G7 四门）及 `SL-092`（守门人裁定「修夹具、不修新门逻辑」，依据明确引用 `src/factors/validation.py` L125~137/L314~329）时间线吻合，属 **SL-DEV-023 开发会话（另一单）的正常工程改动**，**与本单 DS-DE-066 无关**。本单交付件 §七 声明「不接 src/」与该发现不冲突（本单确实未动 src/）。

**判定：✅ 通过**（本单零写库、registry 未变；src/ 的 15:29 改动已归因他单，不记本单）。

### ⑥ DS-DE-022 已结案状态未重开

| 核查点 | 预期 | 独立实测 | 判定 |
|---|---|---|---|
| 闭环索引 #193 DS-DE-022 状态 | 「✅ 已结案」 | `| **193** | **DS-DE-022**... | ✅ **已结案**（...可采信）|` **状态未改** | ✅ |
| DS-DE-022 交付/复核报告 | 未被本单改写 | 本单只改 `disposition_78.json` + DS-DE-022 交付件 §一 第 34 行（F-2 更正对象，非重开） | ✅ |

**判定：✅ 通过**——DS-DE-022 结案状态维持，本单为文档层轻量更正、不重开闭环。

---

## 三、附随确认：§九 提示词落盘瑕疵已由 PM 追加 R7 注记闭合

| 核查点 | 独立实测 | 判定 |
|---|---|---|
| §九 是否含 PM-244 更正注记 | 交付件 L112：`> 📌 **更正注记（PM-244，2026-11-16 16:0x · R7 追加写，原文不删）**：以下提示词全文系历史落盘，与现行口径（提示词只在会话正文提供、不落盘进任务/交付文件，见 PM-225 防再犯硬条款与团队会话启动提示词.md 附二）不符。本段仅存档留痕，**不构成本单执行依据**...**不记入数据工程责任**；PM 侧已在台账 PM-244 与复核单登记。` | ✅ 在文 |
| 注记是否说明责任归属 | 明示「成因系 PM 派发后在会话正文给出提示词、承接方按原文照录，**不记入数据工程责任**」 | ✅ |
| 原文是否保留（R7 不删） | 提示词全文（L114-115）保留，注记在其上方 | ✅ |

**判定：✅ 已闭合**——该瑕疵为**流程瑕疵（PM 侧口径），已由 PM 追加 R7 更正注记闭合，不记数据工程责任**，本复核独立确认注记在文且表述完整。

---

## 四、瑕疵登记（非阻断，如实记录）

| 瑕疵项 | 说明 | 归属 | 是否阻断 |
|---|---|---|---|
| **台账回合未登记（双向欠账）** | ① 交付件 §八 称「DE 段新台账回合号由数据工程登记」，但 `05-台账.md` grep `DS-DE-066`/`DE-066` **零命中**；DE 段最大回合仍为 `DE-059`（11-15 12:2x）。② **PM 侧亦未登记**：`05-台账.md` grep `PM-242`/`PM-244`/`PM-245` **同样零命中**，而闭环索引 #194 已引述 PM-245 核验结论、交付件 §九 已引述 PM-244 更正注记——**台账与索引/交付件存在不一致**。 | 数据工程（DE 段）+ PM（PM-242/244/245 段） | 否——不阻断交付判定，但须补登，否则台账无法作为唯一权威追溯 |
| §九 提示词全文落盘 | 已由 PM-244 追加 R7 注记说明仅存档留痕、不记数据工程责任（注记本身属实、在文） | PM（已闭合） | 否 |

---

## 五、最终判定

### ✅ 放行（带瑕疵登记）

**理由**：
1. ① F-1 十三条第 13 条 `agree_sources` 全含 `lday_corroboration`、`indep=2`、`endpoint=end_date`，**其余 65 条零扰动**（before/after 逐行全等）；
2. ② `lday_corroboration.json` 对应 13 条 status **全为 corroborated/partially_corroborated**——印证真实、非编造；
3. ③ F-2 正文 `1,868`、注记在文且 R7 追加、`1,871` 仅存注记内非正文残留、`profile_parsed.json` 实测 `st_name_records=1868` 一致；
4. ④ 留痕五件齐（另加执行脚本），diff 报告 13 条 7 字段与直读 JSON 逐条一致、after 备份与主 JSON 全等；
5. ⑤ 零写库（生产库 / margin 库 mtime 均停在 11-15）、registry md5 与行数状态全未变；`src/factors/validation.py` 15:29 改动经核属 SL-DEV-023 会话、非本单；
6. ⑥ DS-DE-022 结案状态未重开；
7. 附随确认 §九 提示词落盘瑕疵已由 PM-244 追加 R7 注记闭合、不记数据工程责任。

**DS-DE-066 更正真实、口径正确、零越界。可交 PM 做结案前三问机械校验后回写索引 #194 闭环。瑕疵（台账 DE 回合未登记）如实登记、不阻断。**

---

## 六、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| 台账 DE 回合补登（DS-DE-066） | 数据工程 | 见 §四 瑕疵登记；DE 段最大仍 `DE-059` |
| 台账 PM 回合补登（PM-242/PM-244/PM-245） | PM | 见 §四 瑕疵登记；索引 #194 已引 PM-245、交付件已引 PM-244，台账均零命中 |
| 索引 #194 DS-DE-066 状态回写 | PM | R11 三机械校验（mtime 正序/独立署名/可复跑证据）后闭环 |
| DS-DE-022 F-1/F-2 回写状态确认 | PM | 本单已执行两处回写；索引 #193 结论段可择机补注「F-1/F-2 已更正」 |

> 以上移交项均**边界外**，本复核不越界代决。本单不判准入、不判 gate、不触样本外、不占 QA 号。

---

## 七、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法（项目解释器全路径） |
|---|---|
| ① F-1 十三条第 | `python.exe -c "import json; d=json.load(open('data/de022/disposition_78.json',encoding='utf-8'))['items']; hit=[i for i,r in enumerate(d) if 'lday_corroboration' in (r.get('agree_sources') or [])]; print(len(hit), hit)"` → `13 [18,24,29,31,34,35,36,42,43,51,57,59,60]` |
| ① 其余 65 条未误改 | 对比 `disposition_78_before_de066.json` 与主 JSON：`changed=[i for i in range(78) if bef[i]!=cur[i]]` → 恰为 13 目标行；`all(bef[i]==cur[i] for i in range(78) if i not in target)` → True |
| ② lday status | `python.exe -c "...lday=json.load(open('data/de022/lday_corroboration.json'))['items']; ..."` → 13 条全 corroborated/partially_corroborated |
| ③ F-2 正文与注记 | `sed -n '34,35p' "虚拟团队/流转/交付-DS-DE-022-stock_st_period缺口补源-数据工程.md"`；`grep -n "1,871"` → 仅 L35 注记内；`grep -c "更正注记"` → 1 |
| ③ profile_parsed | `python.exe -c "import json; print(json.load(open('data/de022/profile_parsed.json'))['st_name_records'])"` → `1868` |
| ④ 留痕与 diff | `ls -la data/de066/`（五件+脚本）；读 `de066_diff_report.json`（total_modified=13、items 13）；逐条 7 字段对拍 → True |
| ⑤ 零写库 | `stat -c '%y %n' data/fusiontrader.db data/store_sys_margin.db data/factor_registry/factor_registry.sqlite`（无 11-16 15:07 异动）；registry md5 `aa0f524be32e25bad161e231598f469b`、185 行 |
| ⑤ src 归因 | `stat -c '%y' src/factors/validation.py` → 15:29:03（晚于本单 22 分钟）；`grep "SL-DEV-023" 虚拟团队/05-台账.md`（SL-091/092 引用 validation.py L125~137/L314~329） |
| ⑥ 结案状态 | `sed -n '76p' 虚拟团队/流转/00-任务闭环索引.md` → `#193 DS-DE-022 ... ✅ 已结案` |
| §九 注记 | `sed -n '112p'` 交付件 → PM-244 更正注记在文 |
| 时序 | 派单 14:31:17 < 脚本 15:06:54 < 留痕 15:07:07 < 交付正文 15:07:19 < 复核单 16:04:51 < 本报告 16:2x |

---

*测试/质量真独立会话出具 · 2026-11-16 16:2x · DS-DE-066 独立只读核验 · 只读零越权、不判准入/gate、不触样本外、不占 QA 号*