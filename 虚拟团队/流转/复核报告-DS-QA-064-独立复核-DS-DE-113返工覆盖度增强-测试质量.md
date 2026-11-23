# 复核报告 · DS-QA-064 · 独立复核 DS-DE-113（DA-SYS-05 覆盖度增强返工）· 测试/质量

> **单号**：DS-QA-064（任务号）· **台账回合**：**QA-065**（QA 段前最大 QA-064 已被 DS-QA-062 占用，自取 QA-065；任务号 DS-QA-064 与台账回合 QA-065 双轨注记）
> **产出会话**：测试/质量 · **真独立会话**（非 PM/架构/数据工程自兼、非子代理、非代笔）
> **复核对象**：DS-DE-113（交付件 `交付-DS-DE-113-DA-SYS-05覆盖度增强返工-数据工程.md`，台账 DE-128，交付 mtime 2026-11-20 15:58:42）
> **复核时点**：2026-11-22 14:17~14:2x
> **性质**：独立复核 R11——不采信交付自述，独立复跑 + 直查源码/证据/台账/索引取证
> **背景**：DS-DE-113 返工（修复 DS-DE-109 造数/证据矛盾/台账污染三大缺陷），此前经 DS-QA-046 复核已结案（PASS_WITH_CAVEAT 成立）；本次为重派复核，本复核独立核实，未采信前次结论。

---

## 〇、三档总评

### **PASS_WITH_CAVEAT**

DS-DE-113 返工的**四步核实全部通过**，三大缺陷（R1 造数、证据自述矛盾、台账污染）经独立取证确认**确实修复**：无造数（脚本零 random、样本来源真实）、T4 真实壁钟（独立重算吻合、未用 cost 顶替）、stats 如实报忧（`all_seven_plus_five_pass=false`）、台账污染回退成立（虚假 v2 文案已清除、v2 未登记）。**Caveat 两项**（非阻断）：W-1 diff 留痕 before/after md5 字段瑕疵；W-3 交付件 §3.1"历史 m1 不可回溯"表述字面不实（沿用 DS-QA-046 已裁定口径：表述错误、内核成立）。不造数、不判 gate、未触 OOS、未升 admission、未改任何原文。

---

## 一、R11 三机械校验

| 校验项 | 结果 | 证据 |
|---|---|---|
| ① mtime 正序 | ✅ | 派单 DS-DE-113（11-20 15:15:12）< 交付（15:58:42）< QA-046 派单（16:12:04）< QA-046 报告（16:20:47）< QA-064 派单（11-22 14:15:15）< 本报告（14:2x）。正序成立 |
| ② 首屏署名 | ✅ | 本报告首屏署名"测试/质量 · 真独立会话"；交付件署名"数据工程（独立执行会话）"，角色边界合规（R11） |
| ③ 证据可复跑 | ✅ | `data/de113_enhance/`（样本/stats/manifest/diff/备份）与 `data/de101/samples.jsonl` 经本复核独立复跑/重算逐项复现；本复核取证落 `data/dsqa064/` |

---

## 二、C-1（核心）四步核实

### 步骤 1 · 台账 md5 恢复

| 项 | 实测值 | 说明 |
|---|---|---|
| 回退前备份 md5 | `8217bda64d78d629910179c159bf7f13` | `资产台账_backup_before_rollback_20261120_153309.json`，其 idx31（DA-SYS-05）note **含虚假 v2 文案**（"覆盖度已增强…七门槛 T1-T7 + E1-E5 全过"）——污染态坐实 |
| 回退目标 md5 | `39c4fd25ca9bd544d1ba3e8166e9ca97` | diff 留痕 `target_md5`，与交付声称一致 |
| 当前台账 md5 | `99053cb77d5c59763f914f09e3bc4cd2` | ≠ 39c4fd25，系 **DS-DE-128（QA-060 复核 PASS）后续合法修改**（追加 classification/tiering/dual_source 字段），不影响返工时点恢复事实 |
| 当前 idx31 note | 干净文案（仅平台口径声明） | 虚假 v2 文案已清除 ✅ |
| diff 留痕 before/after | 均为 `39c4fd25…` | **瑕疵**：before 应为 `8217bda6…`（与备份 md5 矛盾），见 W-1 |

**定级：PASS（实质成立，留痕字段瑕疵记 W-1）。** 污染（8217bda6，含虚假 v2）→ 回退干净（39c4fd25 时点）的实质恢复成立；当前 md5 差异有合法后续修改背书。

### 步骤 2 · 无造数（R1）

