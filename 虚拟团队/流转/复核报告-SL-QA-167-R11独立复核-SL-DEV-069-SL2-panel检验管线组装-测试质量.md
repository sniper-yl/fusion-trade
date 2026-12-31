# 复核报告：SL-QA-167 · R11 独立复核 SL-DEV-069（SL-2 panel 检验管线组装 · 段 1+2+4 返工 .3）

> **单号**：SL-QA-167（#5101，策略线）｜**台账回合**：SL-490 立单
> **被复核单**：SL-DEV-069（#5099，开发交付 `.3`，返工）
> **复核角色**：测试/质量（QA，SL-QA-*）
> **复核时间**：2026-12-31 20:50
> **结论**：**FAIL**（3 条阻塞项：B1–B3，见 §四）
> **性质**：R11 独立复核（纯只读：不写生产库、不改现役源码、不跑回测/OOS、不耗试验格/R3）
> **复核基线**：主仓 clean HEAD `0eadbbba` + patch（`.worktrees/SL-QA-167` 独立复跑；不以主仓工作区现值作依据）

---

## §一 取件自检五要素

| # | 要素 | 确认 |
|---|------|------|
| 1 | 单号 | SL-QA-167，票 `_queue/claimed/qa/SL-QA-167.1.md`，attempt=1，role=qa / stage=check / P0 |
| 2 | 角色 | 测试/质量（QA） |
| 3 | 指针 | `虚拟团队/流转/派单-SL-QA-167-独立复核-SL-DEV-069-SL2-panel检验管线组装-测试质量.md` |
| 4 | 交付物目录 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/`（本报告 + `DONE_SL-QA-167.md` + `_evidence/SL-QA-167/`） |
| 5 | 盖章 | `queue_ticket.py seal`（机械体检 fail-closed） |

## §二 逐条核查（C1–C12）

### C1 封章件形式与指纹独立复算 — PASS

独立复算（`C1_fingerprint_verify.txt`）：

| 件 | size(B) | mtime | MD5 复算 | 与派单 §二一致 |
|---|---|---|---|---|
| outbox 交付 `.3` | 10590 | 1798720055 | `82847feea4c133254a345655928b6f28` | ✓ |
| outbox patch | 63499 | 1798719995 | `27dd4896fc4f6df80319ae71c87d716a` | ✓ |
| outbox DONE_SL-DEV-069 | 251 | 1798720101 | `545580de140f010ec2b2a0afa2c92414` | ✓ |
| 流转根交付件 | 10537 | 1798720874 | `1d8581b67b9c1c1e7e9eb383313e94d2` | ✓ |
| 流转根派单 | 26968 | 1798703824 | `8070106ea78908f5be548002de3c713d` | ✓ |
| 流转根粗评 | 5826 | 1798721098 | `a4e4900c00ead7ac33b2d36fd9680552` | ✓ |

- `_evidence/SL-DEV-069/`（流转根）10 件与 outbox `_evidence/` 逐字节一致（`diff -rq` rc=0）；E1–E10 逐行 size/mtime/MD5 复算全匹配（`C3_matrix_verify.txt`）。
- 流转根交付件与 outbox 封章件唯一差异 = 解释器行（受理人就地补齐，纯形式项，粗评 SL-490 已登记）。
- DONE front-matter：`task_id/tid=SL-DEV-069`、`role=dev`、`stage=dev`、`attempt=3`、`status=done`，与票面一致。

**C1 通过**。

### C2 patch 对 clean HEAD 独立复跑 — PASS

- `git worktree add --detach .worktrees/SL-QA-167 HEAD`（HEAD=`0eadbbba`）；
- `git apply --check 虚拟团队/流转/patch-SL-DEV-069-SL2-panel检验管线组装.patch` → rc=0；`git apply` 成功；
- `git diff --stat` + untracked 共 **12 文件**：6 改（`src/factors/{panel_engine,testing,validation,deflated_sharpe}.py`、`web/server.py`、`web/src/components/DashboardView.tsx`，+512/−15）+ 6 新（`scripts/sldev069_panel_screen.py`、`src/factors/{cost_model,pit_filters}.py`、`tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py`）；
- 全部在派单 §十④ 边界内；入口命名偏差 `sl2_panel_screen.py` → `sldev069_panel_screen.py` 已由守门人粗评确认（`C2_patch_apply.txt`）。

**C2 通过**。

### C3 交付件形式与 Evidence Matrix — PASS（附注）

- 首行 `# 交付：SL-DEV-069 · ...` 在位；三必答三字段名（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`）字面在位；
- `interpreter_version_check.py`：流转根交付件（受理人补齐后）**PASS 3.14.10** rc=0；outbox 封章件原始解释器行仍为 `3.14.10 (...) [Clang 23.1.3 ]` → FAIL（23.1.3）。粗评已登记「受理人就地补齐、outbox 保持原样不动」，符合 §十二形式补齐口径；
- Evidence Matrix 10 个 E 项 + 解释器行：逐行产物存在、size、mtime、MD5 独立复算 `e_rows=10 bad=0`；命令均为 `.venv/bin/python`；
- 附注：E9 证据命令写作 `.venv/bin/python -c "from src.factors import testing, deflated_sharpe; ..."`（含省略号，非完整可复现命令），且其输出只含 `m_batch=None frozen=None` 一组；本复核已独立复跑完整路径（见 C4）。

