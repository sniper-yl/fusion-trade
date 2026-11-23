# 派单 DS-DE-129 · 调度器 S5 自检 + conflicts 落盘（承接 DS-AR-054 Q3+Q4）

> **编号**：DS-DE-129（系统线·数据工程段）
> **任务性质**：实施单（承接架构裁定 DS-AR-054 Q3+Q4，改调度脚本 + 加端到端落盘验证，不写业务库）
> **承接角色**：数据工程（真独立会话）
> **派单回合**：PM-431（台账）
> **前置自证**：DE 段前最大 DS-DE-128 → 129，全库 `grep 'DS-DE-129'`=0、`pre_dispatch_check.sh DS-DE-129` EXIT=0；**编号由 PM 统一分配**（§五.2）
> **依据**：`裁定-DS-AR-054-DSQA050051遗留口径裁定-架构.md`（Q3 新增 S5 门、Q4 conflicts 落盘）；`scripts/dsde118_disclosure_scheduler.py`（`selfcheck_s1`、`do_upsert`、`main`）；台账 AR-056；`01-红线与约束.md` R7/R11。

---

## 〇、一句话说清要干什么

架构 DS-AR-054 已裁定：Q3 在调度器新增 S5 自检门（`actual_disclosure_date` 非空率 ≥95%，本批更新行，准入硬门，不满足即不启用调度）；Q4 要求两源冲突必须落盘独立 JSON 文件（路径 `data/slde090r/conflicts/`，字段含 code/report_period/old_actual/new_actual/source/reason/ts/run_id），run log 保留计数+文件名引用。你负责把 Q3+Q4 落到脚本里，并**造一个 conflicts>0 的场景跑通验证**（不写业务库，只改脚本+造验证数据）。

---

## 一、前置状态核实表（必填）

| 项 | 当前状态（PM 核实） |
|---|---|
| 调度器脚本 | `scripts/dsde118_disclosure_scheduler.py`：`selfcheck_s1` 只查四列（source/source_tag/as_of/change_count），未查 actual；`do_upsert` 中两源不一致仅写 run log，未落盘独立 JSON |
| Q3 裁定参数 | S5 门、检查列 `actual_disclosure_date` 非空率、阈值 ≥95%（本批更新行 `WHERE change_count > 0`）、准入硬门（不满足不启用调度） |
| Q4 落盘口径 | 路径 `data/slde090r/conflicts/conflicts_YYYYMMDD_HHMMSS.json`，字段 code/report_period/old_actual/new_actual/source/reason/ts/run_id，触发 `old_actual != new_actual`（含一方 NULL） |
| 路径矛盾（已记录） | 裁定写 `data/slde090r/conflicts/`，实落代码可能用 `data/dsde118/conflicts/`（索引 #1918 已记录）。**本单按裁定路径 `data/slde090r/conflicts/` 为口径标准实现；若实落代码已用其他路径，需统一至裁定路径并在交付中说明。**

---

## 二、任务块

### 块 A（必做·Q3）：新增 S5 自检门 + 改 AR-051 条款 7 口径同步

**动作**：
1. 在 `scripts/dsde118_disclosure_scheduler.py` 中新增 `selfcheck_s5` 函数：
   - 检查 `actual_disclosure_date` 非空率（`actual` 为 NULL/NaN/空串均计空）；
   - 作用域：本批更新行（`WHERE change_count > 0`）；
   - 阈值：≥95%；不满足返回 FAIL、记录失败标的清单；
   - 在调度主流程中作为准入硬门置于 S4 之后（S1~S5 全绿才允许启用调度）。
2. 口径同步：按 AR-054 Q3「同步改 AR-051 §四条款 7」的目标表述，将 S1~S5 自检门描述写入脚本注释或 run log 键，**不改 `裁定-DS-AR-051` 原文**（那是架构产出，本单不碰）。
3. 硬边界：不改阈值 0.001/分母/双条件/抽查源/PM-088（那是 DS-DE-124/127 的事，本单不动）。