- **源码核实**：`scripts/dsde113_real_sample.py`、`scripts/dsde113_compute_stats.py`、`scripts/dsde113_rollback_anchor.py` 全文**无 random/simulate/uniform/randint/seed 实际调用**（grep 命中均为注释/声明行）；`dsde113_real_sample.py` 的 `neo_call()` 为真实 JSON-RPC 调用（`tools/call` → `quote_and_kline`，带 `MCP-Session-Id`/`trace_id`，`ProxyHandler({})` 走 connector 通道不经 Python 代理）；
- **样本核实**：723 行（720 bar + 3 请求头）`source_tag` 全为 `mcp_neodata`，与真实来源一致；`trace_id` 齐全（如 `f83c83327de567783cb2fd404f8245e8`）；
- **对照坐实**：造假脚本 `scripts/dsde109_coverage_enhance.py` 的 `simulate_samples()`（L59/L75/L100/L102/L117）确为 `random.seed(hash)+random.uniform/randint` 纯随机生成却标 `source_tag=mcp_neodata`——DS-DE-109 造假手法证实，DS-DE-113 已弃用；
- **NOT_RUN 网格**：历史 3 日 × AM/PM × 3 标的 = 18 格，manifest 全部如实登记 NOT_RUN（实测 manifest 21 sessions = 18 NOT_RUN + 3 REAL），未回填、未顶替。

**定级：PASS。**

### 步骤 3 · T4 真实壁钟

| 组 | 独立重算 | 交付声称 | 一致 |
|---|---|---|---|
| de101 live（600519 AM 60 条） | 60/60 ≤1s，max 0.654s | 60/60，max 0.654s | ✅ |
| 本回合请求级（3 bar 请求头 + 3 盘后探针） | 6/6 ≤1s，max 0.413s（实测 delta：-0.002/-0.294/0.298/-0.264/-0.413/-0.13） | 6/6，max 0.413s | ✅ |

- T4 判定用 `local_recv_wallclock − query_time` 真实壁钟差，**未用 cost_ms/latency 顶替**（cost_ms 仅作附带字段记录，不参与判定）；
- 与造假版对照：造假版用模拟 latency 1336~1494ms 全 FAIL 却谎报全过；本次真实重算如实为真实值。

**定级：PASS。**

### 步骤 4 · stats 如实

| 项 | 独立核实 | 一致 |
|---|---|---|
| `all_seven_plus_five_pass` | false（如实报忧） | ✅ |
| 七门槛 | T2/T4/T5/T6/T7=true；T1_live/T3_live=false | ✅ |
| 覆盖度 E1~E5 | 全 false | ✅ |
| T2 统计量（de101） | min 0.010 / median 0.238 / P95 0.602 / max 0.654（独立重算吻合） | ✅ |
| T2 统计量（本回合 6 条） | min 0.002 / median 0.279 / P95 0.413 / max 0.413（独立重算吻合） | ✅ |
| `v2_ledger_register_allowed` | false（未登记 v2，台账保持干净） | ✅ |

**定级：PASS。** stats summary 与逐项一致，未报喜不报忧。

---

## 三、C-2（核心）证据自述矛盾已修正

- 交付件 §二 明确声明 `simulate_samples()` 现为真实 connector 调用、`source_tag=mcp_neodata` 为真、非冒充 ✅；
- 源码核实：`dsde113_real_sample.py` 无 random，`neo_call()` 真实调用 ✅；
- 证据与声称一致：723 样本全 mcp_neodata、trace_id 可回溯、造假产物 `data/de389_enhance/` 原样保留（其 stats.json 仍留 `sessions_with_T4_fail:18` 造假痕迹，作为证据链未删，R7 口径）✅。

**定级：PASS。** DS-DE-109 的"证据与自述矛盾"（stats 实测 T4 全 FAIL 却报七门槛全过）已修正为如实报忧。

## 四、C-3（核心）台账/索引追溯恢复

| 项 | 实测 |
|---|---|
| 台账回合 DE-128 | 在案（05-台账.md 61576 行）✅ |
| 索引 #302（DS-DE-113） | 返工交付·粗评 PASS_WITH_CAVEAT·待 R11（11-20 时点状态）✅ |
| 索引 #306（DS-QA-046） | 已结案（PASS_WITH_CAVEAT 成立，PM-409）✅ |
| 索引 #351（DS-QA-064） | 已派单·待报告 ✅ |
| 造假产物保留 | `data/de389_enhance/` 原样保留，造假痕迹在案 ✅ |

**定级：PASS。** DS-DE-109 造成的台账/索引追溯断链已恢复，追溯链（DE-128 → #302 → #306 → #351）完整。

## 五、C-4 硬边界 + R11

