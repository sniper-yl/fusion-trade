# 结案评审：SL-DEV-070 · SL2 段3 A2 全量 IS 过筛执行（#5103）· 守门人

> **单号**：SL-DEV-070（策略线 #5103）｜**关联单**：SL-QA-169（R11，#5104）｜**台账回合**：SL-499｜**评审时间**：2027-01-01
> **评审角色**：策略线守门人｜**结论**：**结案评审 PASS，置待签**（五步链 0→6 全过、证据链闭合）
> **签字**：**结案签字等用户，本会话未代签任何 close**（orchestrator 卡片停 `test-review`）
> **依据**：`纲领/01-状态与流程定义.md`（五步链）｜`纲领/05-公共条款.md` §十.6｜预注册 `SL2-IS-FULL-01`（`预注册-SL2全量过筛冻结-守门人.md` 11,432 B / MD5 `148870790940531266e8f62a6faa498f`）

## §一 R11 复核结果审核（SL-QA-169，先审后评，不跳过）

### 1.1 封章与取件

| 项 | 实测 |
|---|---|
| R11 报告 | `复核报告-SL-QA-169-独立复核-SL-DEV-070-SL2段3全量过筛执行-测试质量.md` 19,731 B / mtime 1798801163 / MD5 `6feb6855d61535e56180382c33b35885`（与 outbox 件同 MD5，outbox mtime 1798801074） |
| 票 | `SL-QA-169.1`（qa/check/P0/attempt=1）：18:59:24 seal、19:00:01 route accepted（form_failed=[]）；outbox 有 `.accepted_manifest.json`，claimed 票已归档 |
| DONE | `DONE_SL-QA-169.md` 251 B / MD5 `97930591bb101766bbae81743d16fb0e`（outbox 件）；sessions/qa 接缝件 MD5 `9f692d9474a77b3041f19b7ceea3183f` |
| 结论行 | `> **结论**：**PASS_WITH_CAVEAT** —— C1–C12 全 PASS，**0 阻断项**；非阻断观察 4 条见 §五` |

### 1.2 本会话复算（亲核，不采信自述）

1. **Evidence Matrix 13/13 行**（解释器 + E1–E12）：逐行对 `虚拟团队/流转/_evidence/SL-QA-169/`（14 文件，自 outbox `cp -p` 保 mtime 同步，MD5/mtime 全同）复算 size/mtime/MD5 **13/13 全中**。
   - 首次同步用 `cp -r` 丢 mtime（E 行 mtime 对不上），已改为 `cp -rp` 重同步并复核；目录 14 文件与 outbox 逐一 MD5 相同。
