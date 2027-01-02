# 粗评：DS-DEV-753 · 自流转自愈 1/2：死 claimant 回收（PM 亲跑）

- 单号：DS-DEV-753｜索引 #803｜派单回合 PM-1843｜粗评回合 PM-1844（2027-01-02）｜承接角色：开发｜粗评人：PM
- 交付：outbox `DS-DEV-753.1`（attempt 1，manifest 2/2）
- 结论：**PASS（阻塞 0）**；交付结论 `结论：A1–A3 全 PASS、R1–R3 无违反；修复已落地且回归全绿` 经 PM 独立复跑成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | 交付 11,626 B / `60efed0d87d1ef4991dc117399f1de53`；patch 15,435 B / `ad6f9b2d466da5aa0b0f32e91aaca025`，与 `.accepted_manifest.json` 一致；流转根副本同 MD5 | ✅ |
| evidence_precheck | 放行：矩阵逐项产物/size/MD5/rc 机检通过（E1–E7 + 解释器行） | ✅ |
| 交付件首行/结论行 | `# 交付：DS-DEV-753 · …`；行首 `结论：A1–A3 全 PASS…` | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| patch 基线 | 对干净 HEAD 导出（/tmp/pm753-clean）`git apply --check` rc=0；声明改动恰 2 文件（`scripts/queue_monitor.py` + 新测试） | ✅ |

## 二、PM 亲跑（独立复跑）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 新增回归测试 | `pytest orchestrator/v1/tests/test_dev753_resident_claimant_reclaim.py -q` → **15 passed**（rc=0） | ✅ |
| 2 | 既有测试回归 | `pytest test_codebuddy_wakeup_hardening.py -q -k 'not live_claim_blocks_second_wakeup'` → **26 passed, 1 deselected**（rc=0）；被排除例为已知环境既败（并行灰度使事件变 `poll_parallel`，开工前即败，与交付「发现 2」一致） | ✅ |
| 3 | 沙箱复现（E5 重放） | `replay_dead_reclaim.py` → 死会话：`probe=False` → `reclaim_dead_round` 退回 `inbox/T-753-DEAD.1.md`（claimant 已清）；活会话：`probe=True`、票留 claimed——「死回收/活保留」双向成立 | ✅ |
| 4 | 修复在位核对 | 工作区 `scripts/queue_monitor.py` L1698 `RESIDENT_CLAIMANT_RE`、L1782/1788/1809 三个辅助函数在位；既有三态语义（`hand@*`→None、`sid-*/codebuddy-*`、`pid-*`）逐条断言在测试内 | ✅ |
| 5 | 改动面隔离 | patch 以 HEAD 为基线单独生成；工作区 queue_monitor.py 比干净 HEAD+patch 多 21 行 = 他单未提交 hunk（交付「发现 1」），**不在本 patch 内**；结案将用 `git apply --cached` 只入本单 hunk | ✅ |

## 三、形式代改登记

- 流转根交付副本（`60efed0d…`）单号行后插入 `> **patch**：` 指针行（指向流转 patch 副本 15,435 B/`ad6f9b2d…`）；outbox 原件未动。

## 四、Caveats（不阻断）

1. **queue_monitor.py 工作区混有他单未提交改动**（`_batch_content` 批唤醒扩围等，属其他在办单）：本单 patch 以 HEAD 干净基线生成、E2 取 patch 全文为改动面；PM 结案时 `git apply --cached` 精确暂存本单 hunk，不带走他单改动。
2. **既有测试 1 例环境既败**（`C3SingleFlight::test_c3_live_claim_blocks_second_wakeup`，并行灰度 `gray_roles` 含 qa 所致）：开工前即败、与本单无关（同 DS-DEV-748 发现 1 型）；已在 E4 排除并记录。
3. 修复选识别侧 (a)、未改命名侧 (b)：取舍理由（存量票免改写、心跳按 session_id 命名）成立；`de-main-*` 形态一并覆盖（发现 3）。
4. 证据留档：`虚拟团队/流转/_queue/outbox/DS-DEV-753.1/_evidence/DS-DEV-753/`。
