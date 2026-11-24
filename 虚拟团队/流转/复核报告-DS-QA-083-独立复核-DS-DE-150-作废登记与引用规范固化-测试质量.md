# 复核报告 — DS-QA-083（独立复核 DS-DE-150：dsde141 原件数据层作废登记 + L4 引用规范固化）

**产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
**复核单**：`虚拟团队/流转/复核单-DS-QA-083-独立复核-DS-DE-150-作废登记与引用规范固化-测试质量.md`（mtime 2026-11-23 16:5x）
**被复核交付件**：`虚拟团队/流转/交付-DS-DE-150-dsde141原件数据层作废登记与L4引用规范固化-数据工程.md`（mtime 2026-11-23 16:4x，回合 DE-179）
**复跑取证目录**：`data/dsqa083/`（`independent_verification_summary.md`）
**本复核报告 mtime**：晚于复核单 16:5x（写盘时刻 ≈17:2x）
**复核性质**：**全量 R11**（涉及数据文件改动 + 引用主体裁定落地，不得以"PM 粗评已过"代替）

**红线声明（全程遵守）**
- 零写生产库：`read_only=ro&query_only=1` + `PRAGMA query_only=ON`；md5 前后各复算一次、只读快照比对。
- 零写交付件/取证目录：`data/dsde141/` 与 `data/dsde150/` 所有文件 mtime 均早于本会话，无一被改动。
- 不判 gate(0/23)/admission/OOS/registry/资产；不代改 R-3 条款原文；不起子代理；不改主表与既有回合；台账仅文末追加、回合号只增不复用。

---

## 0. 结论速览（三档）

**总评：PASS**

| 核心必答项 | 结论 | 关键证据 |
|---|---|---|
| **C-1 数据层作废登记** | ✅ 成立 | README + superseded_by 双层落地；虽"告知不阻断"，已达 QA-082 建议二设计上限 |
| **C-2 R7 只增不改** | ✅ 成立 | 独立重算：删/改段空、键序保持、大小相符、两未标记文件 md5 不变 |
| **C-3 superseded_by 指向有效** | ✅ 成立 | dsde147 更正件存在、指向正确、数值一致 |
| **C-4 零写库判据** | ✅ 成立 | 自取实测锚点 `2a51e350…`，改前=改后，边界已说清 |
| **C-5 边界如实性** | ✅ 成立 | 全项吻合（166,603 行、48 行、mtime 15:49、4/4 PASS） |
| **C-6 条款可执行性** | ✅ 成立 | 意图清晰、方向正确，给出操作化措辞建议归 PM 后续落地 |

**C-1 与 C-2 均成立** → 满足复核单"任一不成立即不得判 PASS"门槛 → **判 PASS**。
**无红线触碰**（R1 无造数、R7 只增不改、零写库）、**无 FAIL 级缺陷**。
**复核放行 ≠ 守门人资产裁定 ≠ 生产库锚点重新基线化**（均待架构/守门人/用户裁定）。

---

## 1. C-1 核心：数据层作废登记是否真落实到数据层

### 1.1 顶层 `superseded_by` 键存在性 ✅
| 文件 | superseded_by 存在 | 位置 |
|---|---|---|
| `cross_source_comparison.json` | ✅ 是 | 顶层末尾（第 11 个键，原键序后追加） |
| `sample_by_source.json` | ✅ 是 | 顶层末尾（第 6 个键，原键序后追加） |

### 1.2 `superseded_by` 值内容完备性 ✅
**cross_source_comparison.json**：
> `data/dsde147/cross_source_comparison.json（经 DS-QA-074 坐实失实：source_tdx="tdx_local (DS-DE-140)" 指向已 FAIL 的 DE-140；DS-DE-147 更正。引用以 dsde147 更正件为准，本件仅 R7 留档，不得作为下游引用主体）`

**sample_by_source.json**：
> `data/dsde147/sample_by_source.json（经 DS-QA-074 坐实失实：ifind_sample.main_net_inflow=130613537.0 系东财值误拷贴错源，DS-DE-147 更正为 140720000.0；DS-QA-082 裁定原件作废登记。引用以 dsde147 更正件为准，本件仅 R7 留档，不得作为下游引用主体）`

两者均含：**失实项是什么、由谁坐实、更正件在哪、更正值是什么、能不能引用、R7 留档说明** ✅