**C3 通过**（附注见 §五 N2）。

### C4 SL-483 ① 段 2 检验/校正接线 — PASS

- 读 `src/factors/testing.py`（`resolve_m_cum` / `resolve_m`）与 `src/factors/deflated_sharpe.py`（`resolve_m_total`）：`m_cum` 只读 `data/trials_ledger.json` `r6_ledger.trial_cells`，`m = m_cum + m_batch`、`alpha_bonf = 0.05/m`；`m_batch=None`、缺 `frozen_m_batch`、`m_batch>frozen_m_batch`、账本缺失均 raise（fail-closed）；
- 独立复跑（`C4_m_correction.txt`）：账本 `trial_cells=170`；`m_batch=6/frozen=6` → `m_cum=170, m=176, alpha_bonf=0.05/176=0.0002840909…`（两模块一致）；`m_batch=None` / `8>6` / 缺账本三种均 raise（`CorrectionInputError` / `ValueError` / `TrialCountNotRegistered`）；门槛值未改。

**C4 通过**。

### C5 SL-483 ② A1 SL-1 回归算例 — PASS

- 独立复跑 `scripts/sldev069_panel_screen.py sl1-regression` → `all_match=true` rc=0（`C5_sl1_regression.txt`）：
  - F-1 `m_intraday_rev_20d`：IC 0.0357 / RankIC 0.0729，ICIR_ann 1.7222，t_eff 2.3437，G1/G2/G3/G6 全过，`match=true`；
  - F-6 `m_amihud_20d`：IC 0.0316 / RankIC 0.0527，ICIR_ann 2.2831，t_eff 3.107，全过，`match=true`；
  - `limit_streak`：IC +0.0361 / RankIC −0.0011，G1 否决，`flip_allowed=false`，`match=true`（来源 `factor_validation_results is_latest=1 CROSS_SECTION`）；
- 独立读取 SL-1 锁定原件 `data/sldev061/is_matrix_20261224_085521.json`：F-1/F-6 `per_period` 均 **463 期**，与派单 C5 一致；脚本预期值与派单/SL-1 锁定值一致，未见改预期。

**C5 通过**。

### C6 SL-483 ③ A4 截面日期对齐 — **FAIL**

