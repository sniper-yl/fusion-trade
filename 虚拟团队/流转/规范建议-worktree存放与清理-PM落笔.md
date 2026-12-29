# 规范建议：worktree 存放与清理（DS-DEV-730，交 PM 落笔）

> 性质：**建议稿**，仅供 PM 落笔进 `虚拟团队/纲领/05-公共条款.md` 与 `虚拟团队/纲领/01-状态与流程定义.md`；本文件不改任何纲领正文，不是生效规则。
> 配套工具：`scripts/worktree_policy.py`（`plan` / `audit` / `remove` / `check-close`）与 `scripts/close_release.py --worktree-check`。

## 一、拟补入 `纲领/05-公共条款.md` 的条款（建议原文）

### worktree 存放与命名

1. **唯一合法路径**：任何为任务单创建的 git worktree 一律位于主仓 `.worktrees/<单号>`，目录名必须含完整单号（如 `.worktrees/DS-DEV-730`）。创建前先跑 `.venv/bin/python scripts/worktree_policy.py plan --tid <单号>` 取唯一路径。
2. **禁止位置**：不得创建在 `data/` 下、主仓项目同级目录（如 `fusion-trade-wt-*`）、或 `/tmp` 长期滞留。`/tmp` 仅限一次性取证/验证，且用后立即删除并 `git worktree prune`。
3. **禁止裸名/无单号**：不得用 `foo`、纯数字或扁平简写作为 worktree 名；单号须可被 `worktree_policy.py audit` 识别。
4. **单一来源**：worktree 清单只以 `git worktree list --porcelain` 为机械事实，不凭台账/口头记忆估计数量；发现违规位置须先 `audit` 留证，再按清理规则处理。

### worktree 清理与确认

5. **结案即清理**：任务结案评审前必须清理对应 worktree（含合规路径与违规位置残留）；`scripts/close_release.py` 默认纳入 `--worktree-check <单号>`，存在对应 worktree 时 rc≠0 阻断并点名 `git worktree remove` + `git worktree prune` 指令。
6. **逐件归档后删除**：删除前须归档该 worktree 的 `git status --porcelain`、`git diff`（含未跟踪文件证据）与 `HEAD` 到任务证据目录，经 PM 书面确认无「独有且未入库交付」后，才可执行 `worktree_policy.py remove --confirmed`。
7. **禁止强删未归档脏 worktree**：脏 worktree 未归档、未获确认时不得 `git worktree remove --force`；工具对脏 worktree 仅在确认清单含完整归档目录且显式 `--force` 时放行。
8. **保留件保护**：主仓、他单/保留 worktree（如 726 结案前的 `.worktrees/DS-DEV-726.3`）不得由本单删除；`remove` 必须校验确认清单与单号归属。
9. **确认清单可核**：确认清单以 JSON 存于 `虚拟团队/流转/_queue/outbox/<单号>/evidence/worktree-removal-confirmed.json`（字段：`tid`、`items[].path`、脏件 `items[].archive_dir`），不采信口头确认。

## 二、拟补入 `纲领/01-状态与流程定义.md` 结案评审的检查项（建议原文）

在结案评审检查清单中增加一项：

- [ ] **worktree 清理核查**：`.venv/bin/python scripts/close_release.py --worktree-check <单号>`（或默认 `--id <单号>` 输出的 worktree 区块）返回 rc=0；无该单号对应 worktree 残留，且 `git worktree list --porcelain` 无该单的 `/tmp`、`data/`、项目同级等违规副本。未通过不得进入结案/闭环。

## 三、执行与工具对应关系（供 PM 审阅）

| 场景 | 推荐命令 | 预期 |
|---|---|---|
| 取合法路径 | `.venv/bin/python scripts/worktree_policy.py plan --tid DS-DEV-730` | stdout `.worktrees/DS-DEV-730`，rc=0 |
| 盘点/标违规 | `.venv/bin/python scripts/worktree_policy.py audit`（或 `--json`） | 逐件列出路径/单号/data/同级/tmp/存活天数/mtime/脏行数/HEAD/违规原因 |
| 按确认清单删除 | `.venv/bin/python scripts/worktree_policy.py remove --path <路径> --tid <单号> --confirmed [--force]` | 校验清单/保留件/归档；成功后自动 prune 并输出 before/after 差集 |
| 结案前核查 | `.venv/bin/python scripts/close_release.py --worktree-check <单号>` | 有残留 rc≠0 且点名清理指令；清理后 rc=0 |
| 存量清理 | 先 `audit` → 逐件归档 diff 到 outbox evidence → PM 确认 → `remove` → `git worktree list --porcelain` 复验 | 最终仅主仓 + 经批准保留件 |

## 四、边界声明

- 本建议稿**不是**纲领正文，未修改 `虚拟团队/纲领/*.md`；是否采纳、如何措辞、何时生效由 PM 决定并另行落笔。
- 存量清理只覆盖派单 §一 已逐个确认的 6 件与 #7（#7 先归档 diff 并核无独有交付后清掉）；#8 `.worktrees/DS-DEV-726.3` 不删除。
