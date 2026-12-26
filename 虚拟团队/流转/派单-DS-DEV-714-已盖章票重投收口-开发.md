# 派单 · DS-DEV-714 · 已盖章票被死 claimant 重投收口（D-5）· 开发

> **单号** DS-DEV-714｜**索引** #716｜**派单回合** PM-1639（2026-12-26）
> **角色**：开发（DEV）｜**优先级** P0｜**线**：系统线 DS
> **基线**：`HEAD + patch-DS-DEV-713`（见 §三 基线口径，**不是**裸 HEAD）
> **依据**：PM-1637 粗评 C-1；17:44:01 `_log` 实证；工作区 `scripts/queue_monitor.py:421/440` 已有修复（18:43）

---

## §一 缺陷 D-5（已实证）

attempt 3 于 **17:42:07 seal**，值班员 17:44:01 仍以 `return_dead_claimant` 把**已盖章**的 claimed 票退回 inbox，17:44:47 该票被**再次领取** → 同一单被重复唤醒、重复烧会话。

原因：D-4 的探活只判 claimant 进程死没死，**没区分「已 seal」与「仍在干活」**——seal 后 worker 正常退出，claimant 自然死亡，于是被当成「死 claimant」回盘。

工作区已有初版修复（18:43，`release_sealed_claimant`，`queue_monitor.py:421` 注释 + `:440` 日志行），**但未进任何交付 patch，`_evidence/DS-DEV-713/T15.md` 仍是「骨架（待真跑填充）」**。

## §二 验收判据

| # | 判据 | 要求 |
|---|---|---|
| T15-1 | 已 seal 的 claimed 票**不得**被 `return_dead_claimant` 回盘 | 沙箱：seal 后杀 claimant 进程 → 下一轮 monitor 不产出 `return_dead_claimant`，票进收件（route）流程 |
| T15-2 | 未 seal 的死 claimant 仍按 D-4 回盘 | 回归：claim 后杀进程（未 seal）→ 下一轮 `return_dead_claimant` 正常，attempt 不变 |
| T15-3 | 重复唤醒计数 | 同一票从 seal 到 accepted 之间，`_log` 里 `claim` 次数必须为 1（本次事故为 2） |
| T15-4 | `/proc` 不可读保守 | 模拟不可读 → 不回盘（不误收） |
| T15-5 | 全量回归 0 新增失败 | `pytest orchestrator/v1 -q` 在「HEAD+713patch」与「HEAD+713patch+D-5patch」两棵树上各跑，`^FAILED` diff 为空 |

**证据必须真跑**：`_evidence/DS-DEV-714/T15-1..T15-5.md` 逐条落盘（T15 骨架填实），不得留占位。

## §三 基线口径（本单最容易做错的一步）

D-5 与 DS-DEV-713 改的是**同一个文件** `scripts/queue_monitor.py`，而 713 的改动**尚未提交**。因此：

- **patch 基线 = `HEAD`（`5cb23f1`）先应用 `虚拟团队/流转/patch-DS-DEV-713-自流转机制三处缺陷修复-开发.patch`（6 文件）之后的树**；
- 你的 patch **只能含 D-5 增量**（`release_sealed_claimant` 相关），**不得**包含 713 的 D-1~D-4 任何 hunk；
- 生成办法（推荐）：建 `/tmp` 干净树 → `git archive HEAD | tar -x` → `git apply 713 的 patch` → 再对该树的 `scripts/queue_monitor.py` 与工作区版本做 `git diff --no-index`，仅保留 D-5 段，整理成 `--- a/scripts/queue_monitor.py` / `+++ b/scripts/queue_monitor.py` 格式；
- 验收：在「HEAD+713patch」树上 `git apply --check` **rc=0**；在裸 HEAD 上应用失败是**预期**（不算缺陷）。

## §四 文件域与禁区

- **可改**：`scripts/queue_monitor.py`（仅 D-5 段）、`scripts/queue_sandbox_t714.py`（新建，沙箱驱动）、对应单测（若加，须说明属 D-5）。
- **禁改**：`虚拟团队/**`、`data/**`、`orchestrator/v1/config/agents.yaml`、713 已交付的 6 个文件内容（除 D-5 段）。
- **禁做**：`git add .` / `git add -A`；`git checkout -- scripts/queue_monitor.py`（会毁掉 713+ D-5 两批改动）；`git stash` 清树。
- **零写库**：不碰 `data/*.db`。

## §五 交付物

1. `虚拟团队/流转/交付-DS-DEV-714-已盖章票重投收口-开发.md`，首行 `# 交付：DS-DEV-714`，三必答 + `## Evidence Matrix`（七列）。
2. `虚拟团队/流转/patch-DS-DEV-714-已盖章票重投收口-开发.patch`（**仅 D-5 增量**）。
3. `虚拟团队/流转/_evidence/DS-DEV-714/` 下 T15-1..T15-5 真跑输出；同时把 `_evidence/DS-DEV-713/T15.md` 的骨架填实或改为指向本单证据（二选一，写明）。
4. `DONE_DS-DEV-714.md`（`stage` 写卡片当前阶段）。

## §六 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-DEV-714`（票 `_queue/inbox/DS-DEV-714.N.md`）；
2. **文件域**：仅 §四 可改清单；
3. **基线**：按 §三（HEAD+713patch），写进交付件；
4. **判据**：§二 T15-1..T15-5；
5. **交付路径**：`虚拟团队/流转/_queue/outbox/DS-DEV-714.<attempt>/` → seal。

## §七 遇歧义

先检索再裁决（纲领 05 §九）；判据不可达或与 713 交付冲突时，**停在交付件 §九 写明并回报**，不得自行改判据或回退 713 的改动。

*PM · 2026-12-26 · PM-1639 · 派单 DS-DEV-714*