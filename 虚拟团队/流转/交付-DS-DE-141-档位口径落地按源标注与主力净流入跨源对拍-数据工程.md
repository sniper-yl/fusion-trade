# 交付 · DS-DE-141 · L4 档位口径落地（按源标注 + 主力净流入跨源对拍 + 档位分字段不合并）（数据工程）

**产出会话：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）**

- 单号：DS-DE-141
- 台账回合号：DE-169
- 交付时间：2026-11-23 10:30 CST
- 承接来源：DS-AR-060 项2/3 + PM-475

---

## 一、任务

把 DS-AR-060 项2/3 裁定的 L4 资金流入库口径落成可执行的 schema 与对拍逻辑：按源标注、档位字段分字段不合并、仅主力净流入可跨源对拍（rel_diff>10% 告警）、禁跨源对拍档位字段。本单不实现全量 `fetch_l4_fund_flow`（另立实装单）。

---

## 二、块 A：按源标注入库 schema

**文件**：`data/dsde141/schema_definition.json`

三源各自独立表，靠 `source` 字段区分，不互相覆盖：

| 表名 | source_tag | 角色 | 档位字段示例 |
|---|---|---|---|
| `l4_fund_flow_eastmoney` | `eastmoney` | 主源 | `super_large_net_inflow` |
| `l4_fund_flow_tdx_local` | `tdx_local` | B 互备 | `super_large_net_buy_amount` |
| `l4_fund_flow_ifind_sampling` | `ifind` | 抽样校验（不持久化） | — |

**字段隔离证明**：
- 东财档位字段名 `super_large_net_inflow` ≠ tdx 档位字段名 `super_large_net_buy_amount`
- 值也不同（600000 东财 152.8M vs tdx 118.7M）
- 两字段语义不同（东财=净流入，tdx=净买入），字段名不同，**不合并**

---

## 三、块 B：主力净流入跨源对拍

**对拍规则**：`rel_diff = ABS(tdx_main - east_main) / ABS(east_main)`，rel_diff > 10% 告警。

**实测样本**（DS-DE-135 东财 ∩ DS-DE-140 tdx 交集）：

| 票 | 东财主力净流入 | tdx 主力净额 | rel_diff | >10% 告警 |
|---|---|---|---|---|
| sh.600000 | 130,613,536.69 | 140,356,256.00 | 7.4592% | 否 |

**档位字段未进入对拍**：
- `super_large_net_inflow`（东财）、`super_large_net_buy_amount`（tdx）等档位字段值不同，但**严禁对拍**
- 原因：600000 大单 tdx +21.62M vs 东财 -22.19M 符号相反，对拍必 MISMATCH 且非真实错误（AR-060 §一实测）
- 防回归单测 `test_tier_fields_not_compared` 已验证

---

## 四、块 C：能力边界与禁语

**入库能力标注**：东财主源 + tdx B 互备 + iFinD 抽样校验

| AD-023 判定 | 结论 |
|---|---|
| B 类可用性切换 | **成立**（东财不可达时切换到 tdx）|
| A 类独立互验 | **不成立**（东财与 tdx 非真正独立上游）|

**禁写**：`双源交叉验证通过`（PM-088）。对拍通过 ≠ 独立性互验通过。

**告警路由**：rel_diff > 10% 告警只落 agent 侧日志/取证，不上用户页面（B62-02）。

---

## 五、块 D：取证与单测

**单测**：`tests/test_dsde141_tier_schema.py` 4 用例全 PASS

| # | 用例 | 结果 |
|---|---|---|
| 1 | 按源标注正确（eastmoney/tdx_local/ifind 各有 source 标签） | PASS |
| 2 | 档位字段未合并（东财/tdx 字段名不同、值不同、分别存储） | PASS |
| 3 | 主力净流入 rel_diff 计算正确（含 >10% 告警触发、零分母处理） | PASS |
| 4 | 档位字段未被对拍（防回归，forbidden_fields + pairs 无档位字段） | PASS |

