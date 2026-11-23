# 派单 · SL-DEV-019 · Alpha158 白名单 20 正式 IC 检验（策略线·开发）

> **发单**：守门人 | **日期**：2026-11-15
> **性质**：Step 3 正式 IC 检验（外部因子族解禁后的首轮正式评估；不计入探索性 SL-EXPLORE，单独计入 R6）
> **前置**：`解除令-Alpha158白名单20IC检验解禁-守门人.md`（2026-11-15 15:0x）+ `复核单-SL-QA-019-独立复核-SL-DEV-019-测试质量.md`（另立）
> **派单时间**：待写 | **台账回合**：SL-074

---

## 一、背景与依据

### （一）R6 §四.2 两道门已关
1. **第一道门（PM 独立复核）**：台账 **AR-023**（2026-11-14 13:3x，PM 独立复核实测五项全过：口径域判定 mtime / R6 判定落地 / §九 注记三处实测命中 / 零越界 src / 零越界库）+ 索引变更记录 **PM-198** + **PM-235** 文号指明 ✅。
2. **第二道门（用户拍板）**：用户 2026-11-15 选方案 A「先收口 SL-DEV-015 → 再对 Alpha158 白名单 20 做一轮只读 IC 检验 → 给干净结论」✅；11:4x 明确「等全量探索结果再做判断」（已满足）。

解禁令已签发，本单为解禁后首批正式执行动作。

### （二）白名单锁定不可改
`config/alpha158_subset_20.json`：**locked_at=2026-11-14 00:59:07**、成员 20 个、sha256=ff72621aea8cdc548aa5878cdaaa829a8948ecc76eb0ab6dbcdee4329631b6b3、`no_performance_basis=true`。**任何因结果不好看而替换成员均属违 R2**。

### （三）与探索性数据的关系
`data/sl-explore/alpha158_full_results.json`（SL-EXPLORE 产出）是**分布描述参考**，不是本单的输入证据。本单必须**独立重跑所有数字**——即使探索中 rolling_10_corr / price_0_vwap 已超 0.5，本单仍须复算。探索性 p 值分母 158、本单 p 值分母 20，阈值差异显著，不得借探索结果跳过复跑。

---

## 二、执行要求

### （一）环境隔离（关键）
1. **不共享路径**：本单产物落在 `data/sl-dev019/`，不与 `data/sl-dev013/`/`sl-dev014/`/`sl-dev015/`/`sl-explore/` 混用同一目录，防止缓存污染。
2. **复用同一 pipeline**：调用 `src/factors/` 下同一组函数（`cross_section.py` / `validation.py` / `preprocess.py`），但连接句柄各自独立。
3. **输出强制写新路径**：脚本中所有 output path 均为 `data/sl-dev019/*`。

### （二）执行动作
1. **事前锁定**（必须在任何 IC 计算前落盘）：
   - 新建 `data/sl-dev019/trials_ledger.json`，内容含：
     - `task` = "SL-DEV-019 · Alpha158 白名单 20 正式 IC 检验"
     - `locked_before_evaluation` = true
     - `n_factors` = 20（固定值，不允许增减）
     - `universe` = research_universe_v1 严格池（同 015，v1 截面无两融 ∩ 过滤）
     - `freq` = daily、`horizon` = h20、`as_of_max` = 2026-11-06（样本外封存）
     - `pipeline` = `src.factors.preprocess(JOINT_NEUTRALIZE fail-closed) + validation.cross_sectional_ic_one_period(min_n=30)`（与 013~015 同源实现，防口径漂移）
     - `caliber_deviations_registered` = ["v1 全 A 截面 ≠ 015 两融截面；纯量价因子不依赖两融数据，登记而非回避"]
     - `r6_ledger.counted` = true、`r6_ledger.trial_cells_before`=当前全局实值（读取 sl-dev018 末尾）、`trial_cells_after`=cells_before+20、`experiments_before`=`experiments_after`+1
     - `lock_clause` = "一旦写入，成员/门槛/网格/分母均不得修改；若脚本意外改变，触发异常退出并记录。后续引用须按 ≥20 分母重新多重校正并经守门人批准"
   - 写完后立即做 md5 存证。
2. **取生产库前指纹**：导出当前 `data/fusiontrader.db` 28 表逐表 md5（含 share_capital/daily_market_cap/stock_industry/concept_block/concept_membership 等）。
3. **独立重跑 IC 全流程**：复用 `prototype_sl013.py` 链（加载 hfq/池/因子/收益 → 预处理 JOINT_NEUTRALIZE → 截面 IC/t/p → 单调性 → 换手率），对 20 因子全部重算。
4. **事后比对验证**：
   - 写后对比注册表 md5 / 28 表行数不变（mode=ro 原则）。
   - 重跑产物 `combination_results.csv`（此处应为 per-factor summary，非组合）与探索数据仅作为参考对比（非验收依据，禁止用探索结果替代本单产出）。
