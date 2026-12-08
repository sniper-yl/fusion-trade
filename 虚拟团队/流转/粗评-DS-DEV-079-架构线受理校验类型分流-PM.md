# 粗评：DS-DEV-079 · 架构线交付件受理/校验类型分流（FAIL · 打回 dev）

> **评者**：项目经理（PM）　**回合**：PM-1145　**对象**：`交付-DS-DEV-079-架构线受理校验类型分流-开发.md` + 工作区代码（`orchestrator.py` accept_prefixes/find_deliverable/accept 子步、`sign_gate.py` RULING_FIRST_LINES/validate_deliverable、`tests/test_accept_routing_079.py` 14 测）

## 一、结论：FAIL（受理子步已过、粗评不通过，sign review --back-to dev）

**接线缺陷（生产路径死代码）**：`cmd_sign` 第 410 行 `line = task.get("line") or sm.line_section(tid)` 取到的是**线别**（任务卡 `line` 字段恒为 `DS`/`SL`，`line_section` 亦只返回 DS/SL），而本单判据写的是 `line == "AR"`（**角色段**，`role_segment` 才产生 DE/DEV/QA/AR）。两者永不相等 → `accept_prefixes` 恒返回 `("交付-",)`、`validate_deliverable` 裁定分流恒拒 → **AR 段裁定件在生产路径永远无法被受理**。

**实证**（PM 本机）：
- `sign --id DS-AR-071 --step accept` → `⛔ 流转区无 交付-*DS-AR-071*.md（交付件缺失）→ 打回 dev`（实际 `裁定-DS-AR-071-*.md` 在流转区、`validate_deliverable(t, line="AR")=(True,[])`）
- `cmd_sign` 实参复现：`line='DS'` → `accept_prefixes=('交付-',)` → AR-071 裁定件永不可达
- 14 测全绿但**测不到该缺陷**：`test_accept_routing_079.py` 的 `_run_accept` 硬编码传 `line="AR"`（绕过了任务卡真实字段来源），属"纯函数测了、接线没测"——恰是本单要修的那类问题的镜像

## 二、修法建议（不代写，方向供参考）

在 `cmd_sign`/`accept_prefixes`/`validate_deliverable` 三处统一改用 `sm.role_segment(tid)` 判 AR 段（或同时接受线别+角色段两个参数）；补一条**走真实 `cmd_sign` 入口**的 e2e 测：任务卡 `line="DS"`、交付件为 `裁定-DS-AR-07x-*.md`，accept 必须通过——该测在修复前必须翻红（双向断言）。

## 三、其余面

- 交付件三必答齐（validate=(True,[])）、J1/J2/J4 取证在 `data/dsdev079/`、e2e 跑 /tmp 沙箱实盘零改动——取证纪律合格
- 零越权：改动面=派单授权面（orchestrator.py/sign_gate.py/新增单测），无台账/索引/justified_exceptions 写入

*项目经理（PM） · 2026-12-08 · PM-1145 · DS-DEV-079 粗评 FAIL（接线缺陷，打回 dev）*
---

## 复评（修复后，PM-1150）：PASS

开发按 §二 修法完成返工，PM 独立核验（不采信自述）：

1. **代码面**：`accept_prefixes`/`find_deliverable`/`validate_deliverable` 三处入参统一改为 `sm.role_segment(tid)`（角色段），形参更名 `role=`，docstring 写明「不是线别」防回归；全文件 `line == "AR"` 零命中（grep 实测 orchestrator.py/sign_gate.py 各 0）
2. **接线测补齐**：新增 `TestCmdSignAcceptIntegration` 走真实 `cmd_sign` 入口、任务卡用真线别 `line_section(tid)`（line="DS"）——正是要我补的那类测
3. **红绿双向自证**：缺陷还原版跑集成测翻红 2 条（`data/dsdev079/negative_selfproof.log`，报「流转区无 交付-*DS-AR-071*.md」与 PM 实证逐字一致）；修复版同测通过
4. **PM 沙箱独立复跑**（/tmp/opencode/v1_sandbox_079）：079 集成 15 测 OK + 既有回归 done_guard 12 + state_map 16 + 077 15 + 078 16 + 080 护栏 3 = **77 测全绿**；`validate_deliverable`（交付件三必答）=(True,[])、071 裁定件 `(role='AR')`=(True,[])
5. **真入口 e2e**（开发跑、PM 核日志）：修复后 `sign --id DS-AR-071 --step accept` 在沙箱 EXIT=0 受理通过（`data/dsdev079/j4_e2e_fix.log`），实盘 071 卡未动
6. **零越权**：改动面 = orchestrator.py accept 子步 + sign_gate.py 形参 + 079 单测 + 交付件修复记录段；080 未动；未 commit/push

结论：粗评 **PASS**，进入 R11 派发 **DS-QA-241**（预取号）。DS-AR-071 重新受理的前置：架构师会话重落 `sessions/ar/DONE_DS-AR-071.md`（原件随 rmtree 事故丢失，PENDING 已投）。

*项目经理（PM） · 2026-12-08 · PM-1150 · DS-DEV-079 复评 PASS*