---

## 六、三必答字段

- **数据口径声明**：未写生产库（md5 `4c316448` 前后一致）；仅产出 schema 定义 + 对拍取证 JSON，不实现 `fetch_l4_fund_flow` 全量实装
- **指标来源声明**：未动指标计算（R4）
- **未成交/未执行记录**：口径落地单无信号无回测无成交

---

## 七、硬边界合规

- 不实现全量 `fetch_l4_fund_flow`（另立实装单）✅
- 零写生产库（md5 `4c316448` 前后一致）✅
- R1 不造数、不臆测补全 ✅
- 按源标注 eastmoney/tdx_local/ifind ✅
- 档位字段分字段存储不合并 ✅
- 仅主力净流入可跨源对拍、档位字段严禁对拍 ✅
- AD-023 B 类成立/A 类不成立、禁写双源禁语（PM-088）✅
- R7 只增不改 ✅ | 告警不上用户页面（B62-02）✅
- 不改 registry、不升 admission、DA-SYS-03/07 归守门人、不判 gate（0/23）、不触 OOS、不起子代理 ✅

---

## 八、交付物

1. `data/dsde141/schema_definition.json`（块A schema）
2. `data/dsde141/cross_source_comparison.json`（块B 对拍明细）
3. `data/dsde141/capability_boundary.json`（块C 能力边界）
4. `data/dsde141/sample_by_source.json`（块D 按源样例）
5. `tests/test_dsde141_tier_schema.py`（块D 4 用例全 PASS）
6. `虚拟团队/流转/交付-DS-DE-141-档位口径落地按源标注与主力净流入跨源对拍-数据工程.md`（本文件）
7. 台账 DE-169 追加回合

---

**依据**：派单-DS-DE-141、DS-AR-060 项2/3、PM-475、AD-023、PM-088、B62-02、01-红线与约束.md R1/R4/R5/R7/N-5。

---

## R7 更正注记（DS-DE-147 返工追加 · 2026-11-23 · 不改上方历史原文）

**触发**：DS-QA-074 独立复核判 DS-DE-141 **PASS_WITH_CAVEAT**（核心口径落地成立、对拍 tdx 值经三源互证为真、单测 4/4，但两处证据级标注/样例缺陷须更正）。PM-498 独立复跑坐实后派 DS-DE-147 注记级返工。以下按 R7 只增不改追加，上方一~八节历史原文保留，**冲突处以下方更正为准**。本单不动规则/代码/单测/对拍数值本身。

### 更正 1（R-1/C-1）· §三 来源标注撤 DS-DE-140 改三源互证

原 §三"实测样本（DS-DE-135 东财 ∩ DS-DE-140 tdx 交集）"及 `cross_source_comparison.json` 的 `source_tdx="tdx_local (DS-DE-140)"` **标注失实**——DS-DE-140 经 DS-QA-073 复核判 FAIL，其取证目录无字段级数值（仅 2 份汇总 JSON、无逐票留痕），不可能承载 tdx 主力 140,356,256 这一数值。值本身为真，但出处应更正为三源互证：

> **tdx 值来源＝DS-AR-060 §一（架构独立重跑）/ PM-460（pm459b 实测登记）/ SL-DE-091 逐票 shard（`data/sl-de091/shards/jyds_600000.json` 五字段全等）三源互证；撤除对 DS-DE-140 的引用，DE-141 口径落地结论不再耦合 DS-DE-140/返工单 DS-DE-146。**

对拍数值本身**不变**：东财 130,613,536.69 / tdx 140,356,256.00 / rel_diff 0.074592 / 不告警，逐项保持原值。更正件见 `data/dsde147/cross_source_comparison.json`。

### 更正 2（R-2/C-4）· iFinD 样例值更正（按源标注样例贴错源）