- `align_entry_exit` 基本框架在位：`stat` = t+1..t+1+H、`exec` 按可交易性顺延 ≤2 交易日、逾期 `dropped` + `drop_reason` 留痕、`entry_defer_days/exit_defer_days/exec_available` 可见；独立复跑 `align-a4` rc=0 `pass=true`（`C6_align_a4.txt`）；
- **但 `compute_exec_returns` 统计标签收益锚点错误**：`src/factors/validation.py` 中 `c0, c1 = close_price(sig), close_price(stat["exit_date"])`，其中 `sig = aligned["signal_date"]`（即 t 日收盘）。实际计算为 **t 收盘 → t+1+H 收盘**，与交付件自称「stat 窗口 = t+1 至 t+1+H」及 SL-1 锁定口径（`裁定-SL-AR-042` §5.1：统计标签 = **t+1 开盘 → t+1+H 开盘**；禁用标签 = **t 收盘 → t+H 收盘**）均不符，属信号日收盘锚定的前视/窗口错位；
- 单测 `tests/test_sl2_pipeline.py::test_a4_stat_vs_exec_returns_separated` 以 `closes = {"2026-12-01"(t): 10.0, "2026-12-09"(t+1+H): 10.5}` 固化该错误预期（正确应为 t+1 收盘或 t+1 开盘锚点），故 23 passed 不能证明口径正确。

**C6 不通过**（阻塞项 B3）。

### C7 SL-483 ③ A5 PIT/可交易性 + A6 成本 — **FAIL**（成本部分 PASS，A5 阻塞）

- A6 成本模型 PASS：`cost_model.py` 参数万 2.5 / 最低 5 元 / 卖 5bp 印花 / 双边 0.1bp 过户 / 滑点 10·20bp，往返 30.2bp / 50.2bp；G5 `net_return` 货币净收益；最低佣金临界 `notional=20,000` 对拍（`commission_cost(20000)=5.0`、`30000=7.5`）；pytest cost 3 passed（`C7_pit_cost_adj.txt`）；
- **A5 候选池双表取交未实现**：派单 A5 / 判据 C7 要求 `universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)`；全 patch（12 文件）grep 这两张表 **0 命中**；`pit_filters.pit_universe` 实际查 `stock_tradability` ∩ `stock_st_history`，将「双表取交」误作可交易性∩ST；`panel_engine.load_universe` 仍查非 PIT 的 `universe_snapshot`（`rule_version=cs_mv_30e_200e_hs_v1`）；`pit_filters.pit_universe` 在管线/入口脚本中**无任何调用点**（仅被单测调用）；
- **A5 其余缺口**：`stock_tradability` 零成交过滤未落码（只查 `is_suspended/tradable_buy/tradable_sell`）；`sz.000078` caveat 仅出现在 docstring，无代码保留/标注；行业取 `stock_industry` 全表无时点过滤，未走 `pit_snapshot.py` 选择器（R1 counter 仅调用既有 `pit_snapshot.select_stock_industry` 验证其自身，不涉及新管线接线）；
- **复权口径错误且引入第三套**：`panel_engine._apply_adj` 用 `np.cumprod(adj) / last` 对已是累积因子的 `adj_factor` 再累乘；与唯一口径 `src/data/adjust.py::apply_hfq`（`close * adj_factor / base_factor`）不符。实测 `sh.600000` 2026-11-01~12-01（22 日，`adj_factor` 恒 17.3916342）：`_apply_adj` 首 3 日得 `9.03e-26 / 1.57e-24 / 2.74e-23`，而正确比值结果为 `10.06 / 10.09 / 10.09`（与 close 一致），数值退化，违反 AGENTS 红线 11「复权口径不得引入第三套」。

**C7 不通过**（阻塞项 B1、B2；A5 池与可交易性口径按派单 §四不得归 CAVEAT）。

### C8 SL-483 ④ A7 多重校正 m 口径 — PASS

