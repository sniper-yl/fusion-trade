# 派单 · DS-QA-350 · 独立复核 DS-DEV-713 自流转机制缺陷修复（第 3 次交付）· 测试质量

> **单号** DS-QA-350｜**索引** #715｜**派单回合** PM-1638（2026-12-26）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-713（#713）attempt 3（C8 返工）｜**基线** `5cb23f1`
> **前序**：DS-QA-349（#714）已出 FAIL（C8），其报告留档不覆盖；本单复核返工后的交付

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-350`（票 `_queue/inbox/DS-QA-350.N.md`，领票后核对 attempt）；
2. **被复核件**：`虚拟团队/流转/交付-DS-DEV-713-自流转机制三处缺陷修复-开发.md`（17,833 B / MD5 `08a4e075bcd2811fc5d75cfaec598e8d`）——**先复算 MD5，不符即停手回报**；
3. **patch**：`虚拟团队/流转/patch-DS-DEV-713-自流转机制三处缺陷修复-开发.patch`（53,664 B / MD5 `941c132f54b2088160483284833b80d5`，**6 文件**）；
4. **派单原文**：`虚拟团队/流转/派单-DS-DEV-713-自流转机制三处缺陷修复-开发.md`（§二 D-1~D-3 + §七 R7 追加 D-4/T8–T10）+ 粗评 `粗评-DS-DEV-713-自流转机制三处缺陷修复-PM-第3次.md`；
5. **产物落盘**：`虚拟团队/流转/_queue/outbox/DS-QA-350.<attempt>/`（复核报告 + `DONE_DS-QA-350.md`，`stage` 写卡片当前阶段），然后 `seal`。

## §二 判据 C1–C13

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 | 交付件 + patch + `DONE_DS-DEV-713.md`（attempt 3）+ 台账回合（PM-1636/1637）逐件核对；MD5 全部复算 |
| C2 | patch 落 HEAD | `git archive HEAD` 到临时目录 → `git apply --check` **rc=0**；文件域仅 `orchestrator/v1/orchestrator.py`、`orchestrator/v1/tests/test_r11_exempt_channel_083.py`、`scripts/queue_monitor.py`、`scripts/queue_ticket.py`、`scripts/test_dev361_unit.py` + 新文件 `scripts/queue_sandbox_t713.py`；**不得**含 `sign_gate.py`/`test_sign_gate.py`（PM-1633 自做） |
| C3 | D-1 冷却穿透 | 独立复现：同角色 inbox 有票且无活 claimed → 冷却内仍投（`poll_cooldown_bypass`）；有活 claimed → 不投（`poll_claimed_busy`）。**不得只看交付件转述** |
| C4 | D-2 QA 单不自派第二张 R11 票 | QA 卡 `pm-review` 签 `r11` 不再 `auto_issue` 第二张票；非 QA 单行为不变 |
| C5 | D-3 void 前认卡片态 | 对 `done` 卡片 return → 票直接 `_state/void/`、inbox 空、`_log` 无 `poll_sent`；对 `test`/`dev` 态仍重投 |
| C6 | D-4 死 claimant | 真/沙箱：claimant 进程死 → 本轮回盘 `return_dead_claimant`、attempt 不变；claimant 活 → 不动；`/proc` 不可读 → 保守不动（T8/T9/T10） |
| C7 | claimant 指向会话进程 | `_session_claimant()` 沿父链取最外层 cmdline 含 `zcode` 的会话宿主；**实证 `_log` 里 17:44:01 后零新增 `return_dead_claimant`**（风暴不复现） |
| C8 | **全量回归 0 新增失败（本次重点）** | 基线 vs 基线+patch 两棵干净树各跑 `pytest orchestrator/v1 -q`；`^FAILED`/`^ERROR` 排序 diff **必须为空**；**且 `test_r11_exempt_channel_083.py` 6 个用例须全过**（前次 FAIL 点：`test_no_keyword_keeps_old_path`）。贴 diff 输出与两侧通过数 |
| C9 | 契约兼容 | `poll_role(role, q, repo_root, *, content=None)` 签名未变；`ensure_pending` 新增参数 `bridge` 默认 `True`、旧调用语义不变；`queue_ticket` 子命令参数向后兼容 |
| C10 | 只读性 | 跑完全部探针后主仓 `git status` 与开工前快照一致（除 outbox 自身）；零写库、零 `data/` 改动 |
| C11 | 受理闸门 | `sign_gate.validate_deliverable(text, role="DEV")` 与 `validate_evidence_matrix` 均通过；证据矩阵字面 `## Evidence Matrix` + 七列 |
| C12 | 禁改域 | 复核过程不得修改 `虚拟团队/**`、`data/**`、`orchestrator/v1/config/agents.yaml`；报告只落 outbox |
| C13 | **范围排除（D-5）** | `release_sealed_claimant`（18:43 加入工作区 `queue_monitor.py` 的 D-5 修复）**不在本 patch 范围**，由 DS-DEV-714 另单收口。若发现本 patch 混入 D-5 改动 → **FAIL**（范围越界）；若发现工作区已有 D-5 改动 → 记 CAVEAT 不阻断（PM 已知） |

## §三 必答与硬规矩

- **三必答**：数据口径声明 / 指标来源声明 / 未成交记录（报告内必须齐）。
- **独立重跑**：C3–C8 每条都要贴命令与输出；**沙箱用 `/tmp` 与 `--queue-root`，禁动正式票盘**（`虚拟团队/流转/_queue` 只读）。
- **不得采信**交付件/粗评自述；发现交付件数字与实物不符 → 判 FAIL 并写明「哪一节、哪一数字、实测值」。
- **C8 必须自己造干净树**（`git archive HEAD` 两份），不得复用交付件里的树。
- **报告格式**：首行 `# 复核报告：DS-QA-350`；含 `## Evidence Matrix`（七列 `E 项/命令/输出摘要/产物路径/mtime/size/MD5`）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 判 PASS_WITH_CAVEAT 时，**每条 CAVEAT 必须写明是否阻断结案**。

*PM · 2026-12-26 · PM-1638 · 派单 DS-QA-350（R11）*