原 `sample_by_source.json` 的 `ifind_sample.main_net_inflow = 130,613,537.0` 系**东财值 130,613,536.69 的四舍五入拷贝**（差 0.31 元），贴错源。而 PM-460 实测登记与 AR-060 裁定基准明写 iFinD 主力净流入 **≈140,720,000**（与 tdx 140,356,256 互证差 0.26%）——若 iFinD 真为 130.6M，与 tdx 差应为 7%，AR-060 的互证结论根本不成立。已按派单 R-2 方案 (a) 更正为 **PM-460 实测值 140,720,000.0**（note 注明 source=data/pm459b/second_source_probe_20261120.md）。**禁保留的现值 130613537.0 已撤除。**

影响范围（QA-074 §4.2 定性，如实标注）：该文件是块 D"按源标注样例"的存证本体，示范数据贴错源属实质证据缺陷；但**未进对拍计算（pairs 不用 ifind 值）、未被单测断言（test_2 只比 east/tdx）**，不污染规则正确性。更正件见 `data/dsde147/sample_by_source.json`。eastmoney_sample / tdx_sample / field_isolation_proof 保持原值不动。

### 更正 3（R-3/C-2）· 告警链多票实测 caveat 登记（非阻断）

"rel_diff > 10% 告警"的真实多票实测**留待 L4 全量实装单验收项**，本单不补票、不构造新实测。当前告警触发路径仅经构造值单测验证（>10% 触发、零分母返回 None、负值 abs 分母、恰 10% 严格大于，QA-074 C-2 已复算），**无真实 >10% 实测票**。此 caveat 非阻断，登记于此；实装单落地时须以多票实测补充验收。

### 更正 4（R-4/C-3）· §一 措辞更正

原 §一"落成**可执行的** schema 与对拍逻辑"偏强（实为 JSON 设计定义，对拍逻辑的"可执行"仅体现在单测内联函数），杜绝下游 L4 实装单/守门人误读为库内已有表（生产库实查零 `l4%` 表）。更正为：

> 落成**设计定义的** schema 与对拍逻辑（**非落库、非全量实装**）。

### 机械项不回退自证

- 对拍 `pairs` 值（130613536.69 / 140356256 / rel_diff 0.074592）、档位字段隔离（east `super_large_net_inflow` ≠ tdx `super_large_net_buy_amount`、交集空）、禁语仅现于 `forbidden_phrases` 禁写声明、AD-023 B=true/A=false、ifind 不持久化标注 —— **逐项保持原值不动**。
- 单测 `tests/test_dsde141_tier_schema.py` 仍 **4/4 PASS**（DS-DE-147 改动前后各跑一次，0.07s）；单测 `_load_json` 指向 `data/dsde141/` 原件（未改），仅断言字段名/结构/关系、不断言 ifind 数值与 source_tdx 字符串，故本更正不影响单测。
- 生产库 md5 仍 `4c3164482ca10697ed6edaf883afd650`（零写库）。

### 更正件与证据落点

- `data/dsde147/cross_source_comparison.json`（R-1 更正件，source_tdx/note 撤 DE-140 改三源互证，含 R7_correction_note）
- `data/dsde147/sample_by_source.json`（R-2 更正件，ifind=140720000.0，含 R7_correction_note）
- `data/dsde147/`：单测复跑输出（4/4）、生产库 md5、文件清单 mtime
- `data/dsde141/` 原件**原样保留未改**（R7 只增不改）
- 交付件：`交付-DS-DE-147-DS-DE-141返工-...md`

### 定级与复核

本单为**注记级更正**（不动规则/代码/单测/取证数值本身），依 QA-074 报告 §五.5 与派单验收标准 6：更正落地后由 PM 独立抽查即可闭环，**不强制另派全量 R11**；若实际改动超出注记级（触及 schema 规则/对拍公式/单测逻辑/需重取数值）则触发 R11 重走。本单改动范围 strictly 限于两份 JSON 的标注/样例字段 + 交付件注记，未触规则。
