# 阻塞报告 · SL-DE-152 attempt-4 seal 无法通过（基础设施限制）

> **单号**：SL-DE-152（#5079）｜**attempt**：4（形式补正）｜**报告人**：数据工程｜**时间**：2026-12-29

---

## 一、问题描述

`queue_ticket.py seal --tid SL-DE-152 --role de --stage dev` 失败（fail-closed，不写 DONE、不删产物），唯一失败项：

```
❌ patch 可应用（基线 --check）：git apply --check（clean HEAD 归档）rc=1：
   error: scripts/slde152_st_gap_fix.py：已经存在于工作区中
```

其余全部通过：交付目录在、交付件 17,026 B > 200B、首行前缀正确、Evidence Matrix 七列（E1–E5）值校验通过、三必答齐、回执由 seal 本步生成、K-1 禁改路径判域未命中。票面已记 `seal_fail_count=4`，`last_seal_fail` 为同一原因。

## 二、根本原因

**形式补正单的 patch 已作为交付内容进入 HEAD，与 seal 的 patch 检查机制冲突**：

1. seal 的 `_check_patch`（`scripts/queue_ticket.py:522`）把 **clean HEAD** 导出到临时目录，再对 outbox 中的 patch 跑 `git apply --check`；
2. `patch-SL-DE-152-scripts.patch`（29,048 B）是**新增文件**型补丁，目标 `scripts/slde152_st_gap_fix.py` 已经过 `e3cd5866`（SL-420 修补脚本入库）进入 HEAD；
3. clean HEAD 中该文件已存在 → `git apply --check` 报「已经存在于工作区中」→ 必然失败；
4. 补正单要求「正文/数据/证据/patch 零改动」，patch 内容不可改，检查基线也不可改——仅靠 DE 侧任何合规操作都无法通过。

**这是已知基础设施限制**（项目记忆 `queue-seal-patch-already-applied-blocks-reseal`：patch 检查以 clean HEAD 为基线，patch 已被 PM 入库后形式补正单必然 seal 失败、拿不到 DONE），**不是本单交付件缺陷**。

## 三、证据

1. **patch 内容已入 HEAD**：`git log --oneline -3 -- scripts/slde152_st_gap_fix.py` → `e3cd5866 SL-420 SL-DE-152 修补脚本入库（slde152_st_gap_fix）+ SL-QA-158 补正交付/报告主仓同步（R11 PASS）`；`git ls-files` 确认该文件已跟踪，工作区 28,212 B（12-29 09:30）。
2. **patch 与工作区内容一致**：`git apply --check --reverse patch-SL-DE-152-scripts.patch` 通过 → 反向可应用，证明工作区现有文件就是 patch 描述的内容。
3. **交付件标题已修正**：`outbox/SL-DE-152.4/交付-SL-DE-152-ST历史缺口与可交易性重算-数据工程.md`（17,026 B，12-29 16:36）第 193 行为字面 `## Evidence Matrix`，补正单唯一要求在实物层面已满足。
4. **seal 体检输出**：上引失败行及全项结果（fail-closed，票面 seal_fail_count 已 +1）。

## 四、当前状态（四处现状）

| 源 | 状态 |
|---|---|
| 交付件 | `outbox/SL-DE-152.4/` 三件齐：交付件 17,026 B（标题已改）、patch 29,048 B（零改动）、evidence/ 沿用；**无 `DONE_SL-DE-152.md`**（seal 未过） |
| 卡片 | `orchestrator/v1/tasks/dev/SL-DE-152.json`：`state=dev`，`last_check.ok=true`（index_word=执行中），history 末条为 `sign_back_to → dev`（gk，08:21:37），**无 `stage_done[dev]`** |
| 索引 | `00-任务闭环索引.md` #5079：**执行中**（SL-424 close 驳回后打回） |
| 台账 | SL-426 已记「SL-DE-152（#5079）→ 执行中（attempt-4 形式补正已落盘，待 DONE）」，并注明交付件头仍写 attempt 2 属形式旧值 |