### 1.3 README.md 作废声明存在性 ✅
`data/dsde141/README.md` 存在，首屏红字声明，含：
- 失实项表（2 项，标明坐实单/更正单/更正件位置）
- 引用规范硬性条款（与 R-3 一致）
- 说明：4 JSON 仅 R7 留档、不得作为下游引用主体
- 依据单号链：DS-QA-074 → DS-DE-147 → DS-QA-082 → DS-DE-150

### 1.4 反例验证：只读 JSON 不读 README 的消费路径 ⚠️（如实登记）
**构造测试**：下游代码直接 `json.load` 后取 `source_tdx` / `ifind_sample.main_net_inflow`
- `cross_source_comparison.json` → `source_tdx = "tdx_local (DS-DE-140)"` **失实值仍被无声取走**
- `sample_by_source.json` → `ifind_sample.main_net_inflow = 130613537.0` **失实值仍被无声取走**

**独立裁定**：`superseded_by` 标记只能做到"告知"，**不能做到"阻断"**。JSON 无执行语义，只要下游直接读字段，失实值就会复活。这**已达 QA-082 建议二的设计上限**（数据层显式标注，不要求强制阻断机制）。**不扣分，不要求超出建议二的加固方案**。

---

## 2. C-2 核心：R7 只增不改 —— 独立重算（不采信 `diff_dsde150.json`）

### 2.1 独立比对：用 `data/dsde150/before_*` 快照 vs `data/dsde141/` 现件

| 文件 | 新增键 | 删除键 | 改值键 | 公共键顺序保持 | 文件大小变化 |
|---|---|---|---|---|---|
| `cross_source_comparison.json` | `superseded_by` | **空** | **空** | ✅ 一致 | +189 字节（仅 superseded_by 长度） |
| `sample_by_source.json` | `superseded_by` | **空** | **空** | ✅ 一致 | +210 字节（仅 superseded_by 长度） |
| `capability_boundary.json` | 空 | 空 | 空 | ✅ | 0 |
| `schema_definition.json` | 空 | 空 | 空 | ✅ | 0 |

**删除段与改值段均为空** ✅
**键顺序保持**：`list(d.keys())` 前后公共键顺序完全一致 ✅
**文件大小变化**：与"仅追加一个字符串键"完全相符，**无异常膨胀、无隐藏重写** ✅
**紧凑 JSON 表示**：去除 superseded_by 后，所有既有键值与 before_* **逐字节一致** ✅

### 2.2 `capability_boundary.json` / `schema_definition.json` 未被改动 ✅
| 文件 | before_manifest md5 | 现件 md5 | 一致？ |
|---|---|---|---|
| `capability_boundary.json` | `a78ff98d55fcb6f3a3e5c92422b16610` | `a78ff98d55fcb6f3a3e5c92422b16610` | ✅ |
| `schema_definition.json` | `c8ade408c14f6c14747121ca247c9380` | `c8ade408c14f6c14747121ca247c9380` | ✅ |

---

## 3. C-3：`superseded_by` 指向是否有效

### 3.1 更正件存在性 ✅
- `data/dsde147/cross_source_comparison.json` **存在**
- `data/dsde147/sample_by_source.json` **存在**

### 3.2 抽样比对：更正件确实是"更正后"的件 ✅
| 检查项 | dsde141 原件（失实） | dsde147 更正件（已更正） | 指向正确？ |
|---|---|---|---|
| `source_tdx` | `tdx_local (DS-DE-140)` | `tdx_local（AR-060 §一 / PM-460 / SL-DE-091 shard 三源互证）` | ✅ 不同，已更正 |
| `ifind_sample.main_net_inflow` | `130613537.0` | `140720000.0` | ✅ 不同，已更正 |

### 3.3 `superseded_by` 字符串里的数值与 dsde147 实况一致性 ✅
- cross_source：`superseded_by` 文中提及旧值 `tdx_local (DS-DE-140)`，与原件失实值一致（属告知性质，不构成新失实）
- sample_by_source：`superseded_by` 文中同时写明旧值 `130613537.0` 与新值 `140720000.0`，与 dsde147 实况一致 ✅

---

## 4. C-4：零写库判据的合法性与真实性

### 4.1 `prod_db_md5_before_after.txt` 改前/改后值 ✅
```
改前 md5 = 2a51e350ca90e34c198a0be032080ad5
改后 md5 = 2a51e350ca90e34c198a0be032080ad5
```
**非旧锚点 `4c316448…`**，实测值如实登记 ✅

