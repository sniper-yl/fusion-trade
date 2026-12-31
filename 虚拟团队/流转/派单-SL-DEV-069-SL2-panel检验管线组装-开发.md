---
conflict:
  writes_tables: []
  reads_tables: [stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_industry, concept_membership, stock_st_history, trade_calendar, factor_validation_results, custom_factor_registry, factor_pool_scale]
  external_source: ""
  workspace_paths: [src/factors/, scripts/sl2_panel_screen.py, tests/, web/src/components/DashboardView.tsx, web/server.py]
  # 2026-12-31 用户指令：742 与 069.2 并行推进 → parallel_ok 改 true（原 false，跨线临时放行由守门人复核提交）
  parallel_ok: true
---

# 派单：SL-DEV-069 · SL-2 panel 检验管线组装 · 开发

> **单号**：SL-DEV-069（策略线 #5099）｜**台账回合**：SL-479（立单回合）｜**立单**：2026-12-31
> **派发角色**：策略线守门人　**承接角色**：开发（DEV / dev，自流转票盘认领）
> **任务性质**：代码实现单（panel 检验管线组装 + 附带 Dashboard 旧文案清理），非研究试验
> **优先级**：P1（新单，非返工）
> **状态：已派发（SL-480，2026-12-31 策略线守门人派发）**——用户经 PM 跨线知会（2026-12-31，PM-1797 补记）指示放行：系统线 `DS-DEV-741`（#773）已结案（PM-1797，提交 `faf3f08d`/`ccd37971`），前置满足。索引 `#5099` 状态「暂缓」→「已派发」，已按 §十一 建卡出票（`create --index-row 5099 --task-id SL-DEV-069 --role DEV` → 票 `SL-DEV-069.1` 开发）。原立单缓派说明：用户 2026-12-31 指示本单先立派单件并登记索引、暂不派执行，等系统线 `DS-DEV-741` 结案后由用户通知再派——现已放行。提示词按 `纲领/05-公共条款.md` §一 在会话正文附（本文件不落提示词）。
> **R11**：适用（有代码改动 / 阈值判据落地）；待本单交付、守门人受理与粗评 PASS 后**另取 `SL-QA-*` 号**独立派发（不预取）。
> **依据**：用户 2026-12-31 指令；`虚拟团队/流转/顾问规格-策略线下一步-SL3止血SL2管线SL4席位轴-MUSE.md` 步 3；`虚拟团队/流转/规格拆解-SL2-panel检验管线-守门人.md` 包 A–E；`裁定-SL-AR-042-检验管线口径裁定-架构.md`（SL-1）；`裁定-SL-AR-042-A5成本参数确认-守门人.md`。

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `echo y \| ./scripts/pre_dispatch_check.sh SL-DEV-069` | 非白名单 | 守门人 / 2026-12-31 |
| 读索引实行 | 读 `00-任务闭环索引.md` 策略线任务表尾部（#5095–#5098） | #5095 SL-DEV-067 结案、#5096 SL-QA-165 结案、#5097 SL-DEV-068 已撤销、#5098 SL-DE-155 已派发（在途）；策略线无同主题在办 SL-DEV 单；新增 #5099 本单（暂缓） | 守门人 / 2026-12-31 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md` | 末 SL 回合 SL-477（SL-DE-155 已派发 / SL-DEV-068 撤销）；SL-478 已被 SL-DE-155 预取锁为结案号 → 本立单回合取 **SL-479** | 守门人 / 2026-12-31 |
| 读交付件/报告 mtime | 新单无历史交付件 | 不适用（新立） | 守门人 / 2026-12-31 |
| 三源一致性 | 索引 / 台账 / 实物 | ☑ 一致（新单三源皆空，同步落 SL-479） | 守门人 / 2026-12-31 |
| hm_map 专项 | 不涉及 | 不适用 | 守门人 / 2026-12-31 |

