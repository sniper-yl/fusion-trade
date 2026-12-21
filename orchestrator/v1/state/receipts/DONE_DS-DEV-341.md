---
task_id: DS-DEV-341
role: dev
stage: dev
line: DS
index_row: 667
status: delivered
r11: applicable
baseline: cb58091
pending_epoch: 1797487216.9480846
patch_md5: 2f21340e5156f884ac7a72f1463de6b9
patch_sha256: ac45675cbce74635971a9b9fad3b978a96ed95d890e895d2a403f252e4d0a0b0
tests: "tests.test_wakeup_pointer_stage 6 OK（红→绿闭环：HEAD errors=5）；test_wakeup 连带 22 OK；全量 discover 258=251绿+7 ambient（zcode 宿主探活 5 pre-341 同现 + m6 cron 竞态 2，零新增红）"
---

# DONE · DS-DEV-341 · QA 阶段投递指针按 stage 选择（pointer_for stage-aware）

- 交付件：`虚拟团队/流转/交付-DS-DEV-341-QA阶段投递指针按stage选择-开发.md`（含 Evidence Matrix 七列 E1–E5 实测）
- patch：`虚拟团队/流转/patch-DS-DEV-341-QA阶段投递指针按stage选择-开发.patch`
  - MD5 `2f21340e5156f884ac7a72f1463de6b9`
  - SHA256 `ac45675cbce74635971a9b9fad3b978a96ed95d890e895d2a403f252e4d0a0b0`
  - 基线 `cb58091` 干净 worktree `git apply --check` rc=0（已实际 apply 复跑测试）
- 改动面：仅 2 文件——`orchestrator/v1/wakeup.py`（+11/−3，`pointer_for` 增 `stage` 形参 + 调用点传 stage）+ `orchestrator/v1/tests/test_wakeup_pointer_stage.py`（新建 6 用例）；`STATE_ROLE`/`resolve_role`/`HOLD_TYPES`/`PUSH_TYPES`/backoff 零改动
- 修复内容：test 阶段优先匹配 `派单-{task_id}-R11-*.md`（排序末项），无命中回退通用 glob；非 test 阶段行为不变；无命中返回可读模式串（不拼绝对路径）
- 红→绿留证：HEAD 旧签名 + 新测试 `FAILED (errors=5)`（即 §零 病灶复现）；修复版 6 OK；wakeup 连带 28 OK
- 工作树：`/tmp/d341-wt`（基线 `cb58091`，未 commit，PM 合入；主树同时含 340 未提交改动，PM 注意 patch 顺序）
- 台账回合：`虚拟团队/05-台账.md` DEV-089
- 并入备注：PM 会话直接落的 `params isinstance(dict)` 防护不在本 patch 内，按台账备注在 QA-318 复核中如实并入核对
- 请转 DS-QA-318 独立复核，QA 阶段验证（PM 派单创建 R11 件后 `pointer_for(tid,"test")` 实测选 QA 件）待复核时一并跑

*开发 · 2026-12-17*
