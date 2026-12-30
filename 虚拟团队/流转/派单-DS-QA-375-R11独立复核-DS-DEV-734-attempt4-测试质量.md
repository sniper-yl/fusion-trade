```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-734.4", ".worktrees/DS-DEV-734", "虚拟团队/流转/_evidence/PM-1776-734-受理复核", "/tmp/qa_734*"]
  parallel_ok: true
```

# 派单：DS-QA-375 · R11 独立复核 DS-DEV-734（#755）token 降本（一）上下文瘦身 attempt 4 返工 · 测试质量

> **单号** DS-QA-375｜**索引** #766｜**派单回合** PM-1776（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-734（#755）· attempt 4 返工交付（outbox `DS-DEV-734.4`，已 seal 13:17:47；PM 粗评通过 PM-1776）
> **前置**：R11 DS-QA-369 FAIL/打回（`form_precheck.py` 未实现「可自动补正」三档）→ attempt 4 返工（§十六）
> **来源**：`顾问规格` token 降本（一）+ 派单 §三 C1–C7 + §十六 返工指令

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #755 | 待复核（PM-1776，粗评通过） | PM 2026-12-30 |
| 交付件 | `_queue/outbox/DS-DEV-734.4/` | 交付件 8,197B、patch 56,424B（7 文件）、DONE 251B 齐 | PM 2026-12-30 |
| 施工 worktree | `.worktrees/DS-DEV-734` | detached `17173240`（派单基线）；7 件实算指纹与派单一致 | PM 2026-12-30 |
| patch 可应用 | `git archive 17173240` 临时树 `git apply --check` | APPLY_OK（rc=0） | PM 2026-12-30 |
| 定向测试 | worktree 内 `pytest test_form_precheck test_context_budget_check test_token_usage_report -q` | 28 passed | PM 2026-12-30 |
| **E1 证据异常** | 见 §一 特别提示 | 原 E1 六组 `rc=2`、标题却 rc=0；PM 已 worktree 内重实跑替代（`_evidence/PM-1776-734-受理复核/E1-PM重实跑.txt`），原件备份 `E1-原件备份.txt` | PM 2026-12-30 |
| 主仓现状 | 主仓无 `form_precheck.py` 等 7 件（改动全在 worktree，未碰主仓） | 复核以 worktree + outbox 为准 | PM 2026-12-30 |

## §一 取件指纹

| 文件 | size(B) | MD5 |
|---|---|---|
| `.worktrees/DS-DEV-734/scripts/form_precheck.py` | 13929 | `4715cffdff5d291a42ac6fce768dd97b` |
| `.worktrees/DS-DEV-734/scripts/context_budget_check.py` | 5310 | `6b67a48f61fe3b1b62a9b7dc602d7915` |
| `.worktrees/DS-DEV-734/scripts/token_usage_report.py` | 6532 | `471c914b12e6568b59fb49b33b41387b` |
| `.worktrees/DS-DEV-734/orchestrator/v1/tests/test_form_precheck.py` | 10202 | `554fdcdfd28137d60d66f5cbfd33bfe7` |
| `.worktrees/DS-DEV-734/orchestrator/v1/tests/test_context_budget_check.py` | 3696 | `45e8264567b82d12bd2023049fcff8fc` |
| `.worktrees/DS-DEV-734/orchestrator/v1/tests/test_token_usage_report.py` | 4499 | `b086ef433f2251a0284ab235cbe793f1` |
| `.worktrees/DS-DEV-734/虚拟团队/agents/tester.md` | 2021 | `4bcf3add635727acab6cc0f91d2f0ede` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-734.4/交付-DS-DEV-734-token降本上下文瘦身机制与试点工具-开发.md` | 8197 | `9c3645f3e18280fdd7c2e24d82a81bc0` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-734.4/patch-DS-DEV-734-token降本上下文瘦身机制与试点工具.patch` | 56424 | `85e69be1f993041e63c8406b6d497044` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-734.4/DONE_DS-DEV-734.md` | 251 | `7ebe8df7c180efb4fa09a87312cda3df` |
| `虚拟团队/流转/粗评-DS-DEV-734-token降本上下文瘦身机制与试点工具-attempt4-PM.md` | 4202 | `df56a2a01bd9e8f13ce95c9528ef5900` |

> **§一 特别提示（E1 证据异常，R11 必读）**：原 outbox `evidence/E1_form_precheck.txt` 六组命令全部 `rc=2 can't open file`（施工会话在主仓根目录执行、脚本仅存于 worktree），小节标题却写「PASS rc=0」——证据与实物不符。实质功能经 PM 于 worktree 内重实跑全部成立（`rc=0`）。**R11 须以「PM 复跑件 `_evidence/PM-1776-734-受理复核/E1-PM重实跑.txt` + 独立重放」为准**；不得仅以原件标题行/正文矛盾打回，但须核验 PM 复跑输出可独立重放。原件备份 `E1-原件备份.txt`（零改动）。

## §二 复核判据（C1 返工必核 + C2–C7 + R1–R5）

1. **C1 三档（重点返工项）**：可自动补正（`### Evidence Matrix`/`Evidence Matrix（…）`归一为精确 `## Evidence Matrix`、缺 `解释器` 行以实测版本补写、版本不符改写）→ 自动改写交付件副本 + 打印改前/改后 + 补正后 PASS `rc=0`；不可自动补正（三必答缺/patch 无新增/路径越界）→ 打印「提示受理人补正」清单、**不阻断 `rc=0`、不进退回重投循环**；红线：证据数字（size/MD5/产物路径）与 patch **一律不被自动改写**。逐条独立重放 6 组命令 + 核对 PM 复跑件。
2. **C2 context_budget**：`model_tier` 缺失/非法（非 cheap/standard/strong）→ `rc≠0`；无「执行所需上下文」节 → `rc≠0`；`--lines` 列 7 份；`--ratio 0.33 --baseline 7421` 瘦身后 PASS、瘦身前 FAIL。
3. **C3 token_usage_report**：解析既有 oneshot 日志；`--compare before.json after.json --gate 0.30`；真值比对。
4. **C4 tester.md 瘦身**：≤2,473B / ≤35 行（实算 2,021B / 29 行）；四段职责结构在；`R1–R12`+`R11.1` 字面全在；必读指针指向 `纲领/` 具体文件。
5. **C5 复用不重复建设**：form_precheck 调 `interpreter_version_check`、context_budget_check 调 `fingerprint_check.py verify-dispatch`，不重写。
6. **C6/C7 形式**：Evidence Matrix 七列 + `解释器` 行 `3.14.10` + 三必答；C7 第三处（dispatch_template.md）随 728 结案后补写（2/3 条件通过口径）。
7. **R1–R5 反例**：大小写/路径关键词、三必答全打码、整段拦截不打码、写失败 `.fail`、零网络、无 skip/xfail。

## §三 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；三必答齐全；结论 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 不采信开发/PM 自述，全部命令独立实跑落盘留证；在 `.worktrees/DS-DEV-734` 只读或 `/tmp/qa_734*` 沙箱复算，结案同批清理；**evidence 命令一律绝对路径或在 worktree 目录内执行**（防 `can't open file` 假证据，PM-1776 流程改进项）；禁写库、禁改 `data/`、禁改主仓、禁代签。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。