### 取件指纹（G-4，机出）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/顾问规格-策略线下一步-SL3止血SL2管线SL4席位轴-MUSE.md` | 6059 | 1798511933 | `619ff63e15720ed54903209d88c9bbfe` |
| `虚拟团队/流转/规格拆解-SL2-panel检验管线-守门人.md` | 6314 | 1798564412 | `db32eec8d7a5b78ea1ebed26f126702a` |
| `虚拟团队/流转/裁定-SL-AR-042-检验管线口径裁定-架构.md` | 32186 | 1798438103 | `d010fb78baf12a899945324b3861e0cf` |
| `虚拟团队/流转/裁定-SL-AR-042-A5成本参数确认-守门人.md` | 3996 | 1798442833 | `3bc4fbae6e7b79baba1270a1252fb28b` |
| `虚拟团队/纲领/03-开发规范.md` | 38966 | 1798538322 | `532eb6f8b57c7fd47fbbeacb9eb4fbdb` |
| `虚拟团队/纲领/04-红线与约束.md` | 26513 | 1795810823 | `b7fbb5e7d17636c1344783c2f8d737f9` |

## §零 前置状态核实确认

- ☑ 白名单检查通过（非白名单）。
- ☑ 索引实行已读，策略线尾部无同主题在办单（#5098 为数据工程分钟线归档单，与本单无重叠）。
- ☑ 台账最新回合已读；本立单回合 SL-479（避开 SL-DE-155 预取的 SL-478）。
- ☑ 三源一致；本单为**暂缓**（未派执行）：不建卡、不出票、不写 `wakeup`、不占 dev 通道。
- ☑ 冲突标注（SYS-10）：`writes_tables: []`（**零写生产库**）、`reads_tables` 见文首、`external_source: ""`、`parallel_ok: true`（原 false；2026-12-31 用户指令 742 与 069.2 并行推进，SYS-11 灰度 dev 上限 2；守门人 SL-484 复核：`conflict_check.py check` PASS、`conflict_check.py pair 742/069` 判「两单无冲突，可并行」——表/外部源/路径均不重叠，742 改 `orchestrator/v1/*`+`scripts/queue_monitor.py`、本单改 `src/factors/`+`tests/`+`web/*`，各在 `.worktrees/<单号>` 独立施工）。
- ☑ 取件指纹（G-4）：见上表，立单后以 `.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid SL-DEV-069` 机核 PASS。

## §一 任务目标

按顾问规格步 3 与规格拆解包 B/C/D，把 **panel 检验管线**从空壳组装成可复跑、可对拍、可审计的检验链路，完成 450 库因子 + 23 指标的**一次性过筛**并产出**第一份可信因子清单**（过门槛与淘汰均登记）；顺带清理 Dashboard 中残留的旧「未校准」口径文案。

### 1. panel 截面引擎补完（包 B）
- 以 `src/factors/panel_engine.py` 为唯一入口（现 253 行，仅旧接口兼容层），补完按实际交易日的截面构造；接 `src/factors/preprocess.py` 四步预处理（去极值 → 行业中性化 → 市值中性化 → zscore，顺序与参数按配置显式声明），原值/掩码/处理值可追踪。
- 与 `src/factors/cross_section.py` 统一截面结构；沿用既有硬约束：`xs=None` 退化产物必须标注 `degraded_xs` 且**不得进任何门**。
- 不另建一次性流水线；通用逻辑归 `src/factors/`。

### 2. 检验、执行成本与校正接线（包 C）
按 `裁定-SL-AR-042-检验管线口径裁定-架构.md` 写死口径落地（不得改门槛值）：
- **方向翻转**：仅当 IC 与 RankIC **同为负且同号**、`|RankIC| ≥ 0.03`、经济学可反向解释三条件同时满足才允许；翻转＝乘以 −1 后**同截面同一样本整体重算**（禁逐期取绝对值）；翻转视为新因子走预注册并 `m += 1` 格。
- **门槛**：G1 `IC ≥ 0.03 且 RankIC ≥ 0.03`（双门、不取绝对值）；G2 年化 ICIR ≥ 0.5（`ICIR_ann = ICIR_period × √P`）；G3 `|t| ≥ 2` 且重叠样本须 `T_eff = T/H` 或 Newey-West 折减；G5 货币收益门；G6 `decay ≥ 0.5` 窗口按交易日定义；单调性只诊断不卡。
- **标签与时序**：t 收盘定稿 → t+1 开盘入场 → t+1+H 开盘退场；不可成交按裁定最多顺延 2 个交易日，逾期弃单留痕；统计标签与可执行收益分列，禁止 t 收盘→t+H 收盘。
- **成本模型**：新建 `src/factors/cost_model.py`，参数以 `裁定-SL-AR-042-A5成本参数确认-守门人.md` 为准：佣金万 2.5、每笔最低 5 元（临界 notional = 20,000 元）、印花税卖出单边 5bp、过户费双边各 0.1bp、滑点 10/20bp 两档；G5 `net_ret = gross_ret − turnover × C / 10000`，**不得用 IC 减费用**。
- **多元校正**：接 `src/factors/testing.py`、`deflated_sharpe.py`；m 唯一来源＝`data/trials_ledger.json` 的 `r6_ledger.trial_cells`（现行 170），`m = m_cum + m_batch`（本批预注册格数），`α_Bonf = 0.05/m`，Bonferroni one-step 为主判、Holm/BH 仅诊断；**缺账本拒跑**；m 口径变更须用户裁定。
- 回归对照（SL-1 §七 验收算例）：F-1 `m_intraday_rev_20d` 应过（IC/RankIC 0.0357/0.0729，ICIR_ann≈1.72，非重叠 t≈2.34）、F-6 `m_amihud_20d` 应过（0.0316/0.0527，ICIR_ann≈2.28，非重叠 t≈3.11）、`limit_streak` 应被 RankIC 否决（IC +0.0361 / RankIC −0.0011，异号，按 G1 双门否决、不得翻转救活）。**不符先查管线实现（样本/频率/时点/重叠折减），不得改预期、不得回改门槛去凑**；F-1 非重叠 t < 2 须如实记「未过 G3」。

