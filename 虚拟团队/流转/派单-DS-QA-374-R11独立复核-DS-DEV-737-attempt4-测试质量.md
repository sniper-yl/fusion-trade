```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-737.4", ".worktrees/DS-DEV-737", "/tmp/qa_737*"]
  parallel_ok: true
```

# 派单：DS-QA-374 · R11 独立复核 DS-DEV-737（#761）敏感内容外发路由 attempt 4（C-1 返工）· 测试质量

> **单号** DS-QA-374｜**索引** #765｜**派单回合** PM-1774（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`strong`
> **被复核单**：DS-DEV-737（#761）· attempt 4 交付（outbox `DS-DEV-737.4`，已 seal 16:42:31；PM 粗评通过 PM-1774）
> **前置**：R11 DS-QA-372（#763）PASS_WITH_CAVEAT → PM-1771 裁定 C-1（P1）实质缺口打回 → attempt 4 返工（§十六）

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #761 | 已派发 → 待复核（PM-1774，粗评通过） | PM 2026-12-30 |
| 交付件 | `_queue/outbox/DS-DEV-737.4/` | 交付件 10,861B、patch 35,968B（4 文件 +695 行）、DONE 251B 齐 | PM 2026-12-30 |
| 施工 worktree | `.worktrees/DS-DEV-737` | detached `17ece60a`（派单基线）；4 件实算指纹与交付表一致 4/4 | PM 2026-12-30 |
| patch 可应用 | `git archive 17ece60a` / `HEAD` 临时树 `git apply --check` | APPLY_OK | PM 2026-12-30 |
| 纲领 §十三 逐字 | 派单 §三 原文块 vs `纲领/05-公共条款.md` §十三 | 910 字符逐字一致（E2 VERBATIM_OK 1716B）；§十三.3 已改「人名（真实姓名）」 | PM 2026-12-30 |
| 定向测试 | worktree 内 `pytest orchestrator/v1/tests/test_outbound_guard.py -q` | 16 passed（attempt 2 为 11） | PM 2026-12-30 |
| 主仓现状 | 主仓未应用本 patch（并行单在途，不碰） | 复核以 worktree + outbox 为准 | PM 2026-12-30 |

## §一 取件指纹

| 文件 | size(B) | MD5 |
|---|---|---|
| `.worktrees/DS-DEV-737/scripts/outbound_guard.py` | 16445 | `abe89f29cd42ba79a95debd802473b40` |
| `.worktrees/DS-DEV-737/config/outbound_route.yaml` | 2404 | `4dcc963884800f7c7f3b77122acc311f` |
| `.worktrees/DS-DEV-737/orchestrator/v1/tests/test_outbound_guard.py` | 12976 | `efc91aa83b55cdd76dd4a76be942f7eb` |
| `.worktrees/DS-DEV-737/虚拟团队/纲领/05-公共条款.md` | 37567 | `a6473633afb1761c919eb57d33294fc5` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-737.4/交付-DS-DEV-737-敏感内容外发路由-开发.md` | 10861 | `f69a95944bd57f73b002439686f54c95` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-737.4/patch-DS-DEV-737-敏感内容外发路由.patch` | 35968 | `9fbd1bd271a6b7dfb2e1cb88d8a3d62c` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-737.4/DONE_DS-DEV-737.md` | 251 | `7663f48098a390dd4926a8ebd73a2a5b` |
| `虚拟团队/流转/粗评-DS-DEV-737-敏感内容外发路由-attempt4-PM.md` | 4008 | `5ab7c82eaef3fe97f3fd397e36cf03db` |

## §二 复核判据（C-1 返工必核 + C1–C6 + R1–R5）

1. **C-1 必改清单（重点）**：以下输入必须判档 2 `mask` 且打码不可逆、原文不落日志——键值形态密钥（`password=hunter2`、`db_password: hunter2`、`secret=abc`、`AWS_SECRET_ACCESS_KEY=xxx`、`api_key=...`、`APIKEY:`、`apikey=`、`access_token=`，键名大小写不敏感、`=`/`:`/中文冒号/空格分隔）；账号形态（`账号 alice`、`账号：alice`、`用户 bob`）；反斜杠本地路径（`C:\Users\...`）；中文命门路径（`scoring 模块`、`factor 目录` 等）。反例 `今天天气不错` / `PM 角色很忙` / 普通相对路径不得误判。
2. **C-3 条款↔实现一致**：`纲领/05 §十三.3` = 「人名（真实姓名）」；角色名（PM/开发/守门人）不误伤；真实姓名打码。
3. **C1 三档分类**：档 1 因子名逐票核 `config/factor_catalog.json`（只读，104,042B / `a456070f…`）、档 3 比例阈值可配；大小写不敏感、支持中文、可复现。
4. **C2 裁决输出**：档 1 → `reroute_trusted`（第一顺位 `kaggle-ollama`，兜底 magpie 主力组/模搭，禁 `freecode-bridge`/`Pirten`）；档 2 → `mask`；档 3 → `block`（不打码硬发）；纯函数零网络。
5. **C3 台账留痕**：`outbound_trace.jsonl` 追加 + flock；档 2 只写打码后文本；写失败 `.fail` + 告警。
6. **C4 契约文件**：`config/outbound_route.yaml` 通道/打码规则/阈值/schema fail-closed。
7. **C5 用户两条验收**：带因子名 → 改道可信通道 + trace 留痕；带假 Key → 打码且 trace 无明文。
8. **C6 形式**：Evidence Matrix 七列 + `解释器` 行 `3.14.10`；三必答齐全；§十三 与派单 §三 原文块逐字一致；`VERSION.md` 未改（§十三 指纹登记留待 PM 结案入库，C-6 口径不变）。
9. **R1–R5 反例**：大小写/路径关键词、四类标识全打码、整段拦截不打码、trace 写失败 `.fail`、零网络、无 skip/xfail。

## §三 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；三必答齐全；结论 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 不采信开发/PM 自述，全部命令独立实跑落盘留证；在 `.worktrees/DS-DEV-737` 只读或 `/tmp/qa_737*` 沙箱复算，结案同批清理；禁写库、禁改 `data/`、禁改主仓、禁代签。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。