2. **QA 独立两跑产物**：`data/sl2/screen_20270101_181751.{json,md}` 与 `screen_20270101_185526.{json,md}`（各 980,051 B / 122,690 B）：JSON 两跑同为 `69acaaafc04979b1228ed4644d85a2ce`，MD 两跑同为 `24543fad3f6945c9314851f8e8586ee6`——**MD 与 DE 交付产物 MD5 完全一致**；JSON 与 DE（`d742bba6…`）不同源仅因 worktree 路径/文件 mtime。
3. **独立 leaf-diff（QA json vs DE json）**：差异**恰 5 个字段**——`code_path`、`frozen_doc_path`、`roster_path`（worktree 前缀路径）+ `freeze.frozen_doc.mtime`、`freeze.roster.mtime`；无任何数值/门槛/清单字段差异。把这 5 字段还原为 DE 主仓值后重序列化（`indent=1, ensure_ascii=False`）**与原 DE JSON 逐字节相同**（MD5 `d742bba671d793d444db879d0199de36`）——「跨检出可复现」成立。
4. **敏感性 m=727 两列核对（473 格）**：`pass_main=1`、`pass_sensitivity_254=1`（同一格 `alpha158_rolling_20_wvma`）、`sensitivity_downgrade=0`；473 格 `alpha_sensitivity_254` 恒为 `6.87757909215956e-05`（=0.05/727）；零不一致（无「main 不过而 sens 过」，无「main 过而 sens 记升级」）。
5. **主判通过 1 格被四门否决如实记录**：`alpha158_rolling_20_wvma` p=2.9808174147354587e-05（p_holm=p_bh=0.013890609152667238；必过 G3/G7），**G1/G2/G5/G6 否决** → `reject_reason` 原文「G1 否决（IC≥0.03 且 RankIC≥0.03，不取绝对值、不翻转）; G2 否决（年化 ICIR<0.5）; G5 否决（货币净收益≤0）; G6 否决（decay<0.5 或早期样本不足）」。`passed=0 / rejected=473` 如实，未降门槛、未填补。
6. **不可算 7 格**：`gtja191_030`（KeyError: 'MKT'）；`gtja191_075`/`149`/`181`/`182`（KeyError: 'index_close'）；`gtja191_172`/`186`（样本不足，有效截面 <20 期）——共 7 格，与 `computable=466` 相符。
7. **未动面**：QA worktree `.worktrees/SL-QA-169` HEAD=`4290a2a7`、3 代码文件与主仓 MD5 一致（`0b06b122966550613a006fee1c443460` / `3741b35b66c6d655d19520cbd7284e67` / `f4ecd3bf5f48998434e6b1c59f201d75`）；既有 `data/sl2/` 四件（154840/154906/172541）MD5 原样；`data/trials_ledger.json` 未动（1,836 B / mtime 1798534106 / MD5 `d50a2b4f7584a39c0423cfbdc8dd45cc`，`m_cum=170`）；生产库未动（9,380,708,352 B / mtime 1798725917，早于本批两次运行）。

### 1.3 QA 4 条非阻断观察的处置

| # | QA 观察 | 守门人处置 | 结论 |
|---|---|---|---|
| 1 | `screen_*.json` 内嵌检出依赖字段（路径/mtime），跨检出 MD5 不可直接相等 | **采纳为后续增强注记**（建议产物去掉或改相对路径，或统计哈希剔除检出依赖字段）；本批不改产物（改 JSON 会破已归档 MD5 链）；本会话复算证实「5 字段还原后逐字节一致」 | 不阻断，记录 |
| 2 | DE 交付件 E11 行命令格用 `\|` 转义管道 | 粗评已核 13 行 7 列复算全中；提示简易解析器需处理转义 | 不阻断，记录 |
| 3 | 派单估时「单次 25–45 min」偏保守 | **采纳**：粗评串行复跑 17:02:13→17:25:41 ≈23.5 min，QA 两跑 14.5/23 min（主机并发影响）；后续派单估时改「15–45 min」 | 不阻断，记录 |
| 4 | 预注册未逐一点名 7 个不可计算因子 | 核实 7 格与原因（§一.2-6）；名册 473 唯一 id、冻结边界不破 | 不阻断，记录 |

### 1.4 审核中新发现（3 处文字级瑕疵，均非阻断、不退回）

| # | 发现 | 核实与处置 |
|---|---|---|
| a | QA 报告 C2 摘要与三必答写 `base_factor=6.061306715274403` | 实测两跑 JSON 与 E10 contract check 均为 **`6.06129552879667`**（与 DE json 一致）；系报告正文数字笔误，机器证据正确。以 JSON/E10 为准，记录不阻断 |
| b | 报告 §五-1 写「仅差 4 处（3 路径 + 2 mtime）」 | 计数笔误：实为 **5 个字段**（3+2）；§一.2-3 已验证 5 字段还原后逐字节一致 |
| c | E10 行命令格 `'INSERT\|UPDATE\|DELETE'` 管道**未转义**（`|` 裸写） | 严格 GFM 解析该行列数=9≠7（内容不损，封章 checker 已收 `form_failed=[]`）；记录不阻断，建议后续报告命令格管道用 `\|` 或改写 `grep -E 'INSERT\|...'` |

