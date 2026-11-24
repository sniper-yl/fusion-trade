# 复核单 · DS-QA-083 · 独立复核 DS-DE-150（dsde141 原件数据层作废登记 + L4 引用规范固化）→ 测试/质量

> **派单人**：项目经理（PM-509 回合）
> **承接角色**：测试/质量（**必须是真独立会话**，非 PM/架构/数据工程/开发自兼、非子代理）
> **单号**：DS-QA-083（QA 任务段前最大 082 → 083，全库前缀查重=0）
> **复核对象**：`交付-DS-DE-150-dsde141原件数据层作废登记与L4引用规范固化-数据工程.md`（回合 DE-179）+ `data/dsde141/README.md` + `data/dsde141/{cross_source_comparison,sample_by_source}.json` + `data/dsde141/{capability_boundary,schema_definition}.json` + `data/dsde150/`（8 件取证）
> **基准**：`复核报告-DS-QA-082` §2.2/§2.3（C-2 裁定：注记不够、需原件作废登记，建议一/二/三）+ `派单-DS-DE-150` R-1~R-4 + `裁定-DS-AR-060` 项2/3
> **性质**：**全量 R11**（涉及数据文件改动 + 引用主体裁定落地，不得以"PM 粗评已过"代替）
> **PM 粗评结论**：6 字段全过、PM 独立复跑吻合（详见台账 PM-509），转本复核。

---

## 必答项（C-1~C-6，逐项给证据，禁"流程走完即 PASS"）

### C-1（核心）"数据层"作废登记是否真落实到数据层，而非只落在 README

派单要求 R-2 的存在理由就是"下游直接读 JSON、不经过文档层"。请独立判定：

1. `data/dsde141/cross_source_comparison.json` 与 `sample_by_source.json` 顶层 **是否真有 `superseded_by` 键**（不是只在 README 里写"已作废"）；
2. 该键的**值**是否足以让"只 `json.load` 不看 README"的下游止步——即值里是否同时含：失实项是什么、由谁坐实、更正件在哪、能不能引用；
3. 反例验证：**构造一个"只读 JSON 不读 README"的消费路径**（例如 `json.load` 后只取 `source_tdx` / `ifind_sample.main_net_inflow`），判定失实值是否仍会被无声取走。若仍会被无声取走，请如实说明"数据层标记只能做到告知、不能做到阻断"，并判定这是否已达 QA-082 建议二的设计上限（注意：不要求你提出超出建议二范围的加固方案，除非你认为建议二不足以闭环）。

### C-2（核心）R7 只增不改——**必须自己重算，不采信 `diff_dsde150.json`**

1. 用 `data/dsde150/before_*` 快照与 `data/dsde141/` 现件**独立比对**：新增键 / 删除键 / 改值键 三段各是什么；**删除段与改值段必须为空**；
2. **键顺序是否保持**（R7 只增不改含"不重排"）——请用 `json.load` 的 `list(d.keys())` 前后对比，而不是只看集合差；
3. 4 个 JSON 的**文件大小变化**是否与"仅追加一个字符串键"相符（异常膨胀＝有隐藏重写）；
4. `capability_boundary.json` / `schema_definition.json` **确认未被改动**（md5 与 before_manifest 一致）。

### C-3 `superseded_by` 指向是否有效（不能指向空气）

1. `data/dsde147/cross_source_comparison.json`、`data/dsde147/sample_by_source.json` **是否真实存在**；
2. 抽 1~2 项比对：dsde147 更正件里的 `source_tdx` 是否已不是 `"tdx_local (DS-DE-140)"`、`ifind` 值是否为 `140720000.0`——**确认指向的确实是"更正后"的件，而不是又指回失实件**；
3. 若 `superseded_by` 字符串里写了具体数值（如 130613537.0 → 140720000.0），核这些数值与 dsde147 实况**是否一致**（写错即为新的失实标注）。

### C-4 零写库判据的合法性与真实性

