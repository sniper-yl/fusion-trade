# 派单 · DS-DE-150 · dsde141 原件数据层作废登记 + L4 引用规范固化 → 数据工程

> **派单人**：项目经理（PM-508 回合）
> **线别**：系统线（DS 段）
> **承接角色**：数据工程
> **单号**：DS-DE-150（DE 段前最大 149 → 150，全库前缀查重=0）
> **前置核查**：`bash scripts/pre_dispatch_check.sh DS-DE-150` 实跑、三源一致性人工确认 y、管道放行；索引新增主表行 **#390**
> **依据**：`复核报告-DS-QA-082` §2.2/§2.3（C-2 引用主体裁定：注记不够、需原件作废登记，建议一/二）+ `交付-DS-DE-147` + `裁定-DS-AR-060` 项2/3 + PM-508 事实更新
> **优先级**：**高**（风险已从"潜在"变"现实"，见下）

---

## 〇、为什么现在必须做（风险已现实化，不是预防性整改）

QA-082 复核时（14:4x）的前提是「生产库**零 l4 表**、L4 实装单尚未派发、当前数据层无引用，风险在下游落地时」。

**该前提已于 2026-11-23 15:49:48 被事实推翻**（PM-508 独立实查生产库 `mode=ro`）：

| 查证项 | 实测结果 |
|---|---|
| `stock_l4_fund_flow_eastmoney` 表 | **已存在**，**166,603 行**，日期范围 **2026-05-11 ~ 2026-11-23** |
| `data_source_registry` 行数 | **48**（原 47） |
| DA-STR-08 登记行 | 在位：`kind=fact / cover 2026-05-11~11-23 / daily / quality_status="admission: pending"`；notes 明写「东财个股资金流历史(push2his=akshare stock_individual_fund_flow 底层，PM-459) 166603 行 / 1390 票；单源 source=eastmoney，缺值置NULL不填充(R1)；admission 待守门人复签，禁写双源交叉验证通过(PM-088)」 |
| 写入方 | 策略线 **SL-DE-094**（`data/slde094/` 取证：`registry_diff_slde094.json` added_or_updated=DA-STR-08、rowcount 47→48；`资产台账_md5.txt` before=4b83ad15…→after=800d5a62…；`fingerprint_after_slde094.json` as_of=15:49:22） |

**含义**：L4 资金流已由策略线**先行落地**入库。`data/dsde141/` 里那两份带着失实标注的 JSON（`source_tdx="tdx_local (DS-DE-140)"` 指向已 FAIL 的 DE-140；`ifind=130613537.0` 系东财值四舍五入误拷、贴错源）此刻**仍在数据层裸露**，任何按文件名检索取证、或单测式 `_load_json` 指向原件的动作，都会让失实标注原样复活。所有现有警示都在**文档层**（流转/ 交付件、更正件内 `R7_correction_note` 块），读数据的人**不会经过文档层**。

---

## 一、任务（四项，逐项交付证据）

### R-1 原件旁挂作废声明（QA-082 建议一·首选）

在 `data/dsde141/` 新增 **`README.md`**（或 `INVALIDATED.md`），**首屏即声明**，须含：

1. 本目录 `cross_source_comparison.json` 的 **`source_tdx` 标注失实**（`"tdx_local (DS-DE-140)"` 指向已被 DS-QA-073 判 FAIL 的 DE-140）——经 **DS-QA-074** 复核坐实、由 **DS-DE-147** 更正；
2. 本目录 `sample_by_source.json` 的 **`ifind` 值失实**（`130613537.0` 系东财值误拷、贴错源）——同上坐实与更正；
3. **更正件位置**：`data/dsde147/`，**引用以更正件为准**；
4. 本目录 4 个 JSON 原件**仅 R7 留档、不得作为下游引用主体**；
5. 依据单号链：`DS-QA-074`（坐实）→ `DS-DE-147`（更正）→ `DS-QA-082`（C-2 裁定：注记不够）→ `DS-DE-150`（本单落地）。

**不改 4 个 JSON 本体的既有字段**（R7 只增不改）。

### R-2 数据层显式取代标记（QA-082 建议二·加固）

在 `data/dsde141/cross_source_comparison.json` 与 `data/dsde141/sample_by_source.json` **顶层各追加一个键**：

```json
"superseded_by": "data/dsde147/<对应文件名>（经 DS-QA-074 坐实失实、DS-DE-147 更正；引用以 dsde147 更正件为准，本件仅 R7 留档）"
```

**只增顶层键，不删、不改、不重排既有字段**；改后 `json.load` 必须成功、既有键值逐个不变（须有前后 diff 取证）。

### R-3 L4 引用规范固化（QA-082 建议三）

在交付件 §四 + 台账留痕处**登记一条硬性验收条款**：

> **凡引用 DS-DE-141 的档位口径/对拍数据，一律引 `data/dsde147/` 更正件，不得引 `data/dsde141/` 原件；下游 L4 实装单、守门人复签、守门人 DA-SYS-03/07/DA-STR-08 重判均须遵守。**

并明确该条款将作为**未来 L4 实装单的派单必答项**（PM 侧已记入索引 #367 注记）。

### R-4 取证留痕 `data/dsde150/`