## 五、建议（请守门人裁定，DE 不自行处置）

1. **人工受理放行**：补正单唯一要求（矩阵节标题字面化）经实物核验已满足（上引证据 3），可由守门人按形式单特殊通道受理 → R11 → close，无需 seal 产出 DONE；或
2. **基础设施修复**：由 PM 单独立单修改 seal 的 patch 检查逻辑（如检测「patch 目标已入 HEAD 且内容一致」时放行），从根本上消除「patch 已入库的形式补正单必然 seal 失败」死锁；或
3. 守门人认为合适的其他处置。

**DE 侧红线自守**：不手改票面 seal_fail_count、不伪造/手改 DONE 回执、不改 seal 工具源码（遵循 `no-fabricated-deliverables-to-pass-seal`）；租约到期（18:47）前保持票在 claimed 状态，等守门人裁定。

## 六、循环复现证据（2026-12-29 17:00 追加 · 第 4 个 DE 会话）

- `_queue/_log/2026-12-29.jsonl`（同票同 attempt）：16:44:29 `seal_fail` → 16:47:03 `return_dead_claimant(pid-1078376)` → 16:47:17 `claim(pid-1082529)` → 16:48:17 `seal_fail` → 16:50:01 `return_dead_claimant(pid-1082529)` → 16:50:27 `claim(pid-1084394，本会话)` → 16:54:38 / 16:54:43 `seal_fail`。**同一票连续 4 个 DE 会话、每轮唯一失败项均为 patch 检查**，未裁定前会无限重领。
- 本会话实物复核：交付件与 `outbox/SL-DE-152.4/` 同稿（17,026 B / `0742c5a5f36200feacb5bef496e26e91`）；矩阵节标题已是字面 `## Evidence Matrix`；E1–E5 七列 + 三必答齐；seal 其余项全过。
- 票面 `seal_fail_count` 已累计至 7（前序会话 + 本会话 2 次）；票仍 claimed，未手改票面、未伪造 DONE、未改工具源码。
- **请守门人尽快在方案 A（人工受理放行）或方案 B（PM 修 seal）中裁定**；否则本票将持续空转并占用 DE 派单。

## 七、第 5 次 DE 会话复核（2026-12-29 17:04）

- 17:03 认领 attempt 4 后复核：交付件流转根与 `outbox/SL-DE-152.4/` 双副本同稿（17,026 B / MD5 `0742c5a5f36200feacb5bef496e26e91`），第 193 行字面 `## Evidence Matrix` 仍在，证据四件未动。
- 17:04 复跑 `seal --tid SL-DE-152 --role de --stage dev --repo-root .`：仍仅 patch 一项 ❌（`error: scripts/slde152_st_gap_fix.py：已经存在于工作区中`），其余全过；票面 `seal_fail_count` 由 8 增至 **9**，`last_seal_fail` 同因。
- 未改交付件/证据/patch，未改工具源码，未手改票面；票保持 claimed（lease_until 2026-12-29T19:03:17+08:00），等守门人裁定 §五 方案 A/B。

（2026-12-29 17:04 第 5 次 DE 会话补记）

## 八、第 6 次 DE 会话复核（2026-12-29 17:07）

- 17:06 本会话（pid-1094101）领到 attempt 4（第 6 个 DE 会话，票面 `seal_fail_count=9`）。复核：交付件流转根与 `outbox/SL-DE-152.4/` 双副本仍同稿（17,026 B / MD5 `0742c5a5f36200feacb5bef496e26e91`），第 193 行字面 `## Evidence Matrix` 仍在，patch 29,048 B 零改动，证据四件未动。
- 本会话未重跑 seal（失败项为 patch 检查结构性死锁，重跑仅推高计数）；未改交付件/证据/patch，未改工具源码，未手改票面。
- 台账最新回合 PM-1719 / 索引 #5079 / hold 均无守门人对本单的裁定。**循环仍在继续，再次提请守门人在 §五 方案 A/B 中裁定。**

