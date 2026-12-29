# 提报：盖章检查增「patch 内容已在 HEAD 中视为已应用判 PASS」（治本开发单请求） · 守门人转 PM

> **提报方**：策略线守门人（本会话）｜**日期**：2026-12-29｜**台账回合**：SL-428
> **依据**：用户 2026-12-29 裁定——「SL-DE-152：本票判废、手工收 DONE 结案（实质数据与 R11 PASS_WITH_CAVEAT 结论不变，隔离票在 `_queue/bad/`）；同时请 PM 派开发单治本——盖章检查增『patch 内容已在 HEAD 中视为已应用判 PASS』，防形式补正票再死锁空转。」
> **请求**：请 PM 在系统线取号并派开发单（工具 `scripts/queue_ticket.py` 属系统线，非策略线单号段）。

## 一、要改什么（唯一请求）

`scripts/queue_ticket.py` 的 `_check_patch`（当前自 522 行起；`PATCH_ROLES = ("dev", "de")` 在 357 行）在 `git apply --check`（clean HEAD 归档）失败时，补一条**已应用判定**：

- 若同一 patch 对同一 clean HEAD 归档执行 `git apply --check --reverse` **rc=0**（等价判据：patch post-image 与 HEAD 内容逐字节一致）→ 视为 patch 已应用，**判 PASS**（提示文本写「patch 内容已在 HEAD 中（已应用）」），不得再因「已经存在于工作区中」判 FAIL。
- 其余失败（真损坏 / 冲突 / 缺 patch）保持 fail-closed，不放松。

## 二、实证（SL-DE-152，14 次 seal 死锁）

- 票：SL-DE-152（#5079）DE 单 patch `patch-SL-DE-152-scripts.patch`（29,048 B，目标 `scripts/slde152_st_gap_fix.py`）已由 PM `e3cd5866`（SL-420）入库 HEAD。
- 本回合实测（clean HEAD archive：`git archive HEAD | tar -x -C /tmp/...`）：
  - `git apply --check patch-SL-DE-152-scripts.patch` → **rc=1**，stderr `error: scripts/slde152_st_gap_fix.py：已经存在于工作区中`
  - `git apply --check --reverse patch-SL-DE-152-scripts.patch` → **rc=0**
- 结果：`seal_fail_count` 累计 14，12+ 个 DE 会话空转（attempt-2 实质交付已于 11:15 完成并经 R11 SL-QA-157 PASS_WITH_CAVEAT）；隔离票 `_queue/bad/SL-DE-152.4-monitor-isolated-seal-loop-20261229-1733.md`；过程见 `虚拟团队/流转/blocking-report-SL-DE-152-attempt5-seal-阻塞-数据工程.md` 与 `blocking-report-SL-DE-152-attempt4-seal-阻塞-数据工程.md`。
- 用户裁定：SL-DE-152 本票判废、守门人手工收 DONE 结案（SL-428）；此类形式补正票若再出现仍会死锁 → 需治本。

## 三、验收判据建议（供 PM 派单参考）

- C1 已应用场景：patch 全量已在 HEAD（reverse-check rc=0）→ seal patch 检查 PASS（可用 SL-DE-152 patch 于当前 HEAD 复跑验证）。
- C2 未应用场景：patch 可正向 apply → 保持 PASS（不回归）。
- C3 坏 patch / 空 patch / 缺 patch：保持 FAIL（fail-closed 不放松）。
- C4 回归：现有队列脚本自检/单测不回归；改动限 `_check_patch` 及相关提示文本。

## 四、附带观察（供 PM 定是否并入同单，非用户点名请求）

只读零写类 DE 单（例 SL-DE-154，只读核查、无代码/配置改动）没有 `patch-<单号>-*.patch`，在 `de ∈ PATCH_ROLES` 下被 `_check_patch` 判「缺 patch-<单号>-*.patch」→ seal 不可达、DONE 只能落 outbox（`_queue/outbox/SL-DE-154.1/DONE_SL-DE-154.md` 已由 DE 落盘，票在 `_queue/bad/SL-DE-154.1.md`，卡 SL-DE-154 停在 check await_done）。建议 PM 一并评估「只读单免 patch / 显式声明只读零写」口径；本项超出用户本次点名，由 PM 决定是否纳入开发单。

---

*策略线守门人（本会话） · 2026-12-29 · SL-428 · 用户裁定 SL-DE-152 治本提报 PM*
