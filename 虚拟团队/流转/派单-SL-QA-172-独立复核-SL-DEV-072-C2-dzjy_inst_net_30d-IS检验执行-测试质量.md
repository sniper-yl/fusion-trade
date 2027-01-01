---
conflict:
  writes_tables: []
  reads_tables: [stock_dzjy_detail, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, factor_validation_results, custom_factor_registry]
  external_source: ""
  workspace_paths: [.worktrees/SL-QA-172]
  parallel_ok: false
---

# 派单：SL-QA-172 · 独立复核 SL-DEV-072（C-2 dzjy_inst_net_30d IS 检验执行）

> **单号**：SL-QA-172　**索引**：#5109　**台账回合**：SL-506
> **派发角色**：策略线守门人　**承接角色**：测试/质量（QA / qa，自流转票盘认领）
> **任务性质**：R11 独立复核（独立于开发的亲跑复现 + 判据复核；**不改判定、不改门槛、不改被复核件**）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-506，2027-01-02）**
> **被复核件**：SL-DEV-072（#5108）· 交付 `交付-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md`（attempt 2）+ patch + evidence + 粗评 `粗评-SL-DEV-072-…-守门人.md`
> **复核结论去向**：三档 `PASS / PASS_WITH_CAVEAT / FAIL`（FAIL 须给阻塞编号与复现命令；FAIL 不得结案，回边表迁回 dev）

---

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `echo y \| ./scripts/pre_dispatch_check.sh SL-QA-172` | 非白名单 | 守门人 / 2027-01-02 |
| 读索引实行 | 读 `00-任务闭环索引.md` 策略线任务表尾部（#5105–#5108） | #5105/#5106/#5107 结案、#5108 SL-DEV-072 已派发→粗评 PASS；新增 #5109 本复核单 | 守门人 / 2027-01-02 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md`（SL-506） | SL-506：C-2 预注册冻结（`SL2-C2-01`）+ SL-DEV-072 派单 | 守门人 / 2027-01-02 |
| 读被复核交付件 mtime | `stat 交付-SL-DEV-072… 粗评-SL-DEV-072…` | 交付件 17,198 B、patch 70,841 B、粗评 6xxx B 均 01:08 后落盘 | 守门人 / 2027-01-02 |
| 三源一致性确认 | 索引 / 台账 / 交付件 | ☑ 一致 | 守门人 / 2027-01-02 |
| hm_map 专项 | 不涉及 | 不适用 | 守门人 / 2027-01-02 |

### 取件指纹（G-4，机出）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/交付-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md` | 17,198 | 1798823332 | `d36f715cd7e311b290b6363b54759d9a` |
| `虚拟团队/流转/patch-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行.patch` | 70,841 | 1798823332 | `c35274a426ddb69d3f98388a15cd3aa5` |
| `虚拟团队/流转/粗评-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-守门人.md` | 5,214 | 1798823820 | `7efd16959a00bc92e198042dd5f49228` |
| `data/sldev072/c2_screen.json` | 12,847 | 1798823162 | `8c1c0dd512ed38100d980b91f3423249` |
| `data/sldev072/c2_cells.csv` | 1,147 | 1798823162 | `406c9e64603ec7cd3683146327afdbbf` |
| `data/sldev072/calibration.json` | 448 | 1798823065 | `e2c0ecf68b040ef95c10ec40e9fdfca2` |
| `data/sldev072/probe.json` | 3,475 | 1798823222 | `ac884cbcd735d4b9819f4302334e9c8a` |
| `data/trials_ledger.json` | 3,186 | 1798816506 | `b9b277618a85bc894984f9e604cce0e3` |

---

## §一 复核对象与冻结口径（照抄冻结件，不得改）

| 项 | 冻结值 |
|---|---|
| 批次 | `SL2-C2-01`（唯一 1 格） |
| 因子 | `dzjy_inst_net_30d`（窗口 `[rb−29, rb]` 含端点；分子买含卖不含 − 卖含买不含，两侧均含不计分子计分母；分母=全部大宗行；无机构专用行/分母≤0 不入截面；PIT 名册交集 `MIN_N=30`） |
| 方向 | 预注册正向；`flip_allowed=false`，不得翻向 |
| m/α | `m_cum=728`、`combo_layer_cells=0`、`m_batch=1`、`m=729`、`α_Bonf=6.858710562e-5`（z≈3.9811）；154 披露 `m'=645 → α'=7.751937984e-5` |
| 样本底 | 2020+ inc≥50 期数 ≥60（实测 69/84） |
| 期望结论 | 机出 `passed=false`、`rejected=true`（G1/G2/G3/G6 否决 + Bonferroni 主判不显著）——**复核确认判定是否如实、口径是否被遵守**，不要求产出正向结果 |

## §二 复核方式

- 在独立 worktree `.worktrees/SL-QA-172`（detached HEAD）或主仓只读复核；**不得**改写 `data/sldev072/`、outbox evidence、`data/trials_ledger.json`；亲跑输出一律写本单 evidence（独立目录）。
- 须独立重算关键量（不轻信交付 JSON），至少复跑 §三 A/B 的验收命令。
- 结论三档：PASS / PASS_WITH_CAVEAT / FAIL；FAIL 给阻塞编号 + 复现命令 + 影响面。