### 3. PIT 数据接入
- 候选池：`universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)` 双表取交，默认排除北交所；日频快照缺失标 pending（禁伪日频补齐）。
- 可交易性：`stock_tradability` 逐日停牌/涨跌停买卖方向/零成交过滤；`stock_st_history` ST 段照实（`sz.000078` 来源与价格行为差异 caveat 原样保留，不得以主源覆盖）。
- 复权：只用 `stock_daily.adj_factor` 比值单一口径（核 `level_tag`），**不引入第三套复权**。
- 概念/行业：走 `src/data/pit_snapshot.py` 的 step-function 选择器取当时可知快照（落实存量前视清单 A1/A2），无过去可用行标缺失、不挪用未来值。

### 4. 全量过筛与结果清单（包 D）
- 覆盖 450 库因子 + 23 指标的原始名册（含去重映射、剔重前后数量、可计算/不可计算原因）。
- **前置冻结**：全量 IS 过筛前须由守门人先出预注册（唯一批次、正式格数 `m_batch`、预算、代号），**未出预注册/未冻结前不得跑全量过筛**；冻结后不得加格。
- 结果先出**可审查清单**（JSON + markdown），逐因子列：原名/去重映射、方向、样本数、IC、RankIC、年化 ICIR、t/校正显著性、换手、毛/净收益、衰减、相关性、各门结论与淘汰理由；**通过清单与淘汰清单并列，淘汰也登记（防复活）**。
- **全量过筛无因子过门槛：如实报告，不降门槛、不凑数、不放宽**（用户 2026-12-31 明确）。
- 本单 `writes_tables: []`：**不写生产库、不写准入/登记表**；正式登记（`factor_validation_results` 等）另单明示授权后由守门人/数据工程执行；产物落 `data/sl2/`（不入 git）。

### 5. Dashboard 旧「未校准」文案残留清理（顺手项）
- 现状（实测）：`web/src/components/DashboardView.tsx:685` 仍用旧文案 `<Tag color="warning">未验证 · 仅供研究参考</Tag>`；`web/server.py:3445` 文档串仍写「页面固定「未验证 · 仅供研究参考」」。
- 目标：改为全系统统一新文案「未校准，仅供研究」——引用唯一常量（`web/src/copy.ts` / `web/src/api.ts` 的 `UNVERIFIED`；后端 `web/server.py:52` `UNVERIFIED` / `src/selection/engine.py:29` `UNVERIFIED_TEXT`），不再硬编码旧串；旧串在源码中 0 残留（附 `grep -rn` 命令与输出）。
- 范围仅 `DashboardView.tsx` 该 Tag 与 `web/server.py` 该处文档串；**不得改其他现行文案**（如 `web/src/copy.ts:6`「本页所有内容与数值均未校准（未验证）…」为现行声明、不动）；不得动 `web/src/api.ts` / `copy.ts` 常量值。
- **禁在主仓执行 `npm run build` / 不覆盖 `web/dist`**（AGENTS「不要做」/ `纲领/03-开发规范.md` §八 约束 2）；现网产物由 PM 受理后构建。
- 附回归测试（断言 Dashboard 源码不再含旧串、含统一常量引用）。

