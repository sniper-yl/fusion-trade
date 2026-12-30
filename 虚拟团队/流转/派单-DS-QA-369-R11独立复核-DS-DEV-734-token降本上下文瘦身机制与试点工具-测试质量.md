```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: [".worktrees/DS-DEV-734", "虚拟团队/流转/_queue/outbox/DS-DEV-734.2"]
  parallel_ok: true
```

# 派单：DS-QA-369 · R11 独立复核 DS-DEV-734 token 降本上下文瘦身机制与试点工具 · 测试质量

> **单号** DS-QA-369｜**索引** #756｜**派单回合** PM-1754（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`strong`
> **被复核单**：DS-DEV-734（#755）· 交付 attempt 2（outbox `DS-DEV-734.2`，已 seal + accepted_manifest）
> **施工形态**：开发在 worktree `.worktrees/DS-DEV-734`（基线 `17173240`）交付；**7 个新改文件只存在于 worktree / patch，主仓未应用**——复核须在 worktree 内或对干净树应用 patch 后执行，主仓直接跑 3 个新脚本会报 `No such file`。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #755 | 已派发 → 待复核（PM-1754，粗评通过） | PM 2026-12-30 |
| 交付件 | `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/交付-DS-DEV-734-token降本上下文瘦身机制与试点工具-开发.md` | 6,672 B / `cfe3d9e644654bcf6deebb0a42189971` | PM 2026-12-30 |
| patch | `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/patch-DS-DEV-734-token降本上下文瘦身机制与试点工具.patch` | 43,485 B / `93f9b0176aa9bebe240b0d7f7fa73635` | PM 2026-12-30 |
| PM 粗评 | `虚拟团队/流转/粗评-DS-DEV-734-token降本上下文瘦身机制与试点工具-PM.md` | 通过（可派 R11），受理补正项：无 | PM 2026-12-30 |

## §一 取件指纹（被复核单交付物，只读）

| 文件 | size(B) | MD5 |
|---|---|---|
| 交付件（outbox `DS-DEV-734.2/`） | 6672 | `cfe3d9e644654bcf6deebb0a42189971` |
| patch（outbox `DS-DEV-734.2/`） | 43485 | `93f9b0176aa9bebe240b0d7f7fa73635` |
| `虚拟团队/流转/粗评-DS-DEV-734-token降本上下文瘦身机制与试点工具-PM.md` | 3626 | `9121f8b982b92c297cddfb7d8cb6b7f2` |

## §二 复核判据（C1–C7，须独立复算，不采信交付件/PM 自述）

1. **C1 取件指纹 3/3**：§一表三件逐件实算一致；`fingerprint_check.py verify-dispatch --tid DS-DEV-734` PASS。
2. **C2 tester.md 瘦身**：在 `.worktrees/DS-DEV-734` 实测 `虚拟团队/agents/tester.md` ≤2,473 B 且 ≤35 行；R1–R12 + R11.1 共 13 条编号字面逐条在文；主仓同文件 7,421 B（未应用，属预期，作对照基线）。
3. **C3 form_precheck 五检 fail-closed**：`.venv/bin/python .worktrees/DS-DEV-734/scripts/form_precheck.py <典型交付件>` 复跑；任一纯形式缺项命中规则：可自动补正 → 补正并回显前后；不可 → 非阻断提示；**证据数字与实质永不代改**；不进入退回重投循环（纲领/05 §十二）。
4. **C4 context_budget 对账**：`context_budget_check.py --dispatch`（model_tier=strong + 「执行所需上下文」节）PASS；`--ratio --baseline 7421 --file 虚拟团队/agents/tester.md` 在 worktree PASS（2,021 B ≤ 阈值）、在主仓 FAIL——两侧都跑，FAIL 属自证判别力，不算缺陷。
5. **C5 token_usage_report 真值**：`--oneshot-dir orchestrator/v1/state/oneshot` 能解析出真实 usage（历史对照 DS-QA-341 13,933,374 in / DS-QA-343 2,956,007 in 量级）；缺 usage 记录时报「无 usage 记录」而非 0。
6. **C6 测试与边界**：worktree 内 `pytest` 3 个新测文件（28 例）全过；patch 触碰面恰好 7 件（3 脚本 + 3 测试 + `虚拟团队/agents/tester.md`），与派单 §二边界一致；未触碰 `dispatch_template.md`/`queue_ticket.py`/`queue_monitor.py`/`adapters/*`/`config/`/`data/`/纲领正文。
7. **C7 三处一致（结案前置门，本单只核 2/3）**：`纲领/05-公共条款.md` §十二 与 `纲领/06-协议格式.md` §4 已落（VERSION v2026-12-30.1）；第三处 `scripts/dispatch_template.md` 待 DS-DEV-728 返工件结案后由 PM 补写——R11 报告须注明「第三处未落，C7 以 2/3 + 结案前补齐为条件通过」。

## §三 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；三必答齐全；结论 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 不采信开发/PM 自述，全部命令独立实跑落盘留证；禁写库、禁改 `data/`、禁改纲领正文、禁代签结案。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。

## §四 试点说明（本单不执行）

本单**不是** token 降本试点单：试点须在 734 结案（瘦身后 `tester.md` 入库生效）后另派（顺延 DS-QA-370），改前基线取同角色同阶段历史 usage，改后取试点单会话 usage，`token_usage_report.py --compare --gate 0.30` 判定；本单只独立核实采集工具可用。
