# PM 粗评 · DS-DEV-737 · 敏感内容外发路由（三档机器把关）

> **性质**：PM 粗评，**非独立复核**（R11 独立复核由 DS-QA-372 承接，PM 不自兼、不产 `复核报告-*.md`）。
> **粗评人**：PM｜**粗评时间**：2026-12-30｜**回合**：PM-1768
> **对象**：`_queue/outbox/DS-DEV-737.2/`（交付件 `交付-DS-DEV-737-敏感内容外发路由-开发.md` 10,994B / `dc0ab0506f104ec06e2d090587cca23a`；patch 31,654B / `8768096e958d19b33ff363380ac81b67`；`DONE_DS-DEV-737.md` 255B）
> **派单依据**：`派单-DS-DEV-737-敏感内容外发路由-开发.md`（#761）

## 一、粗评方法

PM 只读核对 + 在**独立 worktree `.worktrees/DS-DEV-737`（detached `17ece60a`，派单基线）** 内实跑，不写主仓（主仓有并行单在途改动，不碰）。

## 二、核对项

| # | 项 | PM 核对结果 |
|---|---|---|
| 1 | 交付物齐全 | 交付件 + patch（4 文件 632 行）+ DONE + evidence 齐，封章 `DONE` 在位 |
| 2 | patch 可干净应用 | `git archive 17ece60a` 临时目录 `git apply --check` → **APPLY_OK**（rc=0） |
| 3 | 四件实算指纹 | `.worktrees/DS-DEV-737` 实测与交付 §五 表逐行一致：`scripts/outbound_guard.py` 15783B `c91b48ad…`、`config/outbound_route.yaml` 2127B `c57e97e0…`、`orchestrator/v1/tests/test_outbound_guard.py` 9750B `4b74a998…`、`纲领/05-公共条款.md` 37579B `768f6e88…`（4/4） |
| 4 | 拦截清单原文逐字 | 派单 §三 代码块 915 字符 vs `纲领/05-公共条款.md` §十三 915 字符，**逐字一致（VERBATIM True）**；只追加 §十三，不改前文 |
| 5 | 测试实跑 | `PYTHONPATH=scripts .venv/bin/python -m pytest orchestrator/v1/tests/test_outbound_guard.py -q` → **11 passed**（含两条用户验收：带因子名 `IC_1D`/`alpha_5d` → 档 1 `reroute_trusted` 目标 `kaggle-ollama` + trace 留痕；带假 Key → 档 2 `mask` 且 trace 不落原文） |
| 6 | C1–C6 覆盖 | 测试含 R1 因子名单逐票/路径关键词、R2 四类标识打码、R3 整段拦截不打码、C3 trace 写失败 `.fail`+告警、C4 路由 schema fail-closed、R4 纯函数零网络、R5 因子目录只读无 skip/xfail；C6 Evidence Matrix 七列 + 解释器行齐 |
| 7 | 边界 | 交付自述「未声称 magpie 层已完成物理通道切换」；档 2 只写打码后文本、不落原文 |

## 三、结论

**粗评通过**，转 R11 独立复核（DS-QA-372，#763）。R11 重点核：① 三档判定阈值可配且默认值合理（C1 档 3「显著比例」）；② 打码不可逆（R2）；③ trace 写失败 `.fail` 不静默（C3）；④ 4 件与基线 `17ece60a` 的 diff 边界（只碰这 4 件）。

**未做**：未将 patch 应用到主仓（留待 R11 通过 + 结案入库时由 PM 统一落主仓）。