## §二 针对性硬化

| 历史坑 | 本单硬化 |
|---|---|
| `xs=None` 退化产物冒充截面（SL-AR-007 约束） | `degraded_xs` 标记必须在产物中可见；带标记产物不得进入任何门槛判定 |
| 门槛被结果倒逼修改（拟合历史） | 门槛与预期在派单与预注册中写死；回归不符只查管线；改预期＝直接 FAIL |
| 分母漂移（把 135 / 172 / 454 当本批分母） | m 只从 `data/trials_ledger.json` `r6_ledger.trial_cells` 读；`m = m_cum + m_batch`；旧分母引用即判错 |
| 未预注册就调参/批量试跑 | 全量过筛必须先有守门人预注册并冻结格数；未冻结不得起跑 |
| 自报结论、无命令输出 | 证据须带真实命令 + 输出 + rc；rc 非 0 无正当说明按证据无效（05 §六） |
| 一次性脚本散落、口径不可复跑 | 入口固定 `scripts/sl2_panel_screen.py` + `src/factors/`；固定种子、版本、快照时点，同输入同输出 |
| 越界写库 / 全表扫 | 连接一律只读 URI（`mode=ro`）；零 `INSERT/UPDATE/DELETE/REPLACE` 生产库代码；禁无日期条件 `COUNT(*)` |
| 文案改动误伤现行文案 / 误构建 | 只改旧串两处 + 补测试；不动 `copy.ts:6`；禁 `npm run build` |

## §二-B 备份范围

不适用。`writes_tables: []`——零写生产库、不建表、不建快照；仅只读查询与仓库内代码/测试/文档产出。

## §三 验收门槛

### §三-A 正向门槛（A1–A9，全部满足才准交付）

- [ ] **A1 已知因子回归符合 SL-1 预期**：复跑 SL-1 验收算例，输出预期/实值/原因逐门对照表：
  - F-1 `m_intraday_rev_20d` **应过**（IC 0.0357 / RankIC 0.0729；ICIR_ann≈1.72；G3 非重叠 t≈2.34 边际过）；
  - F-6 `m_amihud_20d` **应过**（0.0316 / 0.0527；ICIR_ann≈2.28；非重叠 t≈3.11）；
  - `limit_streak` **应被 G1 RankIC 否决**（IC +0.0361 / RankIC −0.0011 异号；不得翻转、不得以 G2/G3 过而救活）。
  - **不符先查管线实现（样本范围/频率/时点/重叠折减），不得改预期、不得回改门槛迁就结果**；F-1 非重叠 t < 2 时如实记「未过 G3」。
- [ ] **A2 全量过筛完成与清单产出**：450 库因子 + 23 指标原始名册全覆盖（含去重映射、可计算/不可计算原因、样本进出计数）；通过清单与淘汰清单并列，逐因子列 IC、RankIC、年化 ICIR、t/校正显著性、换手、毛/净收益、衰减、相关性、各门结论与淘汰理由；**无因子过门槛时如实报告，不降门槛**。
- [ ] **A3 管线可复跑**：同输入、同代码、同配置、同种子、同快照时点两次运行逐值一致（附两次产物 MD5/哈希对拍）。
- [ ] **A4 截面日期对齐**：t 收盘定稿 → t+1 开盘入 → t+1+H 开盘出；不可成交顺延 ≤2 交易日、逾期弃单留痕；统计标签与可执行收益分列（给对拍证据，不接受自报）。
- [ ] **A5 PIT 池与可交易性接入**：双表取交 + 默认排除北交所；`stock_tradability` 逐日过滤（停牌/涨跌停/零成交）；`stock_st_history` 含 `sz.000078` caveat 保留；`adj_factor` 单一复权口径；概念行业经 `pit_snapshot.py` 选择器（含无可用快照标缺失的反例）。
- [ ] **A6 成本模型**：参数按 A5 确认件（万 2.5 / 最低 5 元 / 卖 5bp 印花税 / 双边 0.1bp 过户 / 滑点 10·20bp 两档）；G5 用货币净收益，禁用 IC 减费用；最低佣金临界 notional=20,000 元对拍。
- [ ] **A7 多重检验校正**：m 读自 `data/trials_ledger.json`（现行 `trial_cells=170`）+ 本批预注册 `m_batch`，`α_Bonf = 0.05/m`；Bonferroni 主判、Holm/BH 诊断；缺账本拒跑。
- [ ] **A8 Dashboard 旧文案清理**：`web/src/components/DashboardView.tsx:685` 旧 Tag 改为引用统一新文案常量；`web/server.py:3445` 文档串同步；源码 `grep -rn "未验证 · 仅供研究参考"` 0 命中（附命令+输出）；新增/更新测试通过；**未执行 `npm run build`、未改 `web/dist`**。
- [ ] **A9 证据齐全**：A1–A8 每项附真实命令 + 实际输出 + rc；交付件含七列 `## Evidence Matrix`（含 `解释器` 行，`.venv/bin/python` 实测 3.14.x 版本号）与三必答声明；覆盖范围与未覆盖范围均写明。

