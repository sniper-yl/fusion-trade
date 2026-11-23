# 交付 · DS-DE-147 · DS-DE-141 返工：来源标注更正 + iFinD 样例值贴错源更正（数据工程）

**产出会话：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）**

- 单号：DS-DE-147（返工单，注记级，非 FAIL 退回、非规则重做、非新功能）
- 台账回合号：DE-175
- 交付时间：2026-11-23 12:5x CST
- 触发来源：DS-QA-074 独立复核判 DS-DE-141 **PASS_WITH_CAVEAT**（回合 QA-082）+ PM-498 独立复跑坐实
- 返工对象：DS-DE-141（台账 DE-169）

---

## 一、返工背景与任务

DS-QA-074 复核 DS-DE-141 判 PASS_WITH_CAVEAT：**核心口径落地成立**（schema 三源字段隔离、对拍规则与 AR-060 项2 SQL 逐字一致、rel_diff 0.074592 复算吻合、档位字段未进对拍、禁语仅现于禁写声明、AD-023 标注正确、零写库、单测 4/4），对拍 tdx 值经三源互证为真、不构成造数。**但两处证据级标注/样例缺陷须更正**：

- **缺陷①（C-1，来源标注失实）**：`cross_source_comparison.json` 的 `source_tdx="tdx_local (DS-DE-140)"`、note、交付件 §三 均指向已 FAIL 的 DS-DE-140——该单无字段级留痕，不可能承载 tdx 主力 140,356,256 这一数值。值真，但标注指向一个不可能承载该值的已 FAIL 源。
- **缺陷②（C-4，QA-074 新发现）**：`sample_by_source.json` 的 `ifind_sample.main_net_inflow=130613537.0` 系东财值 130613536.69 的四舍五入拷贝（差 0.31 元），而 PM-460/AR-060 基准为 ≈140,720,000（与 tdx 互证差 0.26%）。若 iFinD 真为 130.6M，AR-060 的互证结论根本不成立。

**一句话**：规则实现与核心对拍值都成立，但"按源标注"这张名片上，来源名和 iFinD 样例值两个关键信息贴错了——注记级更正即可闭环。本单不动规则/代码/单测/对拍数值本身。

---

## 二、R-1 来源标注更正（C-1，已完成）

`data/dsde141/cross_source_comparison.json` 原样保留，重出更正件 `data/dsde147/cross_source_comparison.json`（含 `R7_correction_note` 块）：

| 字段 | DS-DE-141 原值 | DS-DE-147 更正件 |
|---|---|---|
| `pairs[0].source_tdx` | `tdx_local (DS-DE-140)` | `tdx_local（AR-060 §一 / PM-460 / SL-DE-091 shard 三源互证）` |
| `note` | "样本来自 DS-DE-135(东财) 与 DS-DE-140(tdx) 交集" | 撤除 DE-140 引用，改为"tdx 值来源＝AR-060 §一/PM-460/SL-DE-091 shard 三源互证；东财值来源＝neodata (DS-DE-135)；与已 FAIL 上游取证件无数据依赖" |

**tdx 值三源互证（值真、不重取）**：
- SL-DE-091 逐票 shard `data/sl-de091/shards/jyds_600000.json`（五字段全等）= 140356256
- PM-460 实测登记 `data/pm459b/second_source_probe_20261120.md` = 140,356,256
- DS-AR-060 §一 架构独立重跑 = 140,356,256

**依赖链解除**：DE-141 口径落地结论不再耦合 DS-DE-140/返工单 DS-DE-146（QA-074 `qa073_dependency_register.md` 登记）。对拍数值本身**逐项不变**：east 130,613,536.69 / tdx 140,356,256.00 / rel_diff 0.074592 / 不告警。

交付件 `交付-DS-DE-141-...md` §三 已同步追加 R7 更正注记（更正 1）。

---

## 三、R-2 iFinD 样例值更正（C-4，已完成）