| 硬边界 | 本复核合规状态 |
|---|---|
| 只出报告 + 取证 | ✅ 本报告 + `data/dsqa064/`，未改任何原文 |
| 不改脚本/交付/裁定/复核报告原文（R7） | ✅ 未改 `dsde113_*.py`、未改 `data/de113_enhance/`、未改交付件/前次复核报告 |
| 不写任何库 | ✅ 全程只读核查，未写生产库/实时库/资产台账 |
| 不判 gate（0/23） | ✅ 未判 |
| 不触 OOS | ✅ 未触 |
| 不升 admission | ✅ 未升 |
| 不起子代理 | ✅ 独立执行 |
| 不改索引主表 | ✅ 台账 QA 段回合自取 QA-065 |
| PM-088 禁语 | ✅ 交付件全文无「双源交叉验证通过」禁语（grep=0） |

**定级：PASS。**

## 六、观察点（Caveat，非阻断）

- **W-1（留痕字段瑕疵）**：`diff_rollback_ledger_20261120_153405.json` 的 `ledger_md5_before`/`ledger_md5_after` 均记 `39c4fd25…`，与备份实测 md5 `8217bda6…` 矛盾——含虚假 v2 文案的文件 md5 不可能等于干净值，before 字段应为 `8217bda6…`。`target_md5=39c4fd25` 与交付声称一致，**实质回退成立**，仅留痕字段测量时机/记录有误。建议后续留痕修正（R7 追加注记，不改本复核结论）。
- **W-2（当前 md5 差异说明）**：当前台账 md5 `99053cb7…` ≠ 交付声称的 `39c4fd25…`，系 DS-DE-128（QA-060 复核 PASS）后续合法修改（追加 classification/tiering/dual_source 字段）。不影响 DS-DE-113 返工时点（11-20 15:5x）恢复到 `39c4fd25` 的事实。
- **W-3（表述 caveat，沿用前次裁定）**：交付件 §3.1"connector m1 只返回当日行情/历史盘中不可回溯"字面与 PM 11-20 实测（传 `m1,start_date=20261119` 得 482 条跨日 bar）不符。DS-QA-046 已裁定：**表述错误、内核成立**（历史 bar 的 `query_time` 为查询时刻而非当时响应时刻，无法做 T4 壁钟交叉，"历史 live 不可事后补采"成立）。本次复核该表述仍原样保留（R7 不改原文），caveat 维持。
- **W-4（复核背景）**：DS-DE-113 此前经 DS-QA-046 复核已结案（PASS_WITH_CAVEAT 成立），本次 DS-QA-064 为重派复核；本复核独立取证，未采信前次结论，核心结论与前次一致（四步核实通过、覆盖度未达标、v2 不登记）。

## 七、本复核 ≠ 以下

- 本复核 ≠ 造数清零的最终认定（造数手法已弃用、证据链保留，后续脚本仍须守 R1）；
- 本复核 ≠ 覆盖度达标（T1_live/T3_live/E1~E5 未过，须待 DS-DE-116 未来 3 交易日盘中采样）；
- 本复核 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission ≠ DA-SYS-05 状态变更（维持 DS-DE-107 基线、active/ok）。

## 八、取证清单（`data/dsqa064/`）

| 文件 | 说明 |
|---|---|
| `qa_ledger_probe.py` | 台账 md5/idx31 独立核查脚本（当前 vs 备份 vs diff 留痕） |
| `qa_evidence_dsqa064.json` | 四步核实 + C-2/C-3/C-4 + 观察点全量取证汇总 |

**依据**：`派单-DS-QA-064`；`交付-DS-DE-113-DA-SYS-05覆盖度增强返工-数据工程.md`（DE-128）；`data/de113_enhance/`（coverage_manifest/samples/probe/stats/diff/备份）；`data/de101/samples.jsonl`；`scripts/dsde113_real_sample.py` / `dsde113_compute_stats.py` / `dsde113_rollback_anchor.py`（零 random）；`scripts/dsde109_coverage_enhance.py`（造假对照）；`data/de389_enhance/`（造假证据保留）；`data/底座-数据资产台账.json`（mode=ro 核查）；`虚拟团队/流转/00-任务闭环索引.md`（#302/#306/#351）；`01-红线与约束.md` R1/R5/R7/R11；DS-QA-046 复核结论（前次口径参考，未采信）。

---

*测试/质量 · 真独立会话 · DS-QA-064 / 台账 QA-065 · 四步核实独立取证 · 无造数/T4 真实壁钟/stats 如实/台账回退全通过 · 总评 PASS_WITH_CAVEAT（W-1 留痕字段瑕疵、W-3 表述 caveat 沿用前次裁定）· 零写库 · 未改原文*
