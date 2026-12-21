---
task_id: DS-DEV-340
role: dev
stage: check
line: DS
index_row: 666
status: delivered
r11: applicable
baseline: cb58091
patch_md5: ff5e2296dca90a02be2ceb36b92e2fd5
patch_sha256: fb1e9902cc245756453c6f250fbe2a16d773e12f0309d00c9938f03febce8418
tests: "tests.test_wakeup 22 OK（含新增回归，红→绿闭环）；done_guard 12 OK；全量 discover 248=243绿+5 ambient（test_zcode_adapters 宿主探活，pre-patch 基线同现，非本单引入）"
---

# DONE · DS-DEV-340 · wakeup 角色路由修复（按卡片 role 解析）

- 交付件：`虚拟团队/流转/交付-DS-DEV-340-wakeup角色路由修复-开发.md`（含 Evidence Matrix 实测值）
- patch：`虚拟团队/流转/patch-DS-DEV-340-wakeup角色路由修复-开发.patch`
  - MD5 `ff5e2296dca90a02be2ceb36b92e2fd5`
  - SHA256 `fb1e9902cc245756453c6f250fbe2a16d773e12f0309d00c9938f03febce8418`
  - 干净 cb58091 worktree `git apply --check` rc=0（已实际 apply 复跑全量）
- 改动面：仅 2 文件——`orchestrator/v1/wakeup.py`（16+/4−）+ `orchestrator/v1/tests/test_wakeup.py`（28+/2−）；`STATE_ROLE` 常量表结构未动，未放宽 gate、未伪造 DONE
- 修复内容：`resolve_role` 增 `card` 形参，check/dev 取卡片 `task["role"]` 小写（DE→de/AR→ar/QA→qa/DEV→dev），对齐 `v1bridge.expected_role`；test 恒 qa、pm-review/test-review 恒 pm；缺 role 退回目录映射，缺卡片保留原兜底
- 红→绿留证：HEAD 旧码 + 新回归 FAILED（`['dev','dev','qa','dev'] != ['de','ar','qa','dev']`）；patch 后 22 OK；§零 实证在案（wakeup.jsonl 中 DS-DE-296 22 条 role:"dev" 误投、0 条 de）
- 工作树：`/tmp/d340-wt`（基线 `cb58091`，未 commit，PM 合入；结案同批清理）
- 台账回合：`虚拟团队/05-台账.md` DEV-088
- 与 DS-DEV-337/338 patch 零交叠（文件清单无交集）
- 请转 DS-QA-317 独立复核后再结案

*开发 · 2026-12-17*
