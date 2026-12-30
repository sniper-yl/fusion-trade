# PM 粗评 · DS-DEV-733 · CodeBuddy 唤醒三件套修复（心跳/退避/单飞/会话清理）（attempt 2）

> **性质**：PM 粗评，**非独立复核**（R11 由 DS-QA-376 承接，PM 不自兼、不产 `复核报告-*.md`）。
> **粗评人**：PM｜**粗评时间**：2026-12-30｜**回合**：PM-1777
> **对象**：`_queue/outbox/DS-DEV-733.2/`（交付件 9,390B / `4b4bdedc…`、patch 53,066B / `36faa938…`、DONE 255B / `4d11b3f0…`、evidence 6 件，seal 14:22:47 attempt=2 stage=check）
> **派单依据**：`派单-DS-DEV-733-CodeBuddy唤醒三件套修复-开发.md`（#752，§十六 注记 PM-1763）
> **施工基线**：`master@a3056591`（交付件声明）；主仓 HEAD 已于后续 SL-447 后 26 提交（前进但未触碰 `queue_monitor.py`/`queue_ticket.py`/加固测试文件，见 §二 项 4）
> **接线背景**：承接 731（#749）已结案的 CodeBuddy 通道接线（`c9c64fee`）与 727 灰度在途；本单只修唤醒三件套（心跳/退避/单飞/会话清理），不扩充接线。

## 一、粗评方法

PM 只读核对 + 独立 `/tmp/ft733verify` 临时树（`git archive a3056591` 提取 → 应用 patch）复跑，不碰主仓在途改动。`git apply --check` 双基线（a3056591 与 master HEAD）均 rc=0。

## 二、核对项

| # | 项 | PM 核对结果 |
|---|---|---|
| 1 | 交付物齐全 | 交付件 + patch + DONE（seal 14:22:47）+ evidence 6 件齐；DONE `stage=check status=done attempt=2` |
| 2 | patch 可干净应用 | `git archive a3056591` → `git apply --check` rc=0；**并在 master HEAD 临时树再验 rc=0**（两基线均 OK）。应用后 3 文件 md5 = `queue_monitor.py f111f984…` / `queue_ticket.py 4b59dc07…` / `test_codebuddy_wakeup_hardening.py dae3fbb5…`，与 main 仓 in-flight 工作区指纹逐一相符 |
| 3 | 返工范围 | 与 §一 改动清单一致：仅 `scripts/queue_monitor.py`（改）、`scripts/queue_ticket.py`（改）、`orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py`（新增），patch 内无越界文件 |
| 4 | 定向测试（E1） | 独立环境 `pytest test_codebuddy_wakeup_hardening.py -q` → **27 passed**（与 E1 `27 passed in 0.23s` 一致） |
| 5 | 全量回归（C6/E5） | 打 patch 后 `orchestrator/v1/tests/` 整体 → **771 passed / 3 failed / 3 skipped**；干净基线（a3056591 同命令）→ 3 failed（均为 g4 `test_g4_fingerprint_check` 环境性，非本单），失败集逐条相同。**733 未引入新失败**（C6 成立） |
| 6 | Evidence Matrix 形式 | 标题 `## Evidence Matrix`（七列表头）存在；`解释器` 行 3.14.10 且 E0 mtime/size/md5（8B / `2222cf36…`）与 outbox 实物逐一相符；E1–E5 行在位 |
| 7 | 三必答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 齐全（正文 §四 后三段） |
| 8 | 解释器 | E0 = `3.14.10`，与交付件声明及 harness 一致 |
| 9 | C5 机制级实测（E4） | qa 沙箱 `C5-QA-1`：`claim_rc=0 / seal_rc=0 / single_flight_log=1 / archived(manifest 1 行)`，`channel=codebuddy_oneshot`、`heartbeat_after_spawn=True`、`plan_round_candidates_while_claimed=[]`。**机制级（沙箱非生产 qa 流量）** |
| 10 | §十六 观察项（提前回收租约） | 代码已实现心跳/租约联合判活（`_lease_active` + `probe_claimant` 心跳 TTL），§十六 观察项落在 C1 判据内；需 R11 复核确认「会话进程消失时提前回收租约」在实跑中成立（非 PM 断言，转 R11 门槛） |
| 11 | 边界 | 写 `scripts/` 两文件 + 1 测试文件，未碰 `data/`、未写库、未碰其他任务文件 |

## 三、R11 交接事项（明示，不作为粗评 PASS 阻断项）

1. **§十六 观察项**：R11 须独立复核「心跳超时会话提前回收租约」的实跑成立性（代码已实现，PM 未以本单实跑断言）。
2. **C5 机制级沙箱**：E4 为沙箱 `C5-QA-1` 实测，非生产 qa 流量；R11 复核时须可独立重放（沙箱即可，非要求生产跑）。
3. **基线差异**：施工基线 `a3056591` 落后于现 master 26 提交，但后续提交未触碰三文件；结案 commit 须以 `git show HEAD:<file>` 复核基线后 add 3 文件（见 派单 §十六 注记）。
4. **verify-dispatch 2/3**：派单时基线（`7f183a0e…/8c9bb04b…`）与 main 工作区 in-flight 指纹不符属已知（§十六 注记），不构成缺陷；结案前以 HEAD 基线复核。

## 四、结论

**粗评 PASS**（PM-1777）。C1–C6 实质全过（独立复跑 27 passed / 771 passed，失败集与基线逐条相同、无新失败）；形式项（三必答/解释器/E 矩阵/E0–E5 指纹）齐全；C5 机制级沙箱实测成立。向 R11（DS-QA-376 / #767）移交交接事项 1–4，**R11 通过前不结案**。