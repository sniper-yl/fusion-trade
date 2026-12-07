# 派单：DS-DE-287 · 信号结果回填 + siglib UI 接线（原型 bt:siglib 图/pill，075 裁决落地）

> **单号**：DS-DE-287　**索引**：#590　**台账回合**：PM-1117（立单预取，DE 交付回合由开发取号）
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：新立单（2026-12-07 用户裁决「075 PASS 结案 + 另立数据层回填单」；075 粗评 R7 注记 B 层数据口径冲突的落地）
> **优先级**：P1（UI 原型对齐 + 信号结果可计算）

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DE-287 非白名单（pre_dispatch 三源=新单立单，已确认）
- [x] 索引实行已读：#590 原不存在；075（#589）在途待复核，本单为其 B 层数据缺口承接
- [x] 台账最新回合已读：PM-1116（075 粗评）；DE 交付回合并由数据工程会话取号（grep 自证）
- [x] **数据事实实测（PM 2026-12-07）**：
  - signals 表（`src/data/storage.py:113`）仅 8 列：id/ts/code/signal_type/confidence/trigger_factor/position_suggestion/source，**无 outcome / 前向收益 / 批次 / 信号价 / 现价列**；存量 315 行（/api/signals 默认取最新日 30 条）
  - **回填计算能力已存在**：`src/trades/logger.py:136 _calc_subsequent_returns(code,signal_date)` 返回 5/10 日前向收益（前复权口径，`apply_hfq` 跨除权窗口换算，R5 同基准，数据不足返回 None 不造数）+ `:161 _signal_price(code,signal_date)` 信号价（前复权收盘，R1 不造数）——本单**复用现有函数，不新造口径**
  - 原型 siglib（`ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html:561-583`）既定：①`bt:siglib` echarts 图（5日前向收益分布直方图，spec 第 192 行 6 图之一）②顶部 pill 筛选条（累计信号/方向 chips/批次/关联龙虎榜新闻/导出 CSV）③命中率统计（前向收益口径：5日命中率/平均5日收益/卖出正确率/卖飞率，第 1247 行 SG2）④信号台账 8 列（含 5日收益/结果/批次/现价）
- [x] 三源一致性确认：一致（新单）

> **派单人确认**：三源一致，数据层缺口与代码能力核实，同意派单。**PM · 2026-12-07**

---

## §一 任务目标

**补 signals 表结果回填 + 扩 schema + UI 接原型 siglib（bt:siglib 图 + pill 条），使信号库子页对齐原型前向收益口径，命中率可计算、不编造**：

**数据层（扩列 + 存量回填）**：
1. **signals 表扩列**（`src/data/storage.py` schema）：新增 `outcome`（结果：命中/未命中/未定，前向收益回填后判）/ `fwd_ret_5d` / `fwd_ret_10d`（前向收益，前复权口径）/ `signal_price`（信号价）/ `cur_price`（回填日现价）/ `batch`（批次，关联 LGB-T5 等，可空）/ `data_date`（回填基准日）。**仅扩列，不改既有 8 列、不动复权口径（AGENTS 硬规矩 11）**。
2. **存量 315 条回填**：对每条 signal（ts 为信号日）调 `_calc_subsequent_returns`（5/10 日前向）+ `_signal_price`，按前复权口径回填；**数据不足（后续 5 日无真实收盘/adj_factor NULL）一律填 NULL 不造数**（R1，与 `_calc_subsequent_returns` 返回 None 口径一致）；`outcome` 由前向收益 vs 命中阈值判（阈值口径须检索业界/项目既有定义后定，无依据标「未查证·待核」，禁拍脑袋）。
3. **回填触发**：明确回填时机（盘后定时任务 / 每日盘后对最新 signals 批回填，复用现有 timer 机制；是否挂 daily-chain 由数据工程裁定并登记）。

**UI 层（接原型 siglib，白名单 web/src）**：
4. **siglib 子页对齐原型**：`bt:siglib` echarts 图（5日前向收益分布直方图，图表实例对齐 spec 第 192 行 6 图）+ 顶部 pill 筛选条（累计信号/方向 chips/批次/关联/导出 CSV）+ 命中率统计 KPI（5日命中率/平均5日收益/卖出正确率/卖飞率，口径以回填后 signals 实算，无数据如实空态）+ 信号台账 8 列（日期/代码名称/方向/依据批次/信号价/现价/5日收益/结果，行点击→个股抽屉）。
5. **R-C1 口径**：confidence/trigger_factor/position_suggestion 研究结论字段**不上前台**（075 已守，本单保持）；前向收益/命中率为**事实字段**（回填真实数据）可展示。

**数据诚实约束**：
- 扩列走 `scripts/db_snapshot.py` 写库前快照（硬规矩 3）；回填只读计算 + 写库，禁编造；
- 前向收益/命中率为回填实算事实，数据不足 NULL 不填 0（缺失显示「—」，原型 §4.3 红线）；
- 批次关联：signals 表无 batch 列则回填时由 LGB 批次表 JOIN（如无批次表，batch 列留 NULL 如实，不硬凑）；
- 不动复权口径（R11 红线，前复权 apply_hfq 既有口径不引第三套）。

## §二 前单教训 → 本单硬化