- `testing.py` 的 `resolve_m` 为唯一校正入口，`m` 只从 `data/trials_ledger.json` 读取（实测 `trial_cells=170`）+ 预注册冻结 `m_batch`，`α=0.05/m`；Bonferroni 主判（`bonferroni_sl1`），Holm/BH 仅诊断函数；
- 缺账本拒跑（C4 实测三路径 raise）；独立复跑 `screen` → rc=2，输出「拒绝起跑：守门人预注册未冻结 m_batch」（`C12_screen_gate.txt`），属 fail-closed 正常，不属缺陷；
- 本轮 `m_batch` 未冻结、段 3 全量过筛按 SL-483 口径另开，不在本轮放行范围。

**C8 通过**。

### C9 SL-483 ④ A8 Dashboard 旧文案清理 — PASS

- `web/src/components/DashboardView.tsx:12` `import { UNVERIFIED } from '../copy'`，`:686` `{UNVERIFIED}`；`web/server.py` 文档串同步为 `未校准，仅供研究`；
- `grep -rn "未验证 · 仅供研究参考" src web/server.py web/src` rc=1（0 命中）；`git status --short web/dist` 空（worktree 与主仓均空，未构建）；`tests/test_sl2_copy_gate.py` 4 passed；未执行 `npm run build`（`C8_copy_gate.txt`）。

**C9 通过**。

### C10 SL-483 ③ A3 可复跑 + R1–R6 反例 — PASS（附注）

- `repro`：`run1_md5=run2_md5=b28f7bd44ac2c65f65eca65870951783`、`identical=true`、`all_match=true` rc=0；
- `counter` rc=0：R1 未来快照拒绝（`available=false`）、R2 异号禁翻（`flip_allowed=false`）、R3 缺账本/未预注册/超冻结格数 raise 且 `m=176, α=0.05/176`、R4 写语句 0 命中 + `mode=ro`、R5 真实停牌样本（`sh.600807/sz.002382/sz.002689`）与顺延/弃单留痕；
- `pytest tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py -q` → **23 passed** rc=0（`C10_pytest.txt`）；
- 附注：R4 仅静态扫描 `sldev069_panel_screen.py` 自身（本复核扩展扫 7 个新/改代码文件，写 SQL 0 命中）；R5 `has_tradability_filter` 仅 `hasattr(pit_filters, "pit_universe")` 弱判据；R1 只验证既有 `pit_snapshot` 选择器自身未见未来行，未验证新管线接线（见 B1）；R5/R1 证据强度不足，属附注。

**C10 通过**（附注见 §五 N2）。

### C11 范围与段 3 边界（零写库）— PASS

- patch 12 文件均未越 §十④ 边界（命名偏差已确认）；无 `data/`、`config/`、`web/dist`、纲领/台账改动；
- 新/改代码静态扫描写 SQL 0 命中；连接只读 URI `mode=ro`（`sldev069_panel_screen.py` 额外 `immutable=1`、`panel_engine` 用 `query_only=1`）；未触 82G 历史库、未触 OOS；
- 段 3 A2 全量过筛未起跑（`screen` rc=2 fail-closed），按 SL-483 口径本轮仅复核段 1+2+4。

**C11 通过**。

### C12 独立性与结论 — **FAIL**

- 未采信 dev 自证：指纹、Evidence Matrix、patch 应用、pytest、sl1-regression、counter、repro、align-a4、screen、PIT 静态检索与 `adj_factor` 数值探针均在本会话独立复算/复跑；生产库仅 `mode=ro&immutable=1` 只读有界查询；
- 结论 **FAIL**（3 条阻塞项见 §四）；文末独立性声明。

**C12 不通过**（结论为 FAIL）。

## §三 三必答

