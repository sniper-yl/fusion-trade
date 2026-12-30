# PM 粗评 · DS-DEV-737 · 敏感内容外发路由（attempt 4 · C-1 返工）

> **性质**：PM 粗评，**非独立复核**（R11 独立复核由 DS-QA-374 承接，PM 不自兼、不产 `复核报告-*.md`）。
> **粗评人**：PM｜**粗评时间**：2026-12-30｜**回合**：PM-1774
> **对象**：`_queue/outbox/DS-DEV-737.4/`（交付件 `交付-DS-DEV-737-敏感内容外发路由-开发.md` 10,861B / `f69a95944bd57f73b002439686f54c95`；patch 35,968B / `9fbd1bd271a6b7dfb2e1cb88d8a3d62c`；`DONE_DS-DEV-737.md` 251B / `7663f48098a390dd4926a8ebd73a2a5b`；evidence 齐）
> **派单依据**：`派单-DS-DEV-737-敏感内容外发路由-开发.md`（#761，含 §十六 返工指令 · PM-1771 裁定）
> **前置**：R11 DS-QA-372（#763）PASS_WITH_CAVEAT → PM-1771 裁定 C-1 实质缺口打回 dev（attempt 3 票作废，auto_issue 出 `.4` 票，手工通道 `hand@user-opencode-DS-DEV-737.4` 施工）

## 一、粗评方法

PM 只读核对 + 在**独立 worktree `.worktrees/DS-DEV-737`（detached `17ece60a`，派单基线）** 内实跑与探针，不碰主仓残留。

## 二、核对项

| # | 项 | PM 核对结果 |
|---|---|---|
| 1 | 交付物齐全 | 交付件 + patch（4 文件：`config/outbound_route.yaml` 新增 55 行、`scripts/outbound_guard.py` 新增 350 行、`orchestrator/v1/tests/test_outbound_guard.py` 新增、`虚拟团队/纲领/05-公共条款.md` +20 行）+ DONE + evidence 齐，封章在位（seal 16:42:31） |
| 2 | patch 可干净应用 | `git archive 17ece60a` 与 `git archive HEAD` 两处临时树 `git apply --check` 均 **APPLY_OK**（rc=0）；`_check_patch` 实调返回 True（注：16:42:25 曾一次 seal_fail「patch 可应用」，16:42:31 重封通过，现测稳定） |
| 3 | 四件实算指纹 | `.worktrees/DS-DEV-737` 实测与交付 §五 一致：`outbound_route.yaml` 2404B `4dcc9638…`、`outbound_guard.py` 16445B `abe89f29…`、`test_outbound_guard.py` 12976B `efc91aa8…`、`纲领/05-公共条款.md` 37567B `a6473633…` |
| 4 | C-1 必改复测（PM 独立探针） | 13 组漏判输入全部判 **档 2**：`password=hunter2`、`db_password: hunter2`、`secret=abc`、`AWS_SECRET_ACCESS_KEY=xxx`、`api_key=abcd1234`、`APIKEY:xyz`、`apikey=qq`、`access_token=tok`、`账号 alice`、`账号：alice`、`用户 bob`、`C:\Users\q\a.txt`、`scoring 模块的权重`/`factor 目录下的配置`（后两项为档 1）；反例 `今天天气不错`/`PM 角色很忙`/`请把 a/b 目录看一下` 均 **档 0**（不误伤） |
| 5 | C-3 条款同步 | `纲领/05 §十三.3` 已改为「人名（真实姓名）」；派单 §三 原文块与纲领 §十三 正文逐字一致（排除 PM-1771 注记行后 910 字符 VERBATIM 相等，E2 `VERBATIM_OK 1716 bytes`）；角色名不误伤（`PM 角色很忙` → 档 0） |
| 6 | C-4/C-5 同批修正 | 交付 §二/§三 已列明口径修正；`VERSION.md` 未改（§十三 新指纹登记留待 PM 结案入库时做，C-6 口径不变） |
| 7 | 单测回归 | `PYTHONPATH=scripts:orchestrator/v1:. pytest orchestrator/v1/tests/test_outbound_guard.py -q` → **16 passed**（attempt 2 为 11 passed，新增 C-1 覆盖 5 条） |
| 8 | 边界 | 未改 `config/factor_catalog.json`（104,042B `a456070f…` 只读）；未声称 magpie 层已完成物理通道切换；未写台账/索引；只动 4 个声明文件 |

## 三、结论

**粗评通过，转 R11 独立复核（DS-QA-374，#765，新取号，P1）。**

R11 重点核：
1. C-1 全部必改清单逐条实测（键值形态密钥/账号/反斜杠与中文命门路径/`{{...}}` 模板形态），确认判档 2 且打码不可逆、原文不落日志；
2. C-3 条款↔实现一致（角色名不误伤、真实姓名打码）；
3. C1–C5 原判据不回归（档 1 改道 kaggle-ollama、档 3 拦截不打码硬发、trace 留痕、schema fail-closed、两条用户验收）；
4. §十三 与派单 §三 原文块逐字一致；`VERSION.md` 尚未登记（结案入库时 PM 补）。