**审核结论**：R11 结论 PASS_WITH_CAVEAT 成立、C1–C12 全过、0 阻断项；4 条观察 + 3 处文字瑕疵均记录不阻断，**无需返工、无需重派**。

## §二 结案评审核对（五步链 0→6）

| 环节 | 证据 | 结论 |
|---|---|---|
| 预注册冻结 | `SL2-IS-FULL-01`：473 格（Alpha101 101 + Alpha158 158 + GTJA191 191 + 指标 23）；`m_cum=170 + m_batch=473 = m=643`；`α_Bonf = 0.05/643 = 7.776049766718508e-05`；敏感性 `m=727` → `α' = 6.87757909215956e-05`；G1–G7 门槛、PIT 双表、唯一复权比值口径、t+1 开盘锚点 ≤2 日延迟、成本模型（佣金 2.5bp/印花 5bp/过户 0.1bp/滑点 10·20bp/往返 30.2·50.2bp/MIN_NOTIONAL 20,000） | 冻结在派单前，锁后无增减 |
| 校准先行 | SL-497 粗评前置+SL-498 粗评亲跑 `sl1-regression` rc=0 / `all_match=true`（F-1、F-6 过；`limit_streak` G1 否决） | PASS |
| 粗评（④） | SL-498：亲跑 A1–A9 全 PASS、R1–R6 有真证据、串行全量复跑产物 MD5 `d742bba6…` 与交付一致（`粗评-SL-DEV-070-SL2段3全量过筛执行-守门人.md` 12,288 B / `02411463959fa14ba80fe0c1eada7d1a`） | PASS |
| 独立复核（⑤ R11） | SL-QA-169：结论 PASS_WITH_CAVEAT，本会话复算核过（§一） | PASS（复核通过） |
| 交付链入库 | 交付件 `e87d8709…`、patch `703460e2…`、代码 3 文件（`scripts/sldev069_panel_screen.py`、`src/factors/sl2_screen_engine.py`、`tests/test_sl2_full_screen.py`）+ R11 报告 + 证据目录（`_evidence/SL-DEV-070.1` 17 件、`-guardian` 10 件、`-stale-prior-attempt`、`SL-QA-169` 14 件）已 tracked | 已入库（SL-499 提交 `7769406f`） |
| 结案硬闸 `close_release.py --id SL-DEV-070`（dry-run） | **rc=0 ✅ 全通过**：交付链文件均 tracked；必须入库的源码改动均在 `git diff HEAD --stat` 中（残留告警只为他会话在途文件）；worktree 清理核查 `PASS：SL-DEV-070 无对应 worktree 登记` | 通过 |

### §二.1 预注册 §四 批后写回 `data/trials_ledger.json`（m_cum 170→643）

- **执行时点：用户结案签字之后**（本回合**未改** ledger：现 1,836 B / mtime 1798534106 / MD5 `d50a2b4f7584a39c0423cfbdc8dd45cc`，`m_cum=170`）。
- 签字后写回动作与留痕：更新 `m_cum 170→643`（`m = 643 + 下批 m_batch`）、记改前/改后 MD5 与台账回合；另按预注册 §四「自下一批起组合层回测格 84 个计入累计」——下一批（C-1/C-2）冻结时 `m` 分母以 **643 起算并计入组合层格**（由 C-1/C-2 预注册冻结件写明，不在本单擅改口径）。

### §二.2 敏感性 m=727 两列核对

- `pass_sensitivity_254=1`（同主判 1 格）/ `sensitivity_downgrade=0` / 473 格 `alpha_sensitivity_254=6.87757909215956e-05` 一致 / 无不一致格（详见 §一.2-4）。敏感性未替代主判，主判按 `m=643` 冻结、未事后回改。

### §二.3 主判通过 1 格被四门否决的如实记录