**验收**：`selfcheck_s5` 独立单测（可新增 `test_selfcheck_s5.py`）覆盖：本批全非空→PASS；含 5% 以上空→FAIL 并列出失败标的；历史 NULL 不稀释本批。

### 块 B（必做·Q4）：conflicts 落盘独立 JSON + 端到端验证

**动作**：
1. 在 `do_upsert` / `main` 中，当两源 `actual` 不一致（含一方 NULL）时，落盘独立 JSON 文件：
   - 路径：`data/slde090r/conflicts/conflicts_YYYYMMDD_HHMMSS.json`（按裁定；若实落代码已用其他路径，统一到此路径并在交付说明中注明）；
   - 每条字段：`code`、`report_period`、`old_actual`（东财值）、`new_actual`（CNINFO 值）、`source`（CNINFO/eastmoney）、`reason="date_mismatch"`、`ts`（ISO 秒级，东八区）、`run_id`；
   - run log 保留 `conflicts_count` 计数 + `conflicts_file` 文件名引用，详情全在独立文件。
2. **端到端验证（必须造 conflicts>0）**：手动构造一个东财≠CNINFO 的标的（或等待自然冲突），跑调度器，确认：
   - 生成 `conflicts_*.json` 且可读、可追溯、可机械校验；
   - run log 有 `conflicts_count`>0 + `conflicts_file` 引用；
   - 读回 JSON 字段与 run log 引用一致。

**验收**：交付 `full_run_receipt.json`，记录构造的冲突标的、生成的文件名、run log 计数、读回比对结果 PASS/FAIL。

### 块 C（不做·边界声明）

- 本单**不改** `data/底座-数据资产台账.json`（那是 Q1+Q2 的 DS-DE-128 事）、**不改** `裁定-DS-AR-054`/`裁定-DS-AR-051` 原文（R7、架构产出）、**不改** `de038_parity_check.py`（那是 DS-DE-127 事）。
- Q5 的 11-23 首跑放行前置是触发式任务，11-23 首跑后再做，本单不预造、不提前执行。
- 不判 gate（0/23），不触 OOS，不升 admission，不起子代理，不改索引主表。

---

## 三、硬边界

- **零写业务库**：仅改 `scripts/dsde118_disclosure_scheduler.py` + 新增验证文件；业务库全程 `mode=ro` 读取。
- **R7 只增不改**：脚本新增 S5/conflicts 代码，原有逻辑不删不改；裁定/复核报告原文不动。
- 不改调度阈值 0.001/分母/双条件过滤，不改抽查源四常量/PM-088/计划任务，不判 gate（0/23），不触 OOS，不升 admission，不起子代理，不改索引主表（DE 段回合自取）。

---

## 四、交付物与落点

1. `虚拟团队/流转/交付-DS-DE-129-调度器S5自检与conflicts落盘-AR054-Q3Q4-数据工程.md`：Q3/Q4 代码差异（L360 前后对比不适用，此处为新增函数+do_upsert 分支补全）、S5 单测结果、conflicts 端到端验证留痕。
2. `data/dsde129/`：`test_selfcheck_s5.py` + 结果、`full_run_receipt.json`、`conflicts_*.json` 验证样本、run log 片段。
3. 台账 DE 段自取回合号（前最大 DE-148 → 149，与 DS-DE-128 协调取号，**不改索引主表**）。

---

## 五、验收口径（PM 粗评）

- **数据到位**：`selfcheck_s5` 函数在位（≥95% 本批更新行，准入硬门）、`conflicts` 落盘分支在位（按裁定字段/路径/命名）、run log 有计数+文件名引用。
- **下游可用**：端到端验证 `conflicts>0` 跑通且读回一致（证明非恒真/硬编码）；S5 单测 PASS。Q5 的 11-23 首跑放行前置待 11-23 触发，本单不涉。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
