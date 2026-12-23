# 粗评：DS-DEV-357 · 自流转框架修复批（D1–D8 + D9）· PM

> **单**：DS-DEV-357（#696，执行中→暂缓·停投）｜**回合**：PM-1573
> **交付件**：`交付-DS-DEV-357-自流转框架修复批-开发.md`（22,594B / 19:53）+ `patch-DS-DEV-357-…patch`（98,956B / 19:31，基线 `689d8be`）
> **回执**：`sessions/dev/DONE_DS-DEV-357.md`（5,875B / 19:54，`stage: check`）
> **结论**：**PASS**（A 流程/交付面 + B 产品面均达标；2 项 CAVEAT 登记，均不阻断）

---

## A. 流程 / 交付面（亲核，独立重跑）

| # | 核项 | PM 实测 | 与交付自述 |
|---|---|---|---|
| A1 | 三件齐 | 交付件 22,594B + patch 98,956B + 回执 5,875B | ✅ |
| A2 | 受理闸门（三必答字面） | `sign_gate.validate_deliverable(text, role='DEV')` → `(True, [])` | ✅ |
| A3 | patch 可应用 | 独立 worktree `/tmp/pm357r` @ `689d8be`：`git apply --check` rc=0 → `git apply` rc=0 | ✅ |
| A4 | diff 域 | 23 文件：`orchestrator/v1/**` 20 + `scripts/close_release.py` + `scripts/escalations_notify.py`(新) + `scripts/dispatch_template.md` + `纲领/06`（仅示例段）；**零 `data/`、零 `SL-*`** | ✅ |
| A5 | 回归（独立跑） | `orchestrator/v1` `unittest discover -p "test_*.py"` → **91 OK**；`tests/test_dev357_fixes.py` **10 OK**；`tests/test_adapters.py` **41 OK**；`tests/test_zcode_adapters.py` **34 OK** | ✅（交付自述 pytest 全量有 5 项既存红，PM 用 unittest 复跑未见红，登记为 CAVEAT-1） |
| A6 | D9 配置 | `agents.yaml` `ar` 链 = `[zcode_app, zcode_oneshot, fs_queue]`（guardian/supervisor 同） | ✅ |
| A7 | 06 改动性质 | diff 仅 +13 行「执行方回执 front-matter 示例」，自带「属示例补全、非规则变更」声明，无规则正文改动 | ✅（须 PM 更新 VERSION 指纹，见 CAVEAT-2） |
| A8 | 零写库 | patch 无 `data/` 路径；交付件声明零写库 | ✅ |

## B. 产品面（功能完整性 / 可用性 / 价值）

- **功能完整性**：D1 测试隔离（合成 TID/rebind）、D2 回执 stage 口径、D3 三守卫、D4 指针兼容、D5 落盘闸门 + `.resp.md`、D6 `escalations_notify.py`、D7 QA 交付件认 `复核报告-*`、D8 `close_release` `new_src` 降级/白名单、D9 `-32004` 分治 + 链式降级 + 三条链补 oneshot——**逐项有落点**（见交付 §一/§二）。
- **可用性**：D9 直接回应「常驻会话唤醒不了」的用户问题；D6 让 L3/L4 告警从"写文件没人看"变成有外发消费者。
- **价值**：本批是"把骨架从『能跑』推到『可靠』"的关键一步；同时给方案 A（目录待办盘）留好了接缝（D4/D5/D7 都可复用）。
- **未回退检查**：DS-DEV-356 已结案的 15 文件行为由 91 用例覆盖，未见回退。

## C. CAVEAT（登记，不阻断）

1. **C-1 测试口径差**：交付称 `pytest -q .` 有 5 项既存红（`tests/test_zcode_adapters.py::TestZcodeApp::*`），PM 用 `unittest` 独立复跑同目录 **34 OK / 全绿**。二者差异属测试运行器/环境（`FT_ZCODE_MODE`）不同，非交付缺陷；**R11 须用同一命令口径复核并给结论**。
2. **C-2 纲领 06 指纹**：06 已因示例段变化（`sha256=33312e9e…`），**PM 须在本次受理批内更新 `VERSION.md` 指纹与合计**，否则其他会话开工自检会报版本不一致。
3. **C-3 卡片阶段口径（流程）**：本单派/建卡走「已派发→check」，执行方按卡片实态写 `stage: check`；而 `advance` 在索引改「执行中」时把卡片推到 `dev`，导致回执 `stage` 与卡片不符（本回合已按"卡片实态"恢复，见台账）。**根治归 DS-DEV-358/后续单**（建卡即按执行态落位，或收取时接受"本卡曾处阶段"）。

## D. 结论与动作

- **粗评 PASS** → 放行 R11 **DS-QA-340（#697）**（判据 C1–C10 已落派单件，含落盘硬要求）。
- 索引 #696 → **暂缓**（按 #694 先例：DEV 卡进 test 会自动向 qa 投 PENDING，与独立 R11 卡 #697 重复复核 → 停投，R11 由 #697 承载）；#697 解除暂缓 → **待复核**（QA 承接）。
- 代码 23 文件按名入主仓；VERSION 06 指纹同批更新。

*PM · 2026-12-23 · PM-1573 · 粗评 DS-DEV-357 PASS（放行 DS-QA-340）*