- **数据口径声明**：本复核为只读核查。生产库仅以 `file:data/fusiontrader.db?mode=ro&immutable=1` 只读查询（表结构/行数、`factor_validation_results` 由被复核脚本读取、`stock_daily` 小窗口探针），未写任何库、未建表、未改数据；未触碰 `data/store_str_minute_history.db` 82G 历史库。
- **指标来源声明**：本报告所有数字来自本会话独立实跑输出与仓内既有锁定原件（`data/sldev061/is_matrix_20261224_085521.json` 463 期、`data/trials_ledger.json` `trial_cells=170`）及 `_evidence/SL-QA-167/` 各证据文件；无手填数字、未采信交付方自证。
- **未成交·未执行记录声明**：本复核纯只读，零交易、零下单、零成交、零信号产出；未写生产库/准入表、未改现役源码、未跑回测/OOS、未耗试验格/R3、未执行 `npm run build`、未触碰 OOS。

## §四 阻塞项（FAIL 依据）

1. **B1（C7 / A5 PIT 候选池与可交易性口径未落地）**：`universe_snapshot_pit(included=1)` ∩ `universe_tradable_pit(tradable=1)` 双表取交在 patch 中 0 命中；`pit_filters.pit_universe` 实为 `stock_tradability`∩`stock_st_history` 且未被任何管线调用；`panel_engine.load_universe` 仍用非 PIT `universe_snapshot`；零成交过滤未实现、`sz.000078` caveat 仅 docstring、行业未走 `pit_snapshot.py` 时点选择器（`stock_industry` 无时点过滤）。按派单 §四「A5 池与可交易性口径不得归 CAVEAT」判阻塞。
2. **B2（C7 / A5 复权口径错误并引入第三套）**：`panel_engine._apply_adj` 对累积 `adj_factor` 做 `cumprod`，与唯一入口 `src/data/adjust.py::apply_hfq` 的 `adj_factor / base_factor` 比值口径不一致；实测 22 日窗口输出退化至 `~1e-25`（正确 `~10.09`），违反 AGENTS 红线 11 与 SL-1 裁定「禁止引入第三套复权口径」。
3. **B3（C6 / A4 统计标签锚点错位）**：`compute_exec_returns` 以信号日 t 收盘为统计标签入场（`close(t)` → `close(t+1+H)`），与交付自称 stat 窗口 t+1..t+1+H 及 SL-1 锁定口径（统计标签 t+1 开盘 → t+1+H 开盘；禁用 t 收盘 → t+H 收盘）不符，属前视/窗口错位；单测固化了该错误预期。

## §五 附注（非阻塞，供整改参考）

- **N1（形式说明）**：outbox 封章件解释器行保持原始 `Clang 23.1.3`，`interpreter_version_check` 对其 FAIL；流转根交付件已由受理人就地补齐为 `3.14.10` PASS（粗评 SL-490 已登记），本复核以流转根口径判 C3 通过。
- **N2（证据强度）**：E9 证据命令含省略号（`...`）非完整可复现命令，且缺「`m_batch=None` 但带 frozen」等分支输出（本复核已独立补齐）；counter R1/R4/R5 判据偏弱（R1 测既有 `pit_snapshot` 而非新管线；R4 仅扫脚本自身；R5 `hasattr` 判能力）。建议整改时补真实运行证据。
- **N3（测试覆盖）**：现有 23 项单测未覆盖双表取交、零成交过滤、`adj_factor` 比值口径断言，导致 B1/B2/B3 未被测试发现。

## §六 结论

SL-DEV-069（SL-2 panel 检验管线组装，交付 `.3`）经 R11 独立复核：**FAIL**。
C1–C5、C8–C11 通过；C6、C7、C12 不通过，阻塞项 B1–B3 需开发返工并重新提交后再次 R11 复核。段 3 全量过筛维持「另开」状态不放行。

---

## 独立性声明

本复核由测试/质量（QA）角色独立执行，未参与 SL-DEV-069 的设计、实现或任何交付产出；所有指纹、证据矩阵、patch 应用、pytest、回归/反例运行、PIT/复权代码静态检索与数值探针、生产库只读核查均在本会话独立复算/复跑，未采信交付方或粗评自证；未修改任何现役源码、生产库数据、交付原件或证据原件。

