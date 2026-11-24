# 交付 DS-DE-150 · dsde141 原件数据层作废登记 + L4 引用规范固化 · 数据工程

- 交付人：数据工程（独立执行会话）
- 日期：2026-11-23 16:4x
- 性质：**新派单（PM-508）**——系统线风险已现实化：L4 资金流已由策略线 SL-DE-094 落地入库，dsde141 两件带失实标注的 JSON 此刻在数据层裸露，须作废登记 + 引用规范固化
- 派单依据：派单-DS-DE-150、复核报告-DS-QA-082 §2.2/§2.3（C-2 引用主体裁定）、交付-DS-DE-147、裁定-DS-AR-060 项2/3
- 台账号：DE-179（数据工程 DE 段自取号，落盘前 grep 实际最大值只增不复用；前最大 DE-178）

---

## 一、交付结论（一句话）

dsde141 两件失实原件（`cross_source_comparison.json` 失实 `source_tdx`、`sample_by_source.json` 失实 `ifind` 值）已在**数据层**完成作废登记：①目录旁挂 `README.md` 作废声明（R-1）、②两 JSON 顶层各追加 `superseded_by` 键指向 dsde147 更正件（R-2）、③L4 引用规范固化为硬性验收条款（R-3）。**全程零写生产库（自取实测改前=改后 md5 `2a51e350…`）、R7 只增不改（diff 删除段/改值段为空）、单测 4/4 不回归、不碰策略线域。**

---

## 二、四项任务执行（R-1~R-4）

### R-1 原件旁挂作废声明
新增 `data/dsde141/README.md`，首屏即声明：
- `cross_source_comparison.json` 的 `source_tdx="tdx_local (DS-DE-140)"` 失实（指向已 FAIL 的 DE-140）——经 DS-QA-074 坐实、DS-DE-147 更正；
- `sample_by_source.json` 的 `ifind_sample.main_net_inflow=130613537.0` 失实（东财值误拷贴错源）——同上；
- 更正件位置 `data/dsde147/`，**引用以更正件为准**；
- 4 个 JSON 原件**仅 R7 留档、不得作为下游引用主体**；
- 单号链：DS-QA-074→DS-DE-147→DS-QA-082（C-2 裁定）→DS-DE-150（本单落地）。

### R-2 数据层显式取代标记（`superseded_by`）
在 `cross_source_comparison.json`、`sample_by_source.json` **顶层各追加一个 `superseded_by` 键**，指向 `data/dsde147/<对应文件>` 并注明"经 DS-QA-074 坐实失实、DS-DE-147 更正、引用以 dsde147 为准、本件仅 R7 留档"。
- **只增顶层键，不删、不改、不重排既有字段**（R7 只增不改）；
- `json.load` 成功；既有键值**逐个相等**；新键**末尾追加**、原键顺序不变；
- 业界参考（照搬）：`superseded_by`/`deprecated` 标记模式（OpenAPI `deprecated`、Kubernetes `DEPRECATED/SUCCESSOR` 注解、DataHub/DVC 数据集 lineage `superseded_by` 字段）。

### R-3 L4 引用规范固化（硬性验收条款）
本交付件 §四 登记 + 台账 DE-179 留痕，**条款原文**：

> **凡引用 DS-DE-141 的档位口径/对拍数据，一律引 `data/dsde147/` 更正件，不得引 `data/dsde141/` 原件；下游 L4 实装单、守门人复签、守门人 DA-SYS-03/07/DA-STR-08 重判均须遵守。**

该条款将作为**未来 L4 实装单的派单必答项**（PM 侧已记入索引 #367 注记）。

### R-4 取证留痕（`data/dsde150/` 6 件）
| 文件 | 内容 |
|---|---|
| `before_manifest.json` | 改前 4 JSON 的 size/mtime/md5 + 顶层键清单快照 |
| `after_manifest.json` | 改后同项 + 新键值 |
| `diff_dsde150.json` | 逐文件「新增键/删除键/改值键」三段——**删除段与改值段均为空**（仅 cross/source 各 +1 键 `superseded_by`） |
| `readme_final.md` | R-1 落盘 README 全文 |
| `verify_output.txt` | `json.load` 成功 + 既有键值逐个相等断言输出 |
| `prod_db_md5_before_after.txt` | 生产库自取改前=改后 md5（**实测值 `2a51e350…`**，非旧锚点 `4c316448…`） |