- `alpha158_rolling_20_wvma`：p=2.98e-5 过 G3/G7、经多重检验诊断 p_holm=p_bh=0.0139 仅作诊断不作门；**G1/G2/G5/G6 四门否决**，`passed=0 / rejected=473` 如实落盘（§一.2-5）。未降门槛、未增删格、未回改 m。

### §二.4 门禁与流程纪律

- 五步不跳步：预注册冻结 → 校准先行 → 粗评 PASS → 派 R11 → 本评审待签（**结案签字保留用户**，本会话未执行 `sign --step close`）。
- 本回合卡片：索引 #5103/#5104 →「复核通过」；orchestrator SL-DEV-070 卡片由 `test` 同步至 `test-review`（等用户签字）。

## §三 结论与待签事项（回报用户）

- **评审结论**：SL-DEV-070（#5103）**结案评审 PASS，置待签**；SL-QA-169（#5104）R11 审核通过、置待签。**未代签**。
- **请用户签**：对 SL-DEV-070（#5103）与 SL-QA-169（#5104）作**结案签字**（确认 IS 全量过筛结论：冻结 473 格 / `m=643` / `α_Bonf=7.7760e-5`；`passed=0`、`rejected=473`（含主判过 1 格被四门否决）、`computable=466`、`incomputable=7`）。
- **签字后守门人随即执行**（本回合不抢先）：① `data/trials_ledger.json` 写回 `m_cum 170→643`（登记 MD5 前后）；② `orchestrator sign --step close`（两单）→ 卡片 `done`；③ 索引 #5103/#5104 →「结案」+ 变更流水 + 台账回合 SL-500；④ 清理/留档 `.worktrees/SL-QA-169`；⑤ **C-1/C-2 因子检验**：先出预注册冻结件（`m_cum=643` 起算、C-1/C-2 各 1 格、组合层格计入分母、单功能串行：C-1 结案后再启 C-2），冻结后再派执行票。

## §四 机制观察（供立单参考，非本单阻断）

1. **qa 会话 timeout 3600s 短于 R11 工时**：致中途被杀回收接续（本单 R11 两跑 screen 约 14.5/23 min + 复算），建议评估 qa timeout 与租约对齐 7200s。
2. **常驻 resume 接续未先 claim 就干活**（18:56 补 claim）：建议唤醒/接续流程统一「先 claim 再干活」校验。
3. 以上两条顾问侧已记录，本评审仅转登记，不构成本单阻塞。

## §五 评审证据索引

| 件 | 路径 | 指纹 |
|---|---|---|
| 交付（DE） | `虚拟团队/流转/交付-SL-DEV-070-SL2段3全量过筛执行-开发.md` | 14,120 B / `e87d87098da3c50af04ad4c88df3ea21` |
| patch（DE） | `虚拟团队/流转/patch-SL-DEV-070-SL2段3全量过筛执行.patch` | 76,258 B / `703460e2c672e73983a1dafe0716648a` |
| 粗评（守门人） | `虚拟团队/流转/粗评-SL-DEV-070-SL2段3全量过筛执行-守门人.md` | 12,288 B / `02411463959fa14ba80fe0c1eada7d1a` |
| R11 报告（QA） | `虚拟团队/流转/复核报告-SL-QA-169-独立复核-SL-DEV-070-SL2段3全量过筛执行-测试质量.md` | 19,731 B / `6feb6855d61535e56180382c33b35885` |
| QA 证据 | `虚拟团队/流转/_evidence/SL-QA-169/`（14 文件） | 13/13 行复算全中（§一.2-1） |
| DE / 守门人证据 | `_evidence/SL-DEV-070.1/`（17 件）、`_evidence/SL-DEV-070.1-guardian/`（10 件） | SL-498 入库 |
| 独立全量产物 | `data/sl2/screen_20270101_154840.json`、`172541.json`（DE/守门人复跑） | 均为 `d742bba671d793d444db879d0199de36` |
| QA 独立产物 | `data/sl2/screen_20270101_181751.*`、`185526.*` | JSON `69acaaaf…`×2；MD `24543fad…`×2（=DE MD） |