`data/dsde141/sample_by_source.json` 原样保留，重出更正件 `data/dsde147/sample_by_source.json`（含 `R7_correction_note` 块）。按派单 R-2 **方案 (a)**：

| 字段 | DS-DE-141 原值 | DS-DE-147 更正件 |
|---|---|---|
| `ifind_sample.main_net_inflow` | `130613537.0`（东财值四舍五入误拷）| **`140720000.0`**（PM-460 实测登记值）|
| `ifind_sample.note` | "P2/P3抽样校验，不参与持久化写入" | 补注 "PM-460 实测登记值（≈140,720,000），source=data/pm459b/second_source_probe_20261120.md；与 tdx 140,356,256 互证差 0.26%（AR-060 基准）" |

**禁保留的现值 130613537.0 已撤除。** 更正基准＝PM-460 实测登记 + DS-AR-060 裁定（tdx vs iFinD 互证 600000 差 0.26%，140.72M ≈ 140.36M）。

**影响范围（QA-074 §4.2 定性，如实标注）**：该文件是块 D"按源标注样例"的存证本体，示范数据贴错源属实质证据缺陷；但**未进对拍计算（pairs 不用 ifind 值）、未被单测断言（test_2 只比 east/tdx）**，不污染规则正确性。`eastmoney_sample`/`tdx_sample`/`field_isolation_proof` 保持原值不动。

交付件 `交付-DS-DE-141-...md` 已追加 R7 更正注记（更正 2）。

---

## 四、R-3 告警链多票实测 caveat 登记（C-2，登记、不阻断）

"rel_diff > 10% 告警"的真实多票实测**留待 L4 全量实装单验收项**，本单不补票、不构造新实测。当前告警触发路径仅经构造值单测验证（>10% 触发、零分母返回 None、负值 abs 分母、恰 10% 严格大于，QA-074 C-2 已复算），**无真实 >10% 实测票**。此 caveat 非阻断，已登记于 DE-141 交付件 R7 注记（更正 3）。

---

## 五、R-4 §一 措辞更正（C-3，已完成）

交付件 `交付-DS-DE-141-...md` §一"落成**可执行的** schema 与对拍逻辑"改为"落成**设计定义的** schema 与对拍逻辑（**非落库、非全量实装**）"，杜绝下游 L4 实装单/守门人误读为库内已有表（生产库实查零 `l4%` 表）。已落 R7 注记（更正 4）。

---

## 六、机械项不回退自证（逐项复算）

| 验收项 | 状态 | 证据 |
|---|---|---|
| 对拍 `pairs` 值（130613536.69 / 140356256 / rel_diff 0.074592）不动 | ✅ | 原件与更正件 pairs 数值逐字段比对一致 |
| 档位字段隔离（east `super_large_net_inflow` ≠ tdx `super_large_net_buy_amount`、交集空）| ✅ | field_isolation_proof 未动 |
| forbidden_fields=4 / tier.compared=False | ✅ | 原件与更正件一致 |
| 禁语仅现于 `forbidden_phrases` 禁写声明 | ✅ | capability_boundary.json grep 确认 |
| AD-023 B=true/A=false | ✅ | capability_boundary.json 在位 |
| ifind 不持久化标注 | ✅ | schema note 在位（未动）|
| 单测 `test_dsde141_tier_schema.py` 仍 4/4 PASS | ✅ | 改动前后各跑一次（0.07s/0.10s），`data/dsde147/pytest_rerun.txt` |
| 生产库 md5 = `4c3164482ca10697ed6edaf883afd650` | ✅ | `data/dsde147/prod_db_md5.txt`，零写库 |

**单测不受影响的原因**：单测 `_load_json` 指向 `data/dsde141/` 原件（未改），且只断言**字段名/结构/关系**（`!=`、`compared is False`、forbidden 列表），**不断言 ifind 数值与 source_tdx 字符串**——故更正 ifind 值/source_tdx 不破坏单测。