- **075 教训（B 层）**：UI 接线不能脱离数据层前提——本单先补数据（扩列+回填）再接 UI，避免 075「库内无字段→命中率不可算」的如实空态死局；
- **复权口径（AGENTS 硬规矩 11 + 红线 R11）**：前向收益必须前复权（`_calc_subsequent_returns` 已用 apply_hfq），**禁引第三套复权口径**；
- **回填不造数**：`_calc_subsequent_returns` 数据不足返 None→回填 NULL，禁填 0 参与命中率统计（原型 §4.3）。

## §三 验收门槛

### §三-A 正向门槛
- [ ] signals 表扩列到位（outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch/data_date），既有 8 列不动
- [ ] 存量 315 条回填：有前向数据的填真实值、数据不足的填 NULL（抽样核验非造数）
- [ ] 命中率可计算：5日命中率/平均5日收益/卖出正确率/卖飞率 KPI 实算（NULL 不参统计）
- [ ] siglib 子页对齐原型：bt:siglib 图 + pill 条 + 8 列台账（Playwright 实测）
- [ ] 前端 `/api/signals` 或新增端点返回回填后字段，UI 消费真实数据
- [ ] 写库前 db_snapshot.py 快照留痕；md5 前后对照（扩列 DDL 不影响既有数据）
- [ ] build EXIT=0；取证 `data/dsde287/` 全非零 + 三必答

### §三-B 反例门槛
| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 数据不足硬填 0 / 编造命中率 | FAIL（禁造数，NULL 不参统计） |
| R2 | 前向收益用未复权价 / 引第三套口径 | FAIL（R11 红线，必须前复权） |
| R3 | 改既有 signals 8 列 / 改复权口径 | FAIL（仅扩列） |
| R4 | UI 照抄原型示意数字（SG2 种子随机值） | FAIL（原型数值是示意，须回填实算） |
| R5 | 跳过 db_snapshot.py 直接写库 | FAIL（硬规矩 3） |

## §四 结论分档

PASS / PASS_WITH_CAVEAT（个别回填数据不足如实 NULL）/ FAIL。

## §五 执行约束

- ❌ 仅扩列，不改既有 8 列、不动复权口径（前复权 apply_hfq）
- ❌ 禁造数：前向收益/命中率回填实算，数据不足 NULL，不填 0、不抄原型示意值
- ❌ 写库前必走 `scripts/db_snapshot.py`（禁 cp/shutil.copy2）；分钟线库（82G）禁全表扫
- ❌ R-C1：confidence/trigger_factor/position_suggestion 研究结论字段不上前台
- ❌ 不碰在办 075 的库副本；不动 074/075 已落的视图分支结构（本单只接 siglib 数据）
- ❌ 回填时机若挂 timer，窗口避让 20:00~21:30 主链时段（dsde155 等）

## §六 交付物与取证

- `交付-DS-DE-287-信号结果回填与UI接线-数据工程.md`（首行「# 交付：DS-DE-287」，三必答 + 扩列/回填/UI 各段实测）
- 取证 `data/dsde287/`（扩列后 schema、回填抽样、md5 前后、siglib 子页截图、命中率实算）
- 台账取号：DE 段下一可用号（落盘前 grep 自证，勿沿用 PM 预取）

## §七 零越权边界

- 白名单：`src/data/storage.py`（signals 扩列）、`src/signals/`（回填逻辑，复用 logger.py 现有函数）、`web/src/`（siglib UI 接线）、`web/server.py`（signals 端点补字段）、`data/dsde287/`
- 禁碰：复权口径、分钟线库全表扫、既有 signals 8 列、074/075 视图分支结构、研究结论字段上前台

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派**（数据层扩列+回填，预取 **DS-QA-236**）→ 结案评审 → 结案 → git。

> **与 075 关系**：本单是 075 粗评 R7 注记 B 层（数据口径冲突）的承接单。075 按派单范围（UI 接库内既有字段）PASS 结案，**不留 siglib 原型对齐尾巴**；siglib 原型对齐（bt:siglib 图 + 命中率可算）由本单兑现。两单独立，075 结案不依赖本单。

## §九 依据

- 用户 2026-12-07 裁决「075 PASS 结案 + 另立数据层回填单」
- 075 粗评 R7 注记（`粗评-DS-DEV-075-UI数据接线-PM.md` §三）：siglib 原型对照两层分离裁决
- `src/trades/logger.py:136/161`（_calc_subsequent_returns / _signal_price 既有回填能力）
- 原型 siglib 既定结构（`ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html:561-583` + spec 第 192/1247 行）

## §十 Git 结案提交锁定

### ① 归属线：☑ 协调线（结案人=PM）　### ② 预取编号：结案 **PM-1118**（PM-1117 已用于 075 结案，顺延）
### ③ 结案判据
- [ ] §三-A 七项全 ☑（扩列+回填实算+UI 对齐原型）
- [ ] §三-B R1~R5 全过
- [ ] R11（DS-QA-236）PASS/以上
- **结案判定**：☐ 全部通过 → 结案放行提交
### ④ 交付物文件边界
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | src/data/storage.py（signals 扩列） | 修改 |
| 2 | src/signals/（回填逻辑，复用 logger.py） | 修改/新增 |
| 3 | web/server.py（signals 端点补字段） | 修改 |
| 4 | web/src/（siglib UI 接线） | 修改 |
| 5 | 虚拟团队/流转/交付-DS-DE-287-*.md | 新增 |

---

*PM 派单 · 2026-12-07 · DS-DE-287 · #590（信号结果回填 + siglib UI 接线，075 裁决落地）*