## §三 必核项（C1–C12）

### A. 实质复现（必须亲跑）

- **A1 校准**：`sl1-regression` `all_match=true`；`calibrate` 夹具全过（窗口端点/两侧自相抵/分母/空规则/MIN_N/方向）。
- **A2 单格 + 独立重算**：`screen` 独立复跑，复核 `m=729`、`α_Bonf`、`α'`、`periods=493`、`n_mean`、RankIC/IC/t_eff/p；判定交付 JSON 与亲跑是否一致（归一化后逐字段）；并择 ≥2 个调仓日（含边界日）从 `stock_dzjy_detail` 原始行独立重算 F（豁免/入截面/自相抵/分母/MIN_N），与 `c2_dzjy_inst.py` 比对；核 PIT 名册 step-function 不取未来、收益 anchor t+1 open、无第三套复权。
- **A3 只读**：`probe --readonly-assert` 确认 `writes=0`、`dzjy_rows=221239`、日期覆盖；确认生产库连接为只读 URI。
- **A4 样本门**：`probe --sample-floor` 复核 `69/84` 与 `pass=true`。
- **A5 证据**：`evidence_gen --check` 通过；证据矩阵与 `data/sldev072/` 实物 MD5/mtime/size 一致。
- **A6 patch**：`git apply --check` 通过；仅 3 新路径；应用后与工作区源文件一致。

### B. 合规与形式

- **B1**：m/α 与冻结件、`data/trials_ledger.json` 现值三源一致；组合层 `0` 不重复计。
- **B2**：方向 `positive`、`flip_allowed=false`，未翻向（RankIC 为负仍按正向判）。
- **B3**：patch 边界（仅 3 路径）、未改 `sldev069/sldev071`/SL-2 引擎、`data/sldev072/` 不入 git。
- **B4**：交付件首行/三必答/Evidence Matrix 合规；`evidence_gen --check` 通过；结论行行首 `结论：`。

### §三-C 判据上限与分级

| 判据 | 级别 | 验收动作 | 期望 |
|---|---|---|---|
| A1 | 阻塞 | sl1-regression + calibrate | all_match=true |
| A2 | 阻塞 | screen 独立复跑 + 字段比对 + ≥2 调仓日原始行重算 F + PIT/anchor/复权核查 | m/α/periods/RankIC 与交付一致；F 重算一致；无前视、无第三套复权 |
| A3 | 阻塞 | probe --readonly-assert | writes=0、rows=221239 |
| A4 | 阻塞 | probe --sample-floor | 69/84、pass=true |
| A5 | 阻塞 | evidence_gen --check + 实物比对 | 通过且一致 |
| A6 | 阻塞 | git apply --check + 源比对 | 通过且 3 源一致 |
| B1 | 阻塞（合规） | m/α 三源一致；组合层不重复计 | 一致 |
| B2 | 阻塞（合规） | 方向 positive/flip=false、未翻向 | 合规 |
| B3 | 阻塞（合规） | patch 边界、未改既有引擎、data 不入 git | 合规 |
| B4 | 阻塞（合规） | 首行/三必答/矩阵/结论行 | 合规 |
| R1 | 非阻塞 | 诊断输出（G4/G7/decay）齐全 | 缺记 caveat |
| R2 | 非阻塞 | 154 披露两列与 `sensitivity_downgrade` | 缺记 caveat |
| R3 | 非阻塞 | OOS 仅标注不消耗 R3 | 缺记 caveat |

**判据上限**：阻塞判据 6 条（A1–A6，A2 含独立重算与 PIT 核查）；B1–B4 为合规项单列（不占阻塞计数）；R1–R3 非阻塞。

## §四 交付物与取证

- 复核报告：`复核报告-SL-QA-172-独立复核-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-测试质量.md` 落 `虚拟团队/流转/_queue/outbox/SL-QA-172.2/` 并同步 `虚拟团队/流转/` 根（双落点同稿同 MD5）。
- 报告首行：`# 复核报告：SL-QA-172 · 独立复核 SL-DEV-072 · …`；结论行行首 `结论：PASS / PASS_WITH_CAVEAT / FAIL`。
- 独立证据：本单 evidence（亲跑命令与输出；禁覆写被复核件 outbox）。
- 不得预写 `DONE_*`；封盘只跑 `queue_ticket.py seal`。

## §五 红线

- 不改被复核件、不改门槛、不改判定；只读生产库；不改 `data/trials_ledger.json`。
- 禁 `git add .` / `-A`；worktree 用后清理；`_evidence/` 留存需交接审计产物。

## §十 Git 结案提交锁定

- 线别：☑ 策略线（结案人=守门人）；预取结案号：SL-507。
- 归属：QA 复核报告归本复核单；结案走 `sign close --who gk`（复核单随被复核单同批结案）。
- 文件边界：复核报告 + evidence + worktree 留存（点名 add，禁 `.`/`-A`）。