5. **产出清单**：
   - `data/sl-dev019/alpha158_whitelist20_results.json`（每因子 IC/ICIR/t/p/单调性/换手率/n_valid/覆盖率）
   - `data/sl-dev019/alpha158_whitelist20_summary.csv`
   - `data/sl-dev019/trials_ledger.json`
   - `data/sl-dev019/fingerprint_before.json`
   - `data/sl-dev019/fingerprint_after.json`
   - `data/sl-dev019/run.log`（完整日志）

---

## 三、门禁（任一失败即停止，不得强行产出）

| # | 项 | 通过条件 | 失败处置 |
|---|---|---|---|
| M1 | 锁定脚本在首次读库前完成 md5 存证 | trials_ledger.json mtime 早于任何 IC 输出 | 拒跑，回退至本步 |
| M2 | 28 表 after vs before md5 逐条一致 | changed=[] | 如不一致→排查是否触碰生产库 |
| M3 | n_factors=20 未被修改 | registry rows = 185 且无新增 | 任何新增 → 打回重写 |
| M4 | 所有日期 ≤ 2026-11-06 | max(trade_date) 断言 | 超出=样本外泄漏，作废 |
| M5 | 失败期计数事前可追溯 | 各因子 fail_closed / degenerate / min_n 计数独立可验 | 任一项不一致=拒绝产出 |

---

## 四、R6 记账（激活前动态读回基准，完成后写回全局）

- 试验格数：当前格数 X → **X+20**（白名单 20 个各占 1 格）
- 族实验：第 Y 次 → **第 Y+1 次**
- Bonferroni 分母：由 X → X+20（本次仅计本单新增；已有自研 100 格仍有效并列）
- 分母口径注记：本单为「因子池规模」= 20，非「检验格数」网格；两口径并存，互不替代（见 SL-RED-002 任务 2）。

---

## 五、边界与红线

1. **只读生产库**：全程 mode=ro（或写前备份模式）；`data_source_registry` 不因本单更新。
2. **不改注册表状态**：20 个因子仍保持 `status=draft`；本单目的在出 IC 数据供决策，**不直接推进 active 状态切换**（需另走用户拍板+架构+PM+双源签字流程）。
3. **不判 gate**：本单产出仅供「白名单 20 的 IC 表现如何」判断；gate 判定权归守门人。
4. **外部因子族结论不得作策略结论**（R6 L92）。
5. **R11**：独立复核报告由测试/质量会话单独产出（见复核单 SL-QA-019）。

---

## 六、交付物对照

| 要求的交付物 | 落盘路径 |
|---|---|
| 交付件（首屏局限声明 + 检验结果 + 入围结论 + 零越权证明） | `交付-SL-DEV-019-Alpha158白名单20正式IC检验-开发.md` |
| 20 因子每个的 IC/ICIR/t/p/单调性/换手率 | `data/sl-dev019/alpha158_whitelist20_results.json` + `alpha158_whitelist20_summary.csv` |
| 事前锁定 trials_ledger | `data/sl-dev019/trials_ledger.json` |
| 前后指纹 | `fingerprint_before.json` + `fingerprint_after.json` |
| 全量日志 | `run.log` |
| 重跑脚本（如需他人复跑） | `prototype_sl019.py`（或等效，路径 `data/sl-dev019/`） |

**首屏强制声明（交付件第一项）**：
> **【状态】已交付 · 待真独立复核（测试/质量会话产出）**
> 本检验为 Alpha158 白名单 20 因子的正式 IC 评估，外部因子族身份不变——结论仅供参考，不构成 gate1 准入、不构成预注册、不改变注册表 draft/deprecated/active 状态。

---

## 七、提示词（会话正文提供，本文件不留全文）

> 开发：按 SL-DEV-019 派单执行 Alpha158 白名单 20 正式 IC 检验。要点：①前置试 trails_ledger.json 在任意 IC 计算之前落盘（M1 门禁）；②复用 sl-dev013 源码链路，独立建 data/sl-dev019/ 目录（避免缓存串用）；③v1 全 A 截面 = research_universe_v1（与 015 不同口径，本单不∩两融）；④重跑全部 20 个因子的 IC/ICIR/t/p/单调性/换手率，不挑有利者写进结果；⑤事后比对注册表 md5 未变、28 表 unchanged；⑥交付件首屏声明「外部因子族不视为策略结论」。交回后由真独立测试/质量会话 SL-QA-019 复核。

---

*派单 · 策略线守门人 · 2026-11-15 15:xx*