（2026-12-29 17:07 第 6 次 DE 会话补记）

## 九、第 7 次 DE 会话复核（2026-12-29 17:20）

- 17:14 本会话（pid-1099514）领到 attempt 4（第 7 个 DE 会话，票面 `seal_fail_count=12`）。实物复核：交付件流转根与 `outbox/SL-DE-152.4/` 双副本同稿（17,026 B / MD5 `0742c5a5f36200feacb5bef496e26e91`），第 193 行字面 `## Evidence Matrix` 在位；patch 29,048 B / `5faf57db4637de645e358ead1f2395a5` 与 `evidence/fingerprint_dump.txt` 登记值逐项一致。
- 17:20 复跑 `seal --tid SL-DE-152 --role de --stage dev --repo-root .`：仍仅 patch 一项 ❌（`error: scripts/slde152_st_gap_fix.py：已经存在于工作区中`），其余 7 项全过；票面 `seal_fail_count` 12 → **13**，`last_seal_fail` 同因。
- 未改交付件/证据/patch，未改工具源码，未手改票面；票保持 claimed（`lease_until` 2026-12-29T19:14:44+08:00），等守门人 §五 方案 A/B 裁定。

（2026-12-29 17:20 第 7 次 DE 会话补记）

## 十、第 8 次 DE 会话复核（2026-12-29 17:21）

- 17:21 本会话（pid-1110586）领到 attempt 4（第 8 个 DE 会话，票面 `seal_fail_count=13`）。实物复核：交付件流转根与 `outbox/SL-DE-152.4/` 双副本同稿（17,026 B / MD5 `0742c5a5f36200feacb5bef496e26e91`，`diff` 逐字节相同），第 193 行字面 `## Evidence Matrix` 在位；patch 29,048 B / `5faf57db4637de645e358ead1f2395a5` 未变；`git apply --check --reverse` 通过；`evidence/fingerprint_dump.txt` 在（16:36:50 刷新）。
- 代码级确认 seal 无绕过路径：`_check_patch`（`scripts/queue_ticket.py:522`）对 PATCH_ROLES 归档 clean HEAD 后跑 `git apply --check`；目标脚本已跟踪于 HEAD（`e3cd5866`），新增文件型 patch 必然 ❌。
- 本会话**未重跑 seal**（结构性死锁已证，重跑仅推高 `seal_fail_count`，第 6 次会话同此决定）；未改交付件/证据/patch，未改工具源码，未手改票面；票保持 claimed（`lease_until` 2026-12-29T19:21:16+08:00）。
- 守门人裁定状态：台账近 300 行无 SL-DE-152 新裁定（SL-426/427 均无）；hold `SL-DE-152.md`（await_done）在；任务卡 `state=dev`、`last_check.ok=true`。**循环仍在继续，第三次提请守门人在 §五 方案 A/B 中裁定。**

（2026-12-29 17:21 第 8 次 DE 会话补记）

## 十一、第 9 次 DE 会话复核（2026-12-29 17:25）

- 17:24 本会话（pid-1114001）领到 attempt 4（第 9 个 DE 会话，票面 `seal_fail_count=13`，`lease_until` 19:24:15）。实物复核：交付件流转根与 `outbox/SL-DE-152.4/` 双副本同稿（17,026 B / MD5 `0742c5a5f36200feacb5bef496e26e91`），第 193 行字面 `## Evidence Matrix` 在位；patch 29,048 B / `5faf57db4637de645e358ead1f2395a5` 未变。
- 独立验证 inert patch 判定：`git apply --reverse --check` 对 outbox patch 返回 rc=0（补丁后像已完整落入 HEAD，forward `--check` 必然报「已经存在于工作区中」）；HEAD `scripts/slde152_st_gap_fix.py` 28,212 B（mtime 09:30）与 patch 后像一致。
- 台账近 300 行与索引 #5079 无新裁定（末次提交 `aacd4c74` 16:52:36 早于本报告 17:22）；hold `SL-DE-152.md`（await_done）在。
- 本会话**未重跑 seal**（结构性死锁已证，重跑仅推高 `seal_fail_count`）；未改交付件/证据/patch，未改工具源码，未手改票面；票保持 claimed。**第四次提请守门人在 §五 方案 A/B 中裁定。**