---

## 三、硬边界核对（逐条）

| 红线 | 核对 |
|---|---|
| **零写生产库（自取实测锚点）** | 改前 md5=`2a51e350ca90e34c198a0be032080ad5`，改后 md5=`2a51e350ca90e34c198a0be032080ad5`，**两者相等** ✅。⚠️ 未拿已失效的 `4c316448…` 当判据；实测值如实写进 `prod_db_md5_before_after.txt`；重新基线化归架构/守门人/用户，本单不自行宣布新锚点 |
| **不碰策略线域** | 未动 `stock_l4_fund_flow_eastmoney`、`data_source_registry` DA-STR-08 行、`data/slde094/`、`底座-数据资产台账.json` ✅（本单只改 `data/dsde141/` 两 JSON + 新增 README，均在 dsde141 目录内） |
| **R7 只增不改** | 4 JSON 既有字段一个字节未改、未重排、未删文件；README 为新增；`superseded_by` 为顶层追加键（diff 删除段/改值段空证明）✅ |
| **R1 不造数** | 未重取任何对拍数值、未改 `rel_diff 0.074592`、未改 `eastmoney_main_net_inflow`/`tdx_main_net_amount` ✅ |
| **不碰他单文件** | 未改 `gateway_discover.py`、`data/dsde146/`、`data/dsde147/`、`data/dsde140/` ✅ |
| **不判 gate/admission/OOS/registry/资产** | DA-SYS-03/07/DA-STR-08 归守门人，本单不判 ✅ |
| **不起子代理、不代写复核报告** | 本单为数据工程执行，无 R11 代写 ✅ |
| **单测不回归** | `tests/test_dsde141_tier_schema.py` 实跑 **4/4 PASS**（顶层追加键未破坏结构断言）✅ |
| Python 用项目解释器全路径 | 全程 `C:\Users\...\pythoncore-3.14-64\python.exe` ✅ |

---

## 四、必答声明（启动提示词三必答）

- **数据口径**：本单**未动任何数据清洗/填充逻辑**、未重取对拍数值；仅对 dsde141 两 JSON 顶层追加 `superseded_by` 标记键（元数据标注、非数据值改动），缺值/造数不涉及（R1 无涉）。
- **指标来源**：**未动任何指标计算**（R4）；本单是数据层作废登记 + 引用规范固化，不涉盘后/实时指标同步。
- **未成交/未执行记录**：本单为数据文件登记与规范固化，**非回测/信号任务，无信号触发、无成交/未成交**（N/A）。

---

## 五、变更文件清单（交付件"改了什么"，只列代码/脚本/数据文件；data/ 库改动不入 git）

- `data/dsde141/README.md`（**新增**，R-1 作废声明）；
- `data/dsde141/cross_source_comparison.json`（顶层 +`superseded_by`，R-2）；
- `data/dsde141/sample_by_source.json`（顶层 +`superseded_by`，R-2）；
- `data/dsde150/`（**新增** 6 件取证，R-4）；
- 本交付件 + 台账 DE-179。
- 无 src/ 代码改动；无脚本新增。

---

## 六、遗留/风险

1. **生产库锚点漂移**：系统线原锚点 `4c316448…` 已因 SL-DE-094 写库失效，本单自取实测锚点 `2a51e350…`（写前=写后）；**重新基线化归架构/守门人/用户裁定，本单不自行宣布新锚点**——已如实写进 `prod_db_md5_before_after.txt` 供 PM 报用户。
2. **`superseded_by` 仅覆盖两 JSON**：`capability_boundary.json`/`schema_definition.json` 无失实项，未加标记（避免过度标注）；如需统一标记，归后续单裁定。
3. **L4 引用规范条款**已固化但属"验收条款"，实际执行约束在 L4 实装单派单时（PM 必答项）生效，本单只登记条款、不代行验收。

**交付后**：PM 粗评 → 测试 R11 独立复核（零写库自取判据 + diff 空段 + 单测 4/4）→ 闭环。**本单交付 ≠ 闭环。**

**依据**：派单-DS-DE-150、复核报告-DS-QA-082 §2.2/§2.3、交付-DS-DE-147、裁定-DS-AR-060 项2/3、01-红线与约束.md R1/R7、数据工程启动提示词.md。