- `before_manifest.json`：改前 `dsde141/` 4 个 JSON 的 size/mtime/md5 + 顶层键清单快照；
- `after_manifest.json`：改后同项 + 新键值；
- `diff_dsde150.json`：逐文件「新增键/删除键/改值键」三段，**删除与改值段必须为空**；
- `readme_final.md`：R-1 落盘文件全文；
- `verify_output.txt`：`json.load` 成功 + 既有键值逐个相等断言输出；
- `prod_db_md5_before_after.txt`：见 §三 口径（**注意锚点已变**）。

---

## 二、业界参考与本项目处置（禁自创）

| 项 | 业界做法（可核对出处） | 处置 |
|---|---|---|
| R-2 顶层取代标记 | **数据/代码界的 `superseded_by` / `deprecated` 标记模式**：Python 标准库 `DeprecationWarning`、OpenAPI `deprecated: true`、HTTP `Deprecation` 响应头 + `Link rel="successor-version"`、Kubernetes `DEPRECATED/SUCCESSOR` 注解；数据平台侧 DVC / lakeFS 版本注册、Great Expectations 数据集登记均用「superseded_by / deprecated_at」字段指向继任版本 | **【照搬】**键名沿用 `superseded_by`，语义＝指向继任版本 |
| R-1 目录旁挂声明 | **文件系统级 deprecation notice** 惯例：npm unpublish/`DEPRECATION.md`、Kubernetes `.DEPRECATION` 文件、`README.md` 顶部 banner「This is deprecated, use X instead」 | **【适配】**落到 `data/dsde141/README.md`（本项目取证目录即"版本注册目录"） |
| R-3 引用规范条款 | 特征平台/数据目录的 **dataset lineage + 引用契约**（如 DataHub / Unity Catalog 的 dataset 唯一引用入口、弃用数据集禁止新引用） | **【适配】**固化为本项目验收条款，写入派单必答项 |
| 原创项 | **无** | 【原创】档按 2026-11-13 加严禁用，本单未使用 |

---

## 三、硬边界（红线）

- **零写生产库**。⚠️ **锚点已失效，不得照抄旧值**：系统线原锚点 `4c3164482ca10697ed6edaf883afd650` **已因策略线 SL-DE-094 于 2026-11-23 15:49:48 写库而失效**（新增 `stock_l4_fund_flow_eastmoney` 166,603 行 + `data_source_registry` 47→48）。**本单不得把 `4c316448…` 当作"零写库成立"的判据**；正确做法是**自取改前 md5 → 做完 → 复取 md5 → 两者必须相等**，并把**实测改前值如实写进 `prod_db_md5_before_after.txt`**，供 PM 报用户重新基线化（重新基线化归架构/守门人/用户裁定，**数据工程不得自行宣布新锚点**）。
- **R7 只增不改**：4 个 JSON 的既有字段一个字节不改、不重排、不删文件；README 是**新增**文件。
- **R1 不造数**：不重取任何对拍数值、不改 `rel_diff 0.074592`、不改 `eastmoney_main_net_inflow` / `tdx_main_net_amount` 任何值。
- **不碰策略线域**：`stock_l4_fund_flow_eastmoney`、`data_source_registry` 的 DA-STR-08 行、`data/slde094/`、`底座-数据资产台账.json` **一律不碰**（那是 SL-DE-094 刚写的，本单无写权限）。
- **不碰他单文件**：`gateway_discover.py`（DE-145 域）、`data/dsde146/`、`data/dsde147/`、`data/dsde140/` 不改。
- **不判 gate(0/23)、不判 admission、不触 OOS、不改 registry、不重判资产**（DA-SYS-03/07/DA-STR-08 归守门人）。
- **不起子代理、不代写 `复核报告-*.md`**（R11）。
- 单测/自检不回归：`tests/test_dsde141_tier_schema.py` 须仍 **4/4 PASS**（它 `_load_json` 指向 dsde141 原件、只断言字段名/结构——顶层追加键不得破坏）。

---

## 四、交付物

1. `data/dsde141/README.md`（或 `INVALIDATED.md`）——R-1
2. `data/dsde141/cross_source_comparison.json` / `sample_by_source.json` 顶层 `superseded_by` 键——R-2
3. 交付件 `交付-DS-DE-150-…数据工程.md`（首屏署名 + §四 变更文件清单 + §五 硬边界）——R-3/R-4
4. `data/dsde150/` 6 件取证——R-4

**验收口径（须能验证"需求满足"，非"动作完成"）**：
- 下游任何人 `cat data/dsde141/README.md` 首屏即知两份失实项与更正件位置；
- 任何人 `json.load(data/dsde141/cross_source_comparison.json)` 后 `obj["superseded_by"]` **存在且指向 dsde147**，且其余键值与改前**逐个相等**（`diff_dsde150.json` 删除段/改值段为空）；
- `pytest tests/test_dsde141_tier_schema.py` 仍 **4/4 PASS**；
- `prod_db_md5_before_after.txt` 中改前=改后（以**实测值**为准，不要求等于 `4c316448…`）。

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。

---

*派单 · PM-508 · 2026-11-23 16:3x · DS-DE-150（#390）· 零写库（自取实测锚点）/R1/R7/N-5 全守 · gate 0/23 · 不判 admission/OOS*