---

## Evidence Matrix
| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/E0_interpreter.txt` | 1798721362 | 20 | 40d7da0da66deb04f0963435cc44cc06 |
| E1 | `md5sum/stat outbox SL-DEV-069.3; diff 流转根交付件; diff -rq evidence` | 6 件指纹匹配；差异仅解释器行；证据 IN_SYNC rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C1_fingerprint_verify.txt` | 1798721362 | 2065 | 40de025e7220953d6a7e51b10badf889 |
| E2 | `git worktree add .worktrees/SL-QA-167 HEAD; git apply --check; git apply; git diff --stat` | apply rc=0；12 文件（6改+6新） | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C2_patch_apply.txt` | 1798721362 | 1010 | 4e801a0a962eb47d508c89464985a404 |
| E3 | `.venv/bin/python scripts/interpreter_version_check.py <outbox>; <流转根>` | outbox FAIL(23.1.3 rc=2)；流转根 PASS(3.14.10 rc=0) | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C3_interpreter_check.txt` | 1798721413 | 318 | 172d41d4723c11a3b86279d2484be8f8 |
| E4 | `.venv/bin/python - # Evidence Matrix 逐行复算 + 三必答字段检查` | e_rows=10 bad=0；三字段齐；首行正确；rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C3_matrix_verify.txt` | 1798721443 | 1530 | 0684a5e2f61c20a896c8d0c0f4801bf9 |
| E5 | `.venv/bin/python - # resolve_m / resolve_m_total 独立 fail-closed 测试` | m_cum=170,m=176,alpha=0.05/176；3 异常均 raise rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C4_m_correction.txt` | 1798721379 | 637 | 64676dd68312f0ff31da7931e030fcb5 |
| E6 | `.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` | all_match=true；F-1/F-6 463 期；limit_streak 否决 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C5_sl1_regression.txt` | 1798721382 | 1924 | 2cd8e40b35ddf3674c6d7deffa7b6d2d |
| E7 | `.venv/bin/python scripts/sldev069_panel_screen.py align-a4` | pass=true；但 stat 标签锚定 t 收盘（B3） | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C6_align_a4.txt` | 1798721386 | 2403 | 94c996ea9ab32cb15b9d3e27157a2850 |
| E8 | `grep PIT 双表/000078; adj_factor 数值探针; pytest cost` | 双表 0 命中；cumprod 退化为 1e-25（B2）；cost 3 passed | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C7_pit_cost_adj.txt` | 1798721391 | 1106 | 5da8c41b71b77e336c07669fe8e98768 |
| E9 | `grep 旧文案; git status web/dist; pytest copy gate` | 旧串 0 命中；dist 空；4 passed rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C8_copy_gate.txt` | 1798721392 | 383 | 55eaa3bedbe3dc4f17b2da96a5fa4f08 |
| E10 | `.venv/bin/python scripts/sldev069_panel_screen.py counter; repro` | R1–R5 全过；run1=run2 MD5 b28f7bd4… identical=true rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C9_counter_repro.txt` | 1798721398 | 1941 | 0dd97cd9ea4209f4a6f809d0c04ced0c |
| E11 | `.venv/bin/python -m pytest tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py -q` | 23 passed rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C10_pytest.txt` | 1798721401 | 220 | 729e5b7a5874fd56df3f02a50b21fa02 |
| E12 | `git status; 静态写 SQL 扫描; grep mode=ro` | 12 文件边界内；写 SQL 0 命中；只读 URI 在位 rc=0 | `虚拟团队/流转/_queue/outbox/SL-QA-167.1/_evidence/SL-QA-167/C11_scope_nowrite.txt` | 1798721403 | 1576 | e6d488eee442807c4031f092a84f7144 |