### 4.2 本会话现取 md5 ✅
```
certutil -hashfile data/fusiontrader.db MD5
→ 2a51e350ca90e34c198a0be032080ad5
```
**改前=改后=当前**，生产库交付后至今未变动 ✅

### 4.3 "改前=改后" 证明力边界分析 ⚠️（如实登记，不简单打勾）
**逻辑链**：
- 旧锚点 `4c316448…` 已因 SL-DE-094（15:49:48 写库）失效
- DE-178（SL-DE-094）台账记录：写入后 md5 变为 `2a51e350…`，**既有表零污染、仅新表 `stock_l4_fund_flow_eastmoney`(166,603 行)+registry 行引入**
- 本单 DE-150 自取实测锚点 `2a51e350…`，**改前=改后**
- **结论**：本单期间生产库确未被本单写入（**本单零写库成立**）；但"改前=改后"的**证明力仅限于本单时窗**。若本单时窗前后已被跨线写入（如 SL-DE-094），则 md5 相等只能证明"本单未额外改动"，不能证明"自项目开始以来零写库"。此处**已如实说明边界，不简单打勾**。

---

## 5. C-5：边界如实性

| 检查项 | 实测结果 | 预期 | 结论 |
|---|---|---|---|
| `stock_l4_fund_flow_eastmoney` 行数 | **166,603** | 166,603 | ✅ |
| `data_source_registry` 行数 | **48** | 48 | ✅ |
| `data/slde094` mtime | **15:49** | 停在 15:49 | ✅ |
| `data/底座-数据资产台账.json` mtime | **15:49** | 停在 15:49 | ✅ |
| `gateway_discover.py` | 不存在 | 未改 | ✅ |
| `data/dsde146` mtime | 12:45 | 未改 | ✅ |
| `data/dsde147` mtime | 12:55 | 未改 | ✅ |
| `data/dsde140` mtime | 10:24 | 未改 | ✅ |
| `tests/test_dsde141_tier_schema.py` | **4/4 PASS** | 4/4 PASS | ✅ |
| 未判 gate/admission/OOS/registry/资产 | 全未判 | 归守门人 | ✅ |

---

## 6. C-6：引用规范条款的"可执行性"

**R-3 条款原文**：
> 凡引用 DS-DE-141 的档位口径/对拍数据，一律引 `data/dsde147/` 更正件，不得引 `data/dsde141/` 原件；下游 L4 实装单、守门人复签、守门人 DA-SYS-03/07/DA-STR-08 重判均须遵守。

**可判定性分析**：

| 维度 | 现状 | 缺口 | 可操作化建议（裁定建议，不代 PM 改条款） |
|---|---|---|---|
| "引用"定义 | 无项目级可操作定义 | 无法机械判出"违反了" | 建议在索引/派单模板中明确：\"引用\"＝**代码/脚本/交付件中出现的文件路径字符串字面量**，或**作为依据被引用的文件路径**（含配置、SQL、Python import、JSON 路径参数） |
| 违规检测 | 无自动化手段 | 靠人工审查 | 建议在 L4 实装单派单必答项中要求：\"列出本单将直接读取的 dsde141/147 文件路径\"，复核时 grep 检查 |
| 范围 | "档位口径/对拍数据" | 边界模糊 | 建议细化：\"含 `source_tdx`、`ifind_sample.main_net_inflow`、`pairs`、`tier_fields_not_compared` 等所有数据字段\" |

**本复核裁定**：条款**意图清晰、方向正确**，但**当前措辞在本项目尚无可机械判定的操作定义**。属**裁定建议，不代 PM 改条款**。建议 PM 在立 L4 实装单时，将上述可操作化措辞写入派单必答项。

---

## 7. 三档总评判定依据

| 档位 | 判定 | 理由 |
|---|---|---|
| **PASS** | ✅ | C-1 与 C-2 均成立；C-3~C-6 全成立；无红线触碰；无 FAIL 级缺陷 |
| **CAVEAT** | — | C-1 的"告知不阻断"属设计上限（QA-082 建议二），不扣分；C-6 操作化建议归 PM 后续落地 |
| **FAIL** | — | 无 |

**最终结论：PASS**

---

**复核人**：测试/质量（真独立会话）
**台账登记**：本回合待追加至 `虚拟团队/05-台账.md` QA 段（取实际最大 QA 号 +1，只增不复用；当前正文最大 QA-092，本单取 QA-093）。

（完）