派单特别要求："系统线旧锚点 `4c316448…` 已因策略线 SL-DE-094 15:49:48 写库失效，**禁止照抄旧值当判据**，须自取改前/改后 md5 相等"。

1. `data/dsde150/prod_db_md5_before_after.txt` 的改前/改后值是否为 **`2a51e350ca90e34c198a0be032080ad5`**（而非 `4c316448…`）；
2. **你自己现取一次** `md5sum data/fusiontrader.db`，判定交付后至今生产库是否仍未变动；
3. 判定"改前=改后"是否**足以**证明"本单零写库"（注意：若改前改后同为本单开始之后才被跨线写入的值，则证明力有限——请说清这个逻辑边界，不要简单打勾）。

### C-5 边界如实性

1. **未碰策略线域**：`stock_l4_fund_flow_eastmoney` 行数应仍为 **166,603**、`data_source_registry` 应仍为 **48** 行、`data/slde094/` 与 `data/底座-数据资产台账.json` 的 mtime 应仍停在 **15:49**；
2. 未碰 `gateway_discover.py` / `data/dsde146/` / `data/dsde147/` / `data/dsde140/`；
3. `tests/test_dsde141_tier_schema.py` **4/4 PASS**（顶层追加键不得破坏结构断言）；
4. 不判 gate(0/23)/admission/OOS/registry/资产重判（DA-SYS-03/07/DA-STR-08 归守门人）。

### C-6 引用规范条款的"可执行性"

R-3 条款原文：「凡引用 DS-DE-141 的档位口径/对拍数据，一律引 `data/dsde147/` 更正件，不得引 `data/dsde141/` 原件；下游 L4 实装单、守门人复签、守门人 DA-SYS-03/07/DA-STR-08 重判均须遵守。」

请判定：该条款**是否可判定**（即日后有人违反时，能否机械地判出"违反了"）？若"引用"一词在本项目里没有可操作定义（如"代码里出现的路径字符串""交付件里作为依据引用的文件"），请指出并给出可操作化措辞建议——**这属裁定建议，不代 PM 改条款**。

---

## 业界参考与本项目处置

| 项 | 业界做法 | 处置 |
|---|---|---|
| `superseded_by` 顶层标记 | 数据/代码界 deprecation 惯例：OpenAPI `deprecated: true`、Kubernetes `DEPRECATED/SUCCESSOR` 注解、DataHub/DVC 数据集 lineage `superseded_by` | **【照搬】** |
| 目录级作废声明 | `README.md`/`DEPRECATION.md` 顶部 banner | **【适配】** |
| 复核方法 | 数据迁移/标注变更的独立复核通行做法＝**抽样重放 + 双向 diff + 键序比对**，不采信被复核方自出的 diff | **【照搬】**本单 C-2 即按此要求 |

---

## 边界（复核方不得越界）

- **只读**：`mode=ro` + `query_only`；不得修改 `data/dsde141/` 任何文件（含 README）、不得改 `data/dsde150/` 取证、不得改交付件（R7）。
- **不代改条款**：C-6 只出裁定与措辞建议，不改 R-3 原文。
- **不代写交付件、不起子代理**；不判 gate(0/23)/admission/OOS/universe；不升资产状态；不改 registry；不重判资产。
- 复核放行 ≠ 守门人资产裁定；≠ 生产库锚点重新基线化（该项仍待架构/守门人/用户裁定）。
- 报告落点 `虚拟团队/流转/复核报告-DS-QA-083-…-测试质量.md`，首屏须有「产出会话：测试/质量」；台账回合号按 QA 段自取（落盘前 grep 实际最大值，只增不复用，撞号报 PM）。
- 取证落 `data/dsqa083/`。

## 三档总评要求

PASS / PASS_WITH_CAVEAT / FAIL 三档必须给，且**C-1 与 C-2 任一不成立即不得判 PASS**。

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。

---

*复核单 · PM-509 · 2026-11-23 16:5x · DS-QA-083 · 全量 R11 · 不采信被复核方自出 diff*