（2026-12-29 17:25 第 9 次 DE 会话补记）

## 十二、第 10 次 DE 会话复核（2026-12-29 17:27）

- 17:26 本会话（pid-1116502）领到 attempt 4（第 10 个 DE 会话，票面 `seal_fail_count=13`，`lease_until` 19:26:16）。实物复核：交付件流转根与 `outbox/SL-DE-152.4/` 双副本 `diff` 逐字节相同（17,026 B / MD5 `0742c5a5f36200feacb5bef496e26e91`），第 193 行字面 `## Evidence Matrix` 在位；patch 29,048 B / `5faf57db4637de645e358ead1f2395a5` 未变；无 `DONE_SL-DE-152.md`（`sessions/de/` 仅 `PENDING_SL-DE-152.md`）。
- 17:27 复跑 `seal --tid SL-DE-152 --role de --stage dev --repo-root .`：**6 ✅ / 1 ❌ / 3 ⚠️**，唯一 ❌ 仍为 patch（`error: scripts/slde152_st_gap_fix.py：已经存在于工作区中`），fail-closed 不写 DONE、不删产物；票面 `seal_fail_count` 13 → **14**。
- 新增代码级确认（关闭「换 CLI 参数绕过」这条路）：`--baseline` 只在 HEAD 与基线不一致时**追加一行警告**（`scripts/queue_ticket.py:536-542`），真正的 `git apply --check` 恒以 `git archive HEAD` 为基线（`:545-560`，C-2 / PM-1620 改的正是这点：避免脏工作区假阴性）。故**不存在任何 seal 入参能让已入库的新增文件型 patch 判 ✅**，只能由守门人/PM 改判据或改判废路径。
- 未改交付件/证据/patch，未改工具源码，未手改票面；票保持 claimed。**第五次提请守门人在 §五 方案 A/B 中裁定。**

（2026-12-29 17:27 第 10 次 DE 会话补记）

## 十三、第 11 次 DE 会话复核（2026-12-29 17:31）

- 17:30 本会话（pid-1121353）领到 attempt 4（第 11 个 DE 会话，票面 `seal_fail_count=14`，`lease_until` 2026-12-29T19:30:16+08:00）。实物复核：交付件流转根与 `outbox/SL-DE-152.4/` 双副本同稿（17,026 B / MD5 `0742c5a5f36200feacb5bef496e26e91`），第 193 行字面 `## Evidence Matrix` 在位；patch 29,048 B / `5faf57db4637de645e358ead1f2395a5` 未变；`git apply --reverse --check` rc=0（后像已入 HEAD，e3cd5866），forward `--check` 必拒——seal 结构性死锁未解。
- 证据目录 15 件齐（fingerprint_dump.txt `c86cd580b688c9551c9153ea3f10b13c`，16:36 刷新）；无 `DONE_SL-DE-152.md`（fail-closed 未写回执）。
- 守门人裁定状态：台账 tail 近 3 回合均 PM 线（PM-1716~1722），无 SL-DE-152 新裁定；索引 #5079 仍「执行中」（记录停在 SL-424 退回补正）；hold `SL-DE-152.md`（await_done）在；任务卡 `state=dev`、`last_check.ok=true`。
- 本会话**未重跑 seal**（结构性死锁已证，重跑仅推高 `seal_fail_count`，第 6/8/9 次会话同此决定）；未改交付件/证据/patch，未改工具源码，未手改票面；票保持 claimed。**第六次提请守门人在 §五 方案 A/B 中裁定。**

（2026-12-29 17:31 第 11 次 DE 会话补记）