### §三-B 反例门槛（R1–R6，须给出命令 + 输出 + 预期 rc/异常）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 构造含未来信息（`snapshot_date > t` 的行业/概念快照、事后成分股）的截面输入 | 必须拒绝使用未来行/置缺失并留痕（fail-closed），不得静默取未来快照 |
| R2 | 对 IC 与 RankIC 异号的因子（如 `limit_streak`）调用方向翻转入口；或用逐期 `mean(\|IC_t\|)` 路径 | 翻转入口必须拒绝（异号禁翻）；绝对值路径不存在或报错 |
| R3 | 清空/缺失 `data/trials_ledger.json` 后跑校正入口；`m_batch` 超过预注册冻结格数或未预注册即跑全量 | 校正入口 fail-closed `rc≠0`；未冻结/超格数必须拒绝起跑 |
| R4 | 尝试对生产库执行无 `trade_date` 条件全表 `COUNT(*)`；静态扫描任何对生产库的 `INSERT/UPDATE/DELETE/REPLACE` | 代码路径不存在或拒绝；静态检查 0 命中，实际连接为只读 `mode=ro` |
| R5 | 构造停牌/涨跌停/零成交/退市日的不可成交样本 | 不得计入可成交收益；按顺延 ≤2 交易日 / 逾期弃单处理并留痕 |
| R6 | 构造旧文案残留（源码 grep 旧串）或试图调用 `npm run build` 覆盖 `web/dist` | 文案门禁失败即不通过；`web/dist` 未变更（`git status` 证明） |

**判定**：A1–A9 全过且 R1–R6 全部有真实运行证据；任一未验 = 交付不完整。

## §四 结论分档

- **PASS**：A1–A9 全过、R1–R6 全有真实证据且 rc 符合预期。
- **PASS_WITH_CAVEAT**：仅非阻断性附注（须守门人裁定采纳）；**涉及 A1 回归预期不符、A2 降门槛/漏项、A5 池与可交易性口径、A7 m 口径的一律不得归 CAVEAT 放行**。
- **FAIL**：任一硬门槛未过、回归不符被改预期、预注册前起跑全量、越界写库、触碰红线。

## §五 执行约束

- **Python 解释器硬约束**：一切 Python 调用写 `.venv/bin/python`，禁裸 `python` / `python3`；禁升系统 Python（不 `apt`、不改软链、不 `update-alternatives`）。
- **零写生产库**：`writes_tables: []`；连接一律只读 URI；禁全表扫（无日期条件 `COUNT(*)`）。
- **预注册前置**：全量 IS 过筛必须在守门人预注册（冻结 `m_batch` 与代号）之后跑；冻结后不加格；失败/淘汰结果保留、不得反复试跑择优。
- **不消耗 OOS**：样本外数据已使用 1 次并锁定，本单**禁触碰 OOS**；阶段 1 不放行、gate 不放行、UI 解冻不在本单。
- **范围**：只改 §十④ 文件边界内文件；不碰 `data/` 生产库、`config/` 生产配置（除本单声明外）、`虚拟团队/` 台账/索引/流水/他人派单/交付文件；不代签、不写复核报告、不改纲领。
- **Git**：禁 `git add .` / `git add -A`、禁 `git commit` / `git push`（结案提交由守门人执行）；worktree 如需创建须在 `.worktrees/SL-DEV-069`（见 05 §十一）。
- **前端**：禁在主仓 `npm run build`（不覆盖现网 `web/dist`）。
- **单号归属**（05 §八）：本单号段 `SL-DEV-*` 属开发，非开发角色收到提示词须拒执行退回。