---

## 七、硬边界与红线自证

- **R1 不造数** ✅：iFinD 值用 PM-460 实测登记值 140,720,000（非新造）；tdx 值三源互证为真、不重取。
- **R7 只增不改** ✅：`data/dsde141/` 原件原样保留未改；更正以重出 `data/dsde147/` 更正件 + DE-141 交付件文末追加注记落地；未改 QA-074 报告原文、未改 AR-060 裁定、未改对拍 pairs/单测/AR-060 原文。
- **零写生产库** ✅：md5 `4c3164482ca10697ed6edaf883afd650` 未变。
- **R4 不碰 indicators** ✅：未动指标计算。
- **R5 按源标注** ✅：source=tdx_local / eastmoney / ifind 标签保留。
- **PM-088 禁语** ✅：未写"双源交叉验证通过"（仅现于禁写声明否定语境）。
- **AD-023** ✅：B 类可用性切换成立、A 类互验不成立，未改。
- **两单边界** ✅：不改 `src/gateway_discover.py`（DE-145 域）、不改 DE-146 任何文件、不改 L4 实装范围（另立单）、不改索引主表、不起子代理。
- **不越界** ✅：不判 gate(0/23)、不判 admission、不触 OOS、不升 admission、不改 registry、不重判资产（DA-SYS-03/07 归守门人）。

---

## 八、交付物清单

1. **返工交付件**：本文件 `虚拟团队/流转/交付-DS-DE-147-DS-DE-141返工-来源标注与iFinD样例值更正-数据工程.md`
2. **更正后取证 `data/dsde147/`**：
   - `cross_source_comparison.json`（R-1 更正件，source_tdx/note 撤 DE-140 改三源互证 + R7_correction_note）
   - `sample_by_source.json`（R-2 更正件，ifind=140720000.0 + R7_correction_note）
   - `pytest_rerun.txt`（单测复跑 4/4 PASS）
   - `prod_db_md5.txt`（生产库 md5 校验）
   - `file_manifest.json`（文件清单 + mtime）
3. **DE-141 交付件 R7 注记**：`交付-DS-DE-141-...md` 文末 4 条更正（来源标注/iFinD 值/caveat 登记/§一措辞）
4. **台账**：DE-175（DE 段 173→174 被 DS-DE-146 占用→本单取 175，只增不复用）

---

## 九、定级与复核边界

本单为**注记级更正**（不动规则/代码/单测/取证数值本身）。依 QA-074 报告 §五.5 与派单验收标准 6：更正落地后由 PM 独立抽查验收标准 1~5 项即可闭环，**不强制另派全量 R11 独立复核**；若实际改动超出注记级（触及 schema 规则/对拍公式/单测逻辑/需重取数值）则触发 R11 重走。本单改动范围 strictly 限于两份 JSON 的标注/样例字段 + 交付件注记，未触规则——已用脚本逐字段比对原件 vs 更正件证实"仅标注/样例字段变化、数值/规则/隔离证明未动"。

QA-074 复核任务结案 ≠ DE-141 放行；本单交付后由 PM 抽查闭环。

---

## 十、关联

- 复核报告 `复核报告-DS-QA-074-…`（PASS_WITH_CAVEAT，回合 QA-082）；PM 核查回合 PM-498。
- 依赖登记 `data/dsqa074/qa073_dependency_register.md`：DE-141 口径落地结论不再耦合 DE-140/DE-146。
- DE-140 返工单 DS-DE-146（QA-073 FAIL 退回）并行，两单互不改同一文件（本单只动 dsde141/dsde147，DE-146 只动 dsde140/dsde146）。

---

**依据**：派单-DS-DE-147、复核报告-DS-QA-074、PM-498、DS-AR-060 项2/3、01-红线与约束.md R1/R4/R5/R7、PM-088、AD-023。
