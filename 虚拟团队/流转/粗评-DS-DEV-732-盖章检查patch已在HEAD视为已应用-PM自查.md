# 粗评：DS-DEV-732 · 盖章检查 patch 已在 HEAD 视为已应用 · PM 自查

> 单号 DS-DEV-732｜索引 #751｜承接角色 开发｜判定 **FAIL（形式件缺项，退回补正 attempt 3）**
> 粗评人 PM（自查，非独立复核）｜日期 2026-12-29｜交付 `虚拟团队/流转/交付-DS-DEV-732-2.md`（5,452 B）｜patch `虚拟团队/流转/_queue/outbox/DS-DEV-732.2/patch-DS-DEV-732-2.patch`（2,082 B / `5d70aaeb…`）

## 一、受理检查（不过）

| 项 | 实测 | 判定 |
|---|---|---|
| 交付件标题/三必答 | `# 交付：DS-DEV-732`，三必答齐 | PASS |
| `## Evidence Matrix` 与 `解释器` 行 | 交付件写 `## 四、Evidence Matrix`（非精确标题），且无 `解释器` 行；`interpreter_version_check.py` **FAIL（缺 `## Evidence Matrix` 段）**；派单 §三 C4 / §四明确要求机检 PASS | **FAIL** |
| patch 完整性 | 交付件 §一/§四 E4 声明「2 files changed, 214 insertions(+), 2 deletions(-)」并含新增 `orchestrator/v1/tests/test_seal_patch_applied.py`；实际导出 `patch-DS-DEV-732-2.patch` 仅 33 行、只含 `scripts/queue_ticket.py`（18+/2−），**漏掉测试文件**（测试文件仅存在于 `.worktrees/DS-DEV-732` 分支 `233cebd3`） | **FAIL** |
| 证据矩阵 MD5 | E1/E2/E3/E5 四件与 outbox 逐件一致（4/4 OK），但 E4 声明的 patch 体量与实物不符 | CAVEAT |

## 二、PM 独立功能复算（代码本体正确，但不抵形式缺项）

- 分支 `.worktrees/DS-DEV-732` @ `233cebd3` 8 项定向单测 `test_seal_patch_applied.py` **8 passed**；`PATCH_ROLES = ("dev", "de")` 未变。
- PM 直接调用该分支 `_check_patch`：SL-DE-152 已应用 patch → `True ... rc=0（patch 内容已在 HEAD 中·已应用）`；0 字节空 patch → `False ... rc=128（--reverse 亦不可应用）`，fail-closed 成立。
- 正向可应用 patch 原分支未回归（交付件 E2 声称基线 `4 failed/803 passed` vs 修复 `4 failed/811 passed`，失败集相同；R11 待独立复核）。

## 三、处置

按派单 §三 C4 与 G-4/解释器硬约束，**不予受理、不得粗评通过、不得派 R11、不得入库**。退回执行方补正 attempt 3：

1. 重导完整 `patch-DS-DEV-732-*.patch`（含 `scripts/queue_ticket.py` + `orchestrator/v1/tests/test_seal_patch_applied.py` 两件，与 E4 diffstat 一致）；
2. 交付件补精确 `## Evidence Matrix` 段与七列 `解释器` 行 `3.14.10`，使 `interpreter_version_check.py` PASS；
3. 证据矩阵 E4 的 size/MD5 按重导 patch 实算重写。

索引 #751 保持「已派发」，卡片停在 `pm-review/accept` 等补正，不代写交付件。