## §六 交付物与取证

- 交付件：`_queue/outbox/SL-DEV-069.<attempt>/`（交付件首行 `# 交付：SL-DEV-069`、三必答声明、`## Evidence Matrix` 七列含 `解释器` 行）+ `交付-SL-DEV-069-<简称>-开发.md` 同时落 `虚拟团队/流转/`（供守门人受理/粗评）；`patch-SL-DEV-069.patch`（仅本单改动）。
- 证据目录：`虚拟团队/流转/_evidence/SL-DEV-069/`（命令输出、对拍 JSON、回归对照表、文案 grep 输出）；产物大文件放 `data/sl2/`（不入 git）。
- 回执：`orchestrator/v1/sessions/dev/DONE_SL-DEV-069.md`（front-matter `task_id / stage: <票面实值，禁写 done> / role: dev / status: done`）；段回执 `DONE_SL-DEV-069.p<k>.md`（§十五）。
- 证据自检（05 §六）：证据文件含实际运行输出（命令 + 真实 stdout/stderr + rc）；`rc` 非 0 无正当说明＝证据无效。

## §七 零越权边界

- 不写生产库、不写准入/登记表、不跑正式 gate1、不判 `admitted`、不触 OOS、不消耗未预注册试验格。
- 不代裁口径：遇口径歧义/需改门槛/需改 m 公式 → **停手报守门人**（口径新裁定另立 `SL-AR-*` 单），不得自行选值。
- 不改 `虚拟团队/纲领/`、台账、索引、流水、他单派单/交付/复核文件；不改 `web/dist`。
- 不把「组装完成」自行解读为阶段 1 放行或 UI 解冻。

## §八 后续流程

正式派发（用户通知且 DS-DEV-741 结案后，本单 `暂缓 → 已派发` 并建卡出票）→ 开发执行（§十五 分段）→ seal 交付 → 守门人受理 → 粗评（亲跑 A1–A8 回归算例与 R1–R6、只读核库、文案 grep、patch 范围核）→ 粗评 PASS 后另取 `SL-QA-*` 派 R11 → 独立复核 PASS → 守门人结案评审 → 策略线结案提交。阶段 1 不放行、UI 解冻不在本单结论内。

## §九 依据与业界对照

- 用户 2026-12-31 指令：「立 SL-2 panel 管线组装单：按顾问规格《策略线下一步-SL3止血SL2管线SL4席位轴》拆派单件登记索引，暂不派执行，等 DS-DEV-741 结案后我通知再派。验收硬指标照规格：已知因子回归符合 SL-1 预期（F-1/F-6 应过、limit_streak 应被 RankIC 否决），不符先查管线不改预期；全量过筛无因子过门槛如实报告不降门槛。Dashboard 旧“未校准”文案残留顺手清。」
- `虚拟团队/流转/顾问规格-策略线下一步-SL3止血SL2管线SL4席位轴-MUSE.md` 步 3（目标/内容/验收硬指标/红线/冲突标注）。
- `虚拟团队/流转/规格拆解-SL2-panel检验管线-守门人.md` 包 A–E（前置、不能在实现时重选的口径、每包 R11）。
- `裁定-SL-AR-042-检验管线口径裁定-架构.md`（方向翻转、门槛、成本量纲、多重检验、截面日期对齐、PIT 双表；§七 回归算例表）与 `裁定-SL-AR-042-A5成本参数确认-守门人.md`。
- 业界参照【适配】：Qlib report 文档区分 IC 与 RankIC 口径（已写入拆解件）；沿用 SL-AR-042 已裁定检验体系，不借组装改门槛。

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☐ 协调线（结案人=PM）　☑ 策略线（结案人=守门人）　☐ 跨线待用户裁 |
| 判定依据 | 用户直接向策略线守门人下达立单指令；策略线 5xxx 段、SL-DEV 单、守门人派单/粗评/派 R11/结案；Dashboard 文案仅 2 处文案清理，跨到 web/ 但属策略线单附带范围（不改功能逻辑），立单同步 PM 知悉 |
| 若跨线待裁 | 不适用（线别锁定策略线）；涉及系统线共用文件 `web/server.py` 仅 1 行文档串，结案提交随本单入库前知会 PM |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | SL-477（立单回合占 **SL-479**，SL-478 已被 SL-DE-155 预取锁为结案号，按「只增不复用」跳过） |
| 预取结案编号 | `SL-480`（若结案前台账出现 SL-480 或更高号，重取当前最大+1 并在结案件注明漂移） |
| 锁定时点 | 2026-12-31（SL-479 立单时锁定） |

