```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-737.2", ".worktrees/DS-DEV-737", "/tmp/qa_737*"]
  parallel_ok: true
```

# 派单：DS-QA-372 · R11 独立复核 DS-DEV-737（#761）敏感内容外发路由三档机器把关 · 测试质量

> **单号** DS-QA-372｜**索引** #763｜**派单回合** PM-1768（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`strong`
> **被复核单**：DS-DEV-737（#761）· attempt 2 交付（outbox `DS-DEV-737.2`，已 seal；PM 粗评通过 PM-1768）

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #761 | 已派发 → 待复核（PM-1768，粗评通过） | PM 2026-12-30 |
| 交付件 | `_queue/outbox/DS-DEV-737.2/` | 交付件 10,994B、patch 31,654B（4 文件 632 行）、DONE 255B 齐 | PM 2026-12-30 |
| 施工 worktree | `.worktrees/DS-DEV-737` | detached `17ece60a`（派单基线）；4 件实算指纹与交付表一致 4/4 | PM 2026-12-30 |
| patch 可应用 | `git archive 17ece60a` 临时树 `git apply --check` | APPLY_OK | PM 2026-12-30 |
| 纲领 §十三 逐字 | 派单 §三 代码块 vs `纲领/05-公共条款.md` §十三 | 915 字符逐字一致 | PM 2026-12-30 |
| 定向测试 | worktree 内 `pytest orchestrator/v1/tests/test_outbound_guard.py -q` | 11 passed | PM 2026-12-30 |
| 主仓现状 | 主仓未应用本 patch（并行单在途，不碰） | 复核以 worktree + outbox 为准 | PM 2026-12-30 |

## §一 取件指纹

| 文件 | size(B) | MD5 |
|---|---|---|
| `.worktrees/DS-DEV-737/scripts/outbound_guard.py` | 15783 | `c91b48ad1b8d2e3bbc8a973d1ff8e2cc` |
| `.worktrees/DS-DEV-737/config/outbound_route.yaml` | 2127 | `c57e97e0247dd7a71f500bebd654ffb8` |
| `.worktrees/DS-DEV-737/orchestrator/v1/tests/test_outbound_guard.py` | 9750 | `4b74a998fee6b186acae492601a9f6b1` |
| `.worktrees/DS-DEV-737/虚拟团队/纲领/05-公共条款.md` | 37579 | `768f6e88f959f0cddb488a5d344d650c` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-737.2/交付-DS-DEV-737-敏感内容外发路由-开发.md` | 10994 | `dc0ab0506f104ec06e2d090587cca23a` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-737.2/patch-DS-DEV-737-敏感内容外发路由.patch` | 31654 | `8768096e958d19b33ff363380ac81b67` |
| `虚拟团队/流转/粗评-DS-DEV-737-敏感内容外发路由-PM.md` | — | （PM 件，辅证） |

## §二 复核判据（C1–C6 + R1–R5，独立复算）

1. **C1 三档分类**：`classify(text)` 档 1 命中 §三.1/2（因子名逐票核 `config/factor_catalog.json`）、档 2 命中 §三.3、档 3「整段以命门关键词为主体」比例阈值可配（默认值见 `config/outbound_route.yaml`）；大小写不敏感、支持中文、可复现。
2. **C2 裁决输出**：档 1 → `reroute_trusted`（第一顺位 `kaggle-ollama`，兜底 magpie 主力组/魔搭，禁免费聚合/广告通道）；档 2 → `mask`（Key/账号/路径/人名打码，不可恢复、不落原文）；档 3 → `block`（拦截提示、不打码硬发）；纯函数零网络。
3. **C3 台账留痕**：`orchestrator/v1/state/outbound_trace.jsonl` 追加 + flock；档 2 只写打码后文本；写失败落同级 `.fail` + 告警，不静默。
4. **C4 契约文件**：`config/outbound_route.yaml` 含可信组通道清单 + 第一顺位 `kaggle-ollama` + 兜底 + 档 2 打码规则 + 档 3 阈值；schema 异常 fail-closed。
5. **C5 用户两条验收**：带因子名请求 → 改道可信通道 + trace 留痕；带假 Key 请求 → 打码且 trace 无明文。
6. **C6 形式**：Evidence Matrix 七列 + `解释器` 行 `3.14.10`；三必答齐全；`纲领/05` §十三 与派单 §三 逐字一致（915 字符）。
7. **R1–R5 反例**：因子名大小写/路径关键词、四类标识全打码、整段拦截不打码、trace 写失败 `.fail`、纯函数零网络、因子目录只读无 skip/xfail。

## §三 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；三必答齐全；结论 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 不采信开发/PM 自述，全部命令独立实跑落盘留证；在 `.worktrees/DS-DEV-737` 或 `/tmp/qa_737*` 沙箱复算，结案同批清理；禁写库、禁改 `data/`、禁改主仓、禁代签。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。
