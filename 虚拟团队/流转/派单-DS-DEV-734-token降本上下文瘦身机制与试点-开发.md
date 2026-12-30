```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/context_budget_check.py", "scripts/form_precheck.py", "scripts/token_usage_report.py", "orchestrator/v1/tests/test_form_precheck.py", "orchestrator/v1/tests/test_context_budget_check.py", "orchestrator/v1/tests/test_token_usage_report.py", "虚拟团队/agents/tester.md"]
  parallel_ok: true
```

# 派单：DS-DEV-734 · token 降本（一）：上下文瘦身机制 + 测试质量启动词瘦身（试点准备）· 开发

> **单号** DS-DEV-734｜**索引** #755｜**派单回合** PM-1745（2026-12-30）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@17173240`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-734`
> **model_tier**：`strong`（机制改造 + 改纲领 + 读 3 个既有脚本；试点单另走 `cheap`）
> **来源**：用户 2026-12-30 指令「立系统线单推进 token 降本，依《顾问规格-token降本上下文瘦身-MUSE.md》」；规格原文 `虚拟团队/流转/顾问规格-token降本上下文瘦身-MUSE.md`
> **PM 口径**：五步流程与验收判据**不变**；本单只做**第一批**（与在办 DS-DEV-728/732/733 零文件重叠）。规格 ① 的模板落地与 ③ 的 seal 接线涉及 `scripts/dispatch_template.md`（728 占用）、`scripts/queue_ticket.py`（732/733 占用），**本单不得改**，留第二批（PM 在 728/732/733 结案后另派）。**纲领正文不动**（改纲领须用户点名，`纲领/08` §五）：`model_tier` 三档约定落在本单 `context_budget_check.py` 常量与第二批 `dispatch_template.md` 头部，是否写入 `纲领/05` §一待用户点名后再议。试点单由 PM 另派（见 §五），本单只交付试点口径与采集工具。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-734 虚拟团队/白名单.md` | 否（非白名单，常规检查） | PM 2026-12-30 |
| 读索引实行 | `grep -n "DS-DEV-734" 虚拟团队/流转/00-任务闭环索引.md` | 新行 #755（本回合写入，状态「已派发」） | PM 2026-12-30 |
| 读台账最新回合 | `tail` 最近 3 回合 | 末回合 PM-1744（728 受理打回）；无同主题在办单 | PM 2026-12-30 |
| 读交付件 mtime | — | 新单，无交付件（N/A） | PM 2026-12-30 |
| 两条线同主题在办 | 系统线 #735/#740/#745/#751/#752；策略线近表 | 无 token 降本主题；#745(728)/#751(732)/#752(733) 文件范围与本单无交集 | PM 2026-12-30 |
| SYS-10 冲突标注 | `.venv/bin/python scripts/conflict_check.py check 虚拟团队/流转/派单-DS-DEV-734-*.md` | PASS | PM 2026-12-30 |
| G-4 取件指纹 | `.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-734` | 基线 3/3 PASS | PM 2026-12-30 |

## §一 任务目标

把 MUSE 规格的五步中「机制可机检」的部分先落地，并用**真实小单试点**验证降幅 ≥30% 后再推广到全部角色：

1. **启动词瘦身（试点角色）**：`虚拟团队/agents/tester.md` 由 7,421 B / 107 行压到 **≤1/3**（≤2,473 B、行数 ≤35 行），细节改**指针**（指向 `纲领/00–08` 具体章节），**红线不得删**（R1–R12 + R11.1 编号字面必须保留，可压缩为一行清单 + 指针）。
2. **形式件机检脚本** `scripts/form_precheck.py`：把 733.1 被打回的两类形式缺项（Evidence Matrix 精确标题、三必答声明）与 728 同类的 `解释器` 行、patch 含新增文件、交付路径在项目内，做成 **seal 前可独立跑的 fail-closed 脚本**（本单只出脚本 + 自测，不改 `queue_ticket.py`）。
3. **上下文预算核查脚本** `scripts/context_budget_check.py`：派单件 `model_tier` 标注与「执行所需上下文」节的存在性机检 + 7 份角色启动词行数/字节对账；指纹复算**复用** `scripts/fingerprint_check.py`，不得重写指纹算法。
4. **token 采集与前后对比脚本** `scripts/token_usage_report.py`：解析仓库内 `orchestrator/v1/state/oneshot/*.log` 的 `usage` JSON（历史可得），输出每单/每角色/每阶段 input/output/total/request 数；`--gate 0.30` 机判降幅。
5. **`model_tier` 分层路由约定**：在 `scripts/context_budget_check.py` 定义三档常量 `cheap`（magpie 免费池）/ `standard`（默认）/ `strong`（关键单强模型）与派单件头部字段名 `model_tier`；本派单件头部即为示范（`strong`）。

## §二 交付物（本单边界内）

| # | 文件/路径 | 性质 | 要点 |
|---|---|---|---|
| 1 | `scripts/form_precheck.py` | 新增 | 参数 `--delivery <交付件.md> --patch <patch文件>`；五检按 §三 C1 三档处理（可自动补正→自动改写并打印；不可→提示受理人；证据数字/实质不得改） |
| 2 | `scripts/context_budget_check.py` | 新增 | ① `--dispatch <派单件>` 校 `model_tier` 取值与「执行所需上下文」节存在；② `--lines` 输出 7 份 `虚拟团队/agents/*.md` 行数/字节；③ `--ratio 0.33 --baseline <bytes>` 判 ≤1/3；④ 指纹核调用 `fingerprint_check.py`，不复制算法 |
| 3 | `scripts/token_usage_report.py` | 新增 | 采集 `state/oneshot/*.log` 的 `usage`；`--compare <before.json> <after.json> --gate 0.30`；缺 usage 必须报「无 usage 记录」而非 0 |
| 4 | `虚拟团队/agents/tester.md` | 修改 | 瘦身至 ≤1/3（≤2,473 B / ≤35 行）；身份/职责/硬规矩/每回合产出四段仍在；红线编号 R1–R12 + R11.1 字面保留；必读顺序保留指针 |
| 5 | `orchestrator/v1/tests/test_form_precheck.py`、`test_context_budget_check.py`、`test_token_usage_report.py` | 新增 | 覆盖 C1–C6 与反例 R1–R5；不碰主仓业务文件与真实 `state/` |
| 6 | 交付件内「§试点记录表模板」 | 文档节 | 试点单号 / 角色 / 阶段 / 改前 inputTokens / 改后 inputTokens / 降幅 / `--gate 0.30` 判定 + 采集命令 |

**本单不得改**：`scripts/dispatch_template.md`、`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`orchestrator/v1/adapters/*`、`config/`、`data/`、`.gitignore`、其余 6 份 `虚拟团队/agents/*.md`。

## §二-B 备份范围

**不适用**（零写库、零快照）。

## §三 验收门槛

### §三-A 正向门槛（C1–C6）
- **C1 form_precheck 三档处理（按用户 2026-12-30 新口径）**：五检 = `## Evidence Matrix` 精确标题 / `解释器` 行（复用 `scripts/interpreter_version_check.py` 判定）/ 三必答三字段 / patch 含新增文件 / 交付路径在仓库根内。① **可自动补正**（标题级别归一为精确 `## Evidence Matrix`；缺 `解释器` 行或版本不符 → 以 `.venv/bin/python` 实测版本补写该行）→ 自动改写并打印「补正项 + 改前/改后」；② **不可自动补正**（三必答字段缺失、patch 无新增文件、路径越界）→ 打印「提示受理人补正」清单，**不阻断、不进退回重投循环**；③ **红线**：证据数字（E1–E5）与实质内容一律不得自动改写或代改，发现与实物不符按实质不合格照常打回。退出码：0=全过或已自动补正完毕；1=仍有需受理人补的项（输出清单，不阻断）。
- **C2 context_budget_check**：`model_tier` 缺失或取值不在 `{cheap,standard,strong}` → rc≠0；无「执行所需上下文」节 → rc≠0；`--lines` 能列出 7 份启动词行数/字节；对瘦身后 `tester.md` 判 ≤1/3 通过、对瘦身前基线判不通过。
- **C3 token_usage_report**：能解析 `state/oneshot/` 既有日志（如 DS-QA-341 13,933,374 in / DS-QA-344 12,644,225 in / DS-QA-343 2,956,007 in）输出表；`--gate 0.30` 降幅 0.30 通过、0.29 不通过；无 usage 记录时打印「无 usage 记录」且不得按 0 参与计算。
- **C4 tester.md 瘦身达标**：字节 ≤2,473、行数 ≤35；四段职责结构仍在；`R1`–`R12` 与 `R11.1` 编号字面全部仍在；必读顺序指针指向 `纲领/` 具体文件。
- **C5 复用不重复建设**：`form_precheck.py` 的解释器行判定引用/调用 `scripts/interpreter_version_check.py`（不重写版本解析）；`context_budget_check.py` 的指纹核调用 `scripts/fingerprint_check.py`（不重写 MD5 复算）；三脚本 `--help` 均可独立跑通，零依赖新增第三方包。
- **C7 三处一致（结案前必核）**：`纲领/05-公共条款.md` §十二（形式件受理人补齐、不退回）↔ `纲领/06-协议格式.md` §4 粗评模板「受理补正项」↔ `scripts/dispatch_template.md` 派单模板说明（第二批，728 结案后 PM 补写）三处口径一致；`form_precheck.py` 的「可自动补正 / 提示受理人」分级与 §十二 一致。三处任一缺位或口径矛盾 → 不得结案。
- **C6 自测与形式件**：3 个测试文件全绿；交付件含精确 `## Evidence Matrix` 七列 + `解释器` 行 `3.14.10` + 三必答声明；零写库、零改 `data/`、零改 `.gitignore`、零改本单边界外文件。

### §三-B 反例门槛（R1–R5）
- **R1 标题不精确**：交付件写 `### Evidence Matrix` 或 `Evidence Matrix（…）` → form_precheck 必须**自动补正**为 `## Evidence Matrix` 并打印补正记录（不是 FAIL、不是退回）。
- **R2 无新增文件的 patch**：仅改存量文件的 patch → form_precheck 不得报 PASS，也不得改 patch，输出「提示受理人补正」清单。
- **R3 路径越界**：交付路径写 `/home/super/...` 绝对路径或含 `../` → 必须报错（不得静默通过），输出提示受理人补正清单。
- **R4 混算/缺值当 0**：不同角色或不同阶段混算、usage 缺失按 0 计入降幅 → 必须报错，不得给出降幅数。
- **R5 瘦身删红线**：`tester.md` 删掉 `R1`–`R12` 编号或删掉必读顺序整段 → 必须判不达标。

**判定**：C1–C6 全过 + R1–R5 全按新口径处置（可自动补正的自动补正、不可的提示受理人补）才算交付完整；任一未验 = 交付不完整，PM 不予入库。

### §三-C 形式件新口径（用户 2026-12-30 指令，即日起生效）

- **形式件不再退回**：Evidence Matrix 标题级别、解释器版本行、三必答声明等**纯形式缺项**，受理时由 **PM / 守门人自行补齐**，并在台账登记「补了什么」。
- **分工**：`form_precheck.py` 能自动补正的自动补正（并打印补正记录）；不能自动补正的提示受理人补，**不进退回重投循环**。
- **红线**：证据数字与实质内容**不得代改**；实质不合格照常打回。
- 本条为 `form_precheck.py` 的设计口径与验收口径；是否写入 `纲领/05` 待用户点名后再议。

## §四 必读（定向，禁通读）

本派单件全文 → `虚拟团队/纲领/05-公共条款.md` §一（提示词五要素，只在要点处读）→ `虚拟团队/纲领/04-红线与约束.md`（R1–R12 + R11.1 编号表）→ `scripts/interpreter_version_check.py`（现有解释器行判定，复用）→ `scripts/fingerprint_check.py`（`dump`/`verify`/`verify-dispatch` 用法）→ `虚拟团队/agents/tester.md`（待瘦身件）。

**禁止**通读 `虚拟团队/05-台账.md`（8.7 MB）与 `00-任务闭环索引.md` 全文；查号/查状态只许 `tail` / `grep` 定向。此条同时是本单 ② 的自我示范。

## §五 试点与推广口径（PM 执行，开发只交付工具与模板）

- **试点单**（PM 在 734 结案后另派，不在本单）：首选 **DS-QA-369**（R11 复核 DS-DEV-728 attempt 6，待 728 seal）；备选：DS-DEV-732 补正件。选取规则：真实在办小单、角色=测试质量、单会话 token 可采集。
- **改前基线**：同角色同阶段历史会话 `usage`（`state/oneshot/*.log`：DS-QA-341 13.9M in、DS-QA-344 12.6M in、DS-QA-343 2.9M in），口径=**单会话 inputTokens**。
- **改后**：试点单会话 `usage`；降幅 = 1 − after / before。
- **门**：`token_usage_report.py --compare … --gate 0.30` rc=0（降幅 ≥30%）→ PM 另立推广单（其余 6 份启动词 + 第二批接线：`dispatch_template.md`「执行所需上下文」节、`queue_ticket.py` seal 前预检、usage 落盘）；rc≠0 → PM 回退 `tester.md` 并重新设计。
- 当前渠道（CodeBuddy 无头 / IDE 会话）在 `state/oneshot/` **无近期 usage 落盘**（最新 12-24），属已知缺口：本单交付件须写明采集口径与缺口处置建议（落盘点建议放第二批，不属本单施工）。

## §六 交付物与取证

- 交付件落 `虚拟团队/流转/_queue/outbox/DS-DEV-734.1/`（DONE + 交付 + patch 三件），格式按 `纲领/06-协议格式.md`。
- 交付件必含：`## Evidence Matrix`（七列，E1–E5 实算值）、`解释器` 行 `3.14.10`、三必答声明、§试点记录表模板、R1–R5 反例逐条实跑结果。
- patch 须含新增文件（本单 4 个新脚本 + 3 个新测试）。

## §七 零越权边界

不改他人在办文件（见 §二「本单不得改」）；不改 `data/`；不写库；不改 `.gitignore`；不代写他人交付件；不碰 `虚拟团队/05-台账.md` 与索引（协调线独占）。

## §八 后续流程

seal → PM 受理检查 → 粗评（PM 亲跑 C1–C7 + R1–R5）→ R11 独立复核（测试质量）→ 结案入库 → PM 派试点单（§五）。

**三处一致门**：C7 要求 `纲领/05` §十二、`纲领/06` §4 粗评模板、`scripts/dispatch_template.md` 三处口径一致。前两处 PM-1751 已落；模板一处因 DS-DEV-728 在办占用（其 patch 已落主仓工作树未提交）暂不动，待 728 结案后由 PM 补写并在台账登记——**734 结案前必须补齐并核对一致**。

## §九 依据

`虚拟团队/流转/顾问规格-token降本上下文瘦身-MUSE.md`（五步 + 验收判据）；`虚拟团队/纲领/05-公共条款.md` §一/§四/§十；`虚拟团队/纲领/01-状态与流程定义.md`。

## §十 Git 结案提交锁定

| 项 | 值 |
|---|---|
| ① 归属线 | 协调线（PM 结案提交，守门人不代提交） |
| ② 预取结案编号 | `PM-1746`（本线最大 PM-1745 +1；锁定 2026-12-30，漂移则重算并说明） |
| ③ 结案判据 | C1–C6 全过 + R1–R5 全拒 + R11 PASS + 无 CAVEAT 阻断项 |
| ④ 交付物边界 | 见下表，仅列本单文件 |

| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `scripts/form_precheck.py` | 新增 | ☑ 属本单 |
| 2 | `scripts/context_budget_check.py` | 新增 | ☑ 属本单 |
| 3 | `scripts/token_usage_report.py` | 新增 | ☑ 属本单 |
| 4 | `orchestrator/v1/tests/test_form_precheck.py` | 新增 | ☑ 属本单 |
| 5 | `orchestrator/v1/tests/test_context_budget_check.py` | 新增 | ☑ 属本单 |
| 6 | `orchestrator/v1/tests/test_token_usage_report.py` | 新增 | ☑ 属本单 |
| 7 | `虚拟团队/agents/tester.md` | 修改 | ☑ 属本单 |

> **边界声明**：结案提交仅覆盖上表文件；工作区其他未结案改动一律不纳入本次提交。提交走 `scripts/safe_commit.sh` 逐文件点名，禁 `git add -A`/`git add .`/裸 `git commit`。

## §十四 基线指纹（G-4）

| 文件 | size(B) | MD5 |
|---|---|---|
| `虚拟团队/agents/tester.md` | 7421 | `1a88110b0a4d1bb07fed0691b502eacd` |
| `scripts/interpreter_version_check.py` | 15517 | `a3e63a30eeccee40b9f0a1b45bee9d70` |
| `scripts/fingerprint_check.py` | 8527 | `131acaad791f853f9c915889c9f32395` |

## §十六 返工指令（attempt 3 · PM-1757）

R11（DS-QA-369，#756）结论 **FAIL / 打回**，1 项阻断：**C3 / R1** — `scripts/form_precheck.py` 未实现 2026-12-30 新口径的三档（`纲领/05-公共条款.md` §十二）。

实测（PM 复算复现，worktree 内）：反例 `### Evidence Matrix` / 缺 `解释器` 行 / 版本 `3.13.0` 均 rc=1、文件未改——仍按 fail-closed 阻断，属旧口径。

返工要求（只改 `form_precheck.py` 及其测试，其余 6 件不动）：

1. **可自动补正档**：`### Evidence Matrix` 级别归一为精确 `## Evidence Matrix`；缺 `解释器` 行或版本不符 → 以 `.venv/bin/python` 实测版本补写该行；**自动改写交付件副本并打印「补正项 + 改前/改后」**，五检继续往下跑（补正后该项判 PASS）。
2. **提示不阻断档**：三必答缺、patch 无新增文件、路径越界等——打印「提示受理人补正」清单，**不改 rc、不阻断**（rc 仍 0），不进退回重投循环。
3. **红线**：证据数字与实质内容不得自动改写；patch/证据件不自动改。
4. 测试相应更新（新增「自动补正后 PASS + 改前/改后回显」「不可自动补正 → 非阻断提示」用例），`pytest` 全过。
5. 交付件 Evidence Matrix 仍须精确标题 + `解释器` 行 + 三必答；patch 范围同 §二。

完成后落 outbox `DS-DEV-734.3/`，票 `inbox/DS-DEV-734.3.md`。