### ③ 结案判据
- [ ] 判据 1：A1 已知因子回归符合 SL-1 预期（F-1/F-6 应过、limit_streak 被 RankIC 否决；不符已查管线且未改预期）。
- [ ] 判据 2：A2–A7 全过（全量过筛清单与淘汰清单、可复跑、截面时序、PIT 池/可交易性、成本模型、多重校正 m 来源正确；无因子过门槛已如实报告）。
- [ ] 判据 3：A8 Dashboard 旧文案 0 残留（未构建 dist）+ A9 证据齐全 + R1–R6 全有真实命令输出，零写库红线零触碰。
- [ ] 独立复核/对拍：`SL-QA-*` R11 独立复核报告 **PASS/PASS_WITH_CAVEAT**　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交　☐ 未通过 → 不结案，退回/返工

### ④ 交付物文件边界（结案 commit 时**只 add 这些**，禁 `add .` / `add -A`）

| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `src/factors/panel_engine.py` | 修改 | ☑ 属本单 |
| 2 | `src/factors/preprocess.py` | 修改（如接学历口径需要；不改既有四步语义） | ☑ 属本单 |
| 3 | `src/factors/testing.py` | 修改（SL-1 校正口径落地范围） | ☑ 属本单 |
| 4 | `src/factors/validation.py` | 修改（SL-1 门槛/时序口径落地范围；不改门槛值迁就结果） | ☑ 属本单 |
| 5 | `src/factors/deflated_sharpe.py` | 修改（m 唯一来源与校正入口接入范围） | ☑ 属本单 |
| 6 | `src/factors/cost_model.py` | 新增（A5 成本参数） | ☑ 属本单 |
| 7 | `src/factors/pit_filters.py`（或经守门人同意的命名） | 新增（PIT 双表交集/可交易性/复权/概念 as-of 过滤） | ☑ 属本单 |
| 8 | `scripts/sl2_panel_screen.py` | 新增（过筛唯一入口） | ☑ 属本单 |
| 9 | `tests/test_sl2_*.py` | 新增 | ☑ 属本单 |
| 10 | `web/src/components/DashboardView.tsx` | 修改（仅 :685 Tag 文案→统一常量） | ☑ 属本单 |
| 11 | `web/server.py` | 修改（仅 :3445 文档串旧文案） | ☑ 属本单 |

> 除上表代码文件外，结案 commit 另由守门人按惯例一并提交流转治理文件（台账/索引/流水/本单派单、粗评、交付、复核报告、patch 等文档件）；`web/dist`、`data/`、证据大文件不入 git。

## §十五 长单分段封章与续跑计划（预计执行墙钟 > 1 小时，正式派发后适用）

按 `scripts/dispatch_template.md` §十五 执行 **4 段**（每段产出落盘可续跑，段回执 `DONE_SL-DEV-069.p<k>.md`，整单终封仍走完整交付）：

1. **段 1/4：panel 截面引擎 + 预处理接线 + Dashboard 旧文案清理 + 单测**
   - 产出：`src/factors/panel_engine.py` 补完、`preprocess.py` 接线、`DashboardView.tsx`/`web/server.py` 文案改、单测全绿。
2. **段 2/4：检验/成本/校正接线 + SL-1 回归算例对拍**
   - 产出：`testing.py`/`validation.py`/`deflated_sharpe.py`/`cost_model.py`/`pit_filters.py` 接入；A1 回归表（F-1/F-6/limit_streak 逐门预期 vs 实值）；R1–R3 反例。
3. **段 3/4：预注册冻结后全量过筛 + 审查清单与产物**
   - 前置：守门人已出预注册并冻结 `m_batch`；产出 `scripts/sl2_panel_screen.py` 过筛清单 JSON/markdown（通过 + 淘汰）、R4–R5 反例、可复跑哈希对拍。
4. **段 4/4：证据归档 + 交付件/patch + outbox 终封 seal**
   - 产出：证据目录、七列 Evidence Matrix、三必答、`patch-SL-DEV-069.patch`、`outbox/SL-DEV-069.<attempt>/` 终封 `seal`、`DONE_SL-DEV-069.md`。

---

*策略线守门人 派单 · 2026-12-31 · SL-DEV-069（#5099，台账立单回合 SL-479，暂缓·未派执行；等 DS-DEV-741 结案后用户通知再派）*

---

## §十六 返工指令（R11 FAIL 打回，SL-493 · 2026-12-31）

> 触发：R11 独立复核 `SL-QA-167`（#5101）结论 **FAIL**（复核报告 19,598 B / MD5 `c6000eedc245200b533a72a73f63614c`，C1–C5/C8–C11 PASS，**C6/C7/C12 FAIL**）。本单 `SL-DEV-069` 回到「执行中」，原交付方（开发）重走 ④→⑤，返工交付 `attempt 4`。**必改项 3 条（阻塞，缺一不可结案）**：

### B1（C7 / A5 PIT 候选池与可交易性口径未落地）——必改

- 候选池必须实现派单 §四 A5 要求的双表取交：`universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)`（全 patch grep 0 命中）。
- `src/factors/pit_filters.py::pit_universe` 现查 `stock_tradability` ∩ `stock_st_history`，与 A5 不符，且无任何管线/入口调用点（仅单测调用）→ 改为双表取交并接入 `panel_engine.load_universe` 真实路径；`load_universe` 不得再查非 PIT `universe_snapshot`。
- 补齐：`stock_tradability` 零成交过滤落码；`sz.000078` caveat 由 docstring 改为代码级保留/标注；行业取数走 `pit_snapshot.py` 时点选择器（禁 `stock_industry` 全表无时点过滤）。
- 必证：给出双表取交、零成交剔除、行业 as-of 的真实运行证据（命令+输出+rc），单测覆盖上述路径（现 23 项未覆盖）。

### B2（C7 / A5 复权口径错误并引入第三套）——必改

- `src/factors/panel_engine.py::_apply_adj` 现为 `np.cumprod(adj) / last`，对累积 `adj_factor` 再累乘 → 数值退化（22 日窗口实测 ~1e-25，正确 ~10.09），违反 AGENTS 红线 11「复权口径不得引入第三套」与 SL-1 裁定。
- 改为唯一口径：与 `src/data/adjust.py::apply_hfq`（`close * adj_factor / base_factor` 比值语义）一致；不得新造第三套复权。
- 必证：`sh.600000` 2026-11-01~12-01 22 日探针前后值 + 单测断言 adj 比值口径。

### B3（C6 / A4 统计标签锚点错位）——必改

- `src/factors/validation.py::compute_exec_returns` 现以 `sig = aligned["signal_date"]` 取 `close(sig)` 作统计标签入场（t 收盘 → t+1+H 收盘），与交付自称 stat 窗口 `t+1..t+1+H` 及 SL-1 锁定口径（`裁定-SL-AR-042` §5.1：统计标签 = **t+1 开盘 → t+1+H 开盘**）不符，属前视/窗口错位。
- 改为 SL-1 锁定口径（统计标签 t+1 开盘 → t+1+H 开盘；可执行标签维持开盘入→开盘出、停牌顺延/弃单留痕不变），并修正 `tests/test_sl2_pipeline.py::test_a4_stat_vs_exec_returns_separated` 固化的错误预期、补 t+1 锚点用例。
- 必证：align-a4 复跑输出 + 单测通过 + 与 SL-1 锁定原件 `data/sldev061/is_matrix_20261224_085521.json` 口径一致声明。

### 形式与边界（附注 N1–N3，非阻塞但返工应一并清理）

- N2：E9 证据命令含省略号 `...` 非完整可复现命令且缺分支输出 → 写完整命令并补全输出；counter R1/R4/R5 判据偏弱 → 补真实运行证据（R1 须验新管线接线、R4 扫全部新/改代码）。
- N3：补双表取交、零成交过滤、`adj_factor` 比值、t+1 锚点四类单测。
- 段 3 全量过筛（A2）**维持另开不放行**（预注册冻结 `m_batch` 待返工交付粗评 PASS 且 R11 复测通过后由守门人出）；本轮仅段 1+2+4 返工。
- 交付仍按 §六/§十五 终封 `outbox/SL-DEV-069.4/`（`seal`），证据 Matrix 与三必答补齐。

*守门人 · 2026-12-31 · SL-493 追加（R11 FAIL 返工，attempt 4）*
