```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/worktree_policy.py", "scripts/close_release.py", "orchestrator/v1/tests/test_worktree_policy.py", "虚拟团队/流转/规范建议-worktree存放与清理-PM落笔.md"]
  parallel_ok: false
```

# 派单：DS-DEV-730 · worktree 治理（统一规范 + 结案评审清理核查 + 存量清理）· 开发

> **单号** DS-DEV-730｜**索引** #748｜**派单回合** PM-1724（2026-12-29）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1
> **任务性质** 工程规范 + 清理核查工具 + 存量清理；R11 适用
> **施工基线** `master@aacd4c74`（派单时 HEAD）；**施工 worktree 必须为** `/home/super/workbuddy/fusion-trade/.worktrees/DS-DEV-730`（本单即规范首发样板）

## §零 前置状态核实表（派单前必填）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-730 虚拟团队/白名单.md` | 否（非白名单任务） | PM 2026-12-29 |
| 读索引实行 | `grep -n "DS-DEV-730" 00-任务闭环索引.md` | 不存在（新立单 #748） | PM 2026-12-29 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md` | 最新 PM-1723（729 受理/粗评/R11 派单） | PM 2026-12-29 |
| 读交付件 mtime | 新单无交付件 | 不适用 | PM 2026-12-29 |
| 三源一致性 | 索引/台账/交付件 | 一致（新单，无历史冲突） | PM 2026-12-29 |
| 取件指纹机核（G-4） | `.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-730` | 基线表行 4/4 PASS | PM 2026-12-29 |

## §一 现状事实（机出，派单时快照）

`git worktree list --porcelain` 实测 **9 个（含主仓）/ 非主仓 8 个**。用户报「当前挂 11 个（726 两个、data/ 两个 dev362、/tmp 六个）」，其中 `/tmp` 实测仅 4 个，差 2 个——**以实测清单为准**，开发须在审计输出中注明差异并复跑确认。

| # | 路径 | HEAD | 脏行数 | 类别 | 清理决定（用户点名 + PM 逐个确认） |
|---|---|---|---|---|---|
| 0 | `/home/super/workbuddy/fusion-trade` | `aacd4c74` master | — | 主仓 | **保留** |
| 1 | `data/dev362-verify` | `09903137` | 4 | 建在 data/（禁区） | **清掉**；主仓已含等价 DS-DEV-362 实现 |
| 2 | `data/dev362-wt` | `09903137` | 4 | 建在 data/（禁区） | **清掉**；同上 |
| 3 | `/tmp/head-check-727` | `85c86de5` | 0 | /tmp 验证副本 | **清掉** |
| 4 | `/tmp/qa3644base.MLHtPI` | `971ce98e` | 1（alarm.jsonl） | /tmp 验证副本 | **清掉**（先归档 diff） |
| 5 | `/tmp/wt729base` | `971ce98e` | 1（alarm.jsonl） | /tmp 验证副本 | **清掉**（先归档 diff） |
| 6 | `/tmp/wt729chk` | `971ce98e` | 12（729 施工副本） | /tmp 验证副本 | **清掉**（已核 4 件源码 MD5 与主仓一致；先归档 diff） |
| 7 | `/home/super/workbuddy/fusion-trade-wt-dsdev726` | `bfa37576` | 2（725 相关源码） | 项目同级（禁区） | **先归档 diff 核无独有交付后清掉**（726 只保留 1 个） |
| 8 | `.worktrees/DS-DEV-726.3` | `bfa37576` | 5（726.3 施工） | 合规路径 | **保留至 726 结案**，结案后由 PM 指令清掉并 prune |

> **逐个确认硬规则**：任何 worktree 在执行 `git worktree remove` 前，开发必须先输出该件的 `git status --porcelain`、`git diff --stat`、`git diff` 归档到 `_queue/outbox/DS-DEV-730.1/evidence/` 并交 PM 逐件判「无独有未入库交付」；**脏 worktree 禁止直接 `git worktree remove --force`**，须先归档 + PM 书面确认后才可强删。726 两件不在本单删除范围内执行 `#8` 的删除（等 726 结案）。

## §二 三项交付目标

### ① 统一规范（机检 + 建议文本）
新增 `scripts/worktree_policy.py`，提供子命令：
- `plan --tid <单号>`：输出唯一合法路径 `.worktrees/<单号>`，并校验命名含单号（拒绝无单号/纯序号/不匹配单号）；
- `audit`：机出当前 `git worktree list --porcelain` 全量清单，逐件标注：是否合规路径、是否含单号、是否建在 `data/`、是否项目同级、是否 `/tmp` 滞留（附存活天数/mtime）、脏行数、HEAD；
- `remove --path <路径> --tid <单号> --confirmed`：仅允许对已确认清单执行；执行后自动 `git worktree prune`，并输出 before/after 清单差；拒绝删主仓、拒绝删不在确认清单内的路径；
- `check-close --tid <单号>`：结案评审核查项（见 ②）。

规范文本（**建议稿，由 PM 落笔进 `虚拟团队/纲领/05-公共条款.md` 与 `纲领/01-状态与流程定义.md`；开发只出建议文本，禁直接改纲领**）：worktree 一律放项目 `.worktrees/<单号>`，命名含单号；禁止建在 `data/`、项目同级与 `/tmp` 长期滞留（`/tmp` 仅限一次性取证，用后即删）；结案即清理。建议稿落 `虚拟团队/流转/规范建议-worktree存放与清理-PM落笔.md`。

### ② 结案评审加清理核查项
修改 `scripts/close_release.py`，新增 `--worktree-check`（并纳入默认结案评审输出）：对 `<单号>` 核查是否存在对应 worktree（`.worktrees/<单号>` 或违规位置），若仍存在 → 打印点名 `git worktree remove` + `git worktree prune` 指令并 **rc≠0 阻断结案评审**；已清理（无匹配 worktree 且 prune 后登记为空）→ PASS。保留原有 `git add` 完整性闸行为不回退。

### ③ 存量清理（逐个确认后执行）
按 §一 表「清掉」6 件（dev362 两个 + /tmp 四个）与 `#7`（726 同级件）逐件归档 diff → PM 确认 → `git worktree remove` + `git worktree prune`。`#8` 保留到 726 结案。清理后跑 `git worktree list --porcelain` 复验只剩主仓 + `#8`（共 2 个），并把前后清单与每件归档证据写入交付件证据矩阵。

## §二-B 备份范围（写库/快照单必填）
**不适用**（本单零写库、零快照、零 `data/` 写入）。

## §三 验收门槛

### §三-A 正向门槛（C1–C5）
- **C1 规范落地**：`worktree_policy.py plan/audit/remove/check-close` 四子命令可跑；`plan --tid DS-DEV-730` 输出 `.worktrees/DS-DEV-730`；`audit` 机出 9 件并逐件标违规原因；建议文本已交 PM 落笔。
- **C2 结案评审清理核查**：`close_release.py --worktree-check <存在 worktree 的单号>` → rc≠0 且点名清理指令；`<已清理单号>` → rc=0；原 `close_release.py` 既有功能与单测不回退。
- **C3 存量清理**：6 件 + `#7` 逐件归档 diff 并 PM 确认后 remove + prune；`#8` 保留；最终 `git worktree list` 仅主仓 + `#8`；无 `--force` 强删未归档脏 worktree。
- **C4 单测与证据矩阵**：新增单测覆盖 plan/audit/check-close/remove 守卫，全过；交付件 `## Evidence Matrix` 七列，含 `解释器` 行 `3.14.x`，E 行数字须为独立实跑值（禁手抄/估数，726/727/729 三例教训）。
- **C5 回归与边界**：全量回归失败集与基线逐条相同；零写库（生产库 mtime 未变）、零改 `data/`、零改纲领正文、零改 `.gitignore`。

### §三-B 反例门槛（必填，不得少于 3 条）

| # | 反例输入（怎么造） | 期望行为（拒绝/告警/不落盘） |
|---|---|---|
| R1 | `plan --tid ""` 或 `plan --tid "foo"`（不含单号/不匹配） | 拒绝 rc≠0，不输出合法路径 |
| R2 | `remove --path data/dev362-wt --tid DS-DEV-730`（未带 `--confirmed` 或未在确认清单） | 拒绝 rc≠0，不执行 remove，不 prune |
| R3 | `remove --path <主仓路径>` 或 `remove --path .worktrees/DS-DEV-726.3`（保留件） | 拒绝 rc≠0，工作区与 worktree 登记均未变 |
| R4 | 存在 `.worktrees/DS-DEV-999` 时跑 `close_release.py --worktree-check DS-DEV-999` | 阻断 rc≠0，输出点名 `git worktree remove` + `prune` 指令 |
| R5 | 脏 worktree 未归档 diff 即执行 `remove --force` 类操作 | 拒绝，要求先归档证据并经 PM 确认 |

**判定**：五条全过才算交付；任一未验＝交付不完整，PM 不予入库。

## §四 结论分档
PASS / PASS_WITH_CAVEAT / FAIL；R11 独立复核后由 PM 结案评审。

## §五 执行约束
- 🐍 **Python 解释器硬约束（DS-DEV-729 起）**：**一切 Python 调用必须写 `.venv/bin/python`，禁裸 `python3` / 裸 `python`**；禁升系统 Python（不得 apt/update-alternatives/改 `/usr/bin/python3`）。
- 📊 **证据矩阵 `解释器` 行（DS-DEV-729 起必填）**：七列格式，命令写 `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'`，输出摘要写 `3.14.10`（须 3.14.x）；粗评机检 `.venv/bin/python scripts/interpreter_version_check.py <交付件>`。
- 🚫 **禁止裸 `git add .` / `git add -A` / 裸 `git commit`**；交付件 + patch + 证据同批导出到 PM 可读落点 `虚拟团队/流转/`（非 PM worktree 交付交接硬规则）。
- 🚫 **禁止直接改 `虚拟团队/纲领/*.md`**（建议文本由 PM 落笔）；禁止改 `data/`、`.gitignore`；禁止触碰 `#8` 的删除。
- 📏 存量清理须逐件取证交 PM 确认，**不采信口头「已确认」**；交付件逐件列 路径 / HEAD / 脏行数 / 归档证据路径 / 清理前后登记行数。

## §六 交付物与取证
1. `scripts/worktree_policy.py`（新增）
2. `scripts/close_release.py`（修改）
3. `orchestrator/v1/tests/test_worktree_policy.py`（新增）
4. `虚拟团队/流转/规范建议-worktree存放与清理-PM落笔.md`（新增）
5. 交付件 `虚拟团队/流转/交付-DS-DEV-730-worktree治理统一规范与存量清理-开发.md` + patch + `_queue/outbox/DS-DEV-730.1/evidence/` 逐件 diff 归档 + DONE 回执。

## §七 零越权边界
不改纲领正文、不写库、不改 `data/`、不删保留件 `#8`、不代 PM 结案评审签字、不代 R11。

## §八 后续流程
受理检查 → PM 粗评 → R11 独立复核（测试质量，报告精确标题 `## Evidence Matrix`）→ 结案评审（含 `--worktree-check`）→ 结案/闭环 → git 逐文件点名提交。

## §九 依据
- 用户 2026-12-29 立单指示（worktree 治理三项）
- `虚拟团队/纲领/05-公共条款.md` §一「非 PM worktree 交付交接硬规则」、§六 显式路径提交
- `虚拟团队/纲领/01-状态与流程定义.md` §三 ⑥ 结案评审
- `scripts/dispatch_template.md` §五 / §十 / §十一 / §十三
- `scripts/close_release.py`（结案提交完整性硬闸）

## §十 Git 结案提交锁定（派单时预填）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | 协调线（结案人=PM，单号 DS-DEV-730） |
| 判定依据 | DS- 系统线，改 `scripts/` + `orchestrator/v1/tests/` + 流转建议文本 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1723 |
| 预取结案编号 | PM-1724（结案时按实际最大号 +1 重算并说明漂移） |
| 锁定时点 | 2026-12-29 |

### ③ 结案判据
- [ ] 判据 1：C1 规范四子命令 + 建议文本交付（§三 C1）
- [ ] 判据 2：C2 结案评审清理核查项与反例 R4（§三 C2）
- [ ] 判据 3：C3 存量逐件确认清理、保留件 #8、最终清单 2 件（§三 C3）
- [ ] 判据 4：C4 单测 + 证据矩阵解释器行 + 数字实跑（§三 C4）
- [ ] 判据 5：C5 回归同基线 + 零越权（§三 C5）
- [ ] 独立复核：R11 适用，测试质量出 `## Evidence Matrix` 报告
- **结案判定**：☐ 全部通过 → 结案放行　☐ 未通过 → 退回/返工

### ④ 交付物文件边界（结案 commit 只 add 这些）
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `scripts/worktree_policy.py` | 新增 | ☐ 属本单 |
| 2 | `scripts/close_release.py` | 修改 | ☐ 属本单 |
| 3 | `orchestrator/v1/tests/test_worktree_policy.py` | 新增 | ☐ 属本单 |
| 4 | `虚拟团队/流转/规范建议-worktree存放与清理-PM落笔.md` | 新增 | ☐ 属本单 |
| 5 | `虚拟团队/流转/交付-DS-DEV-730-*.md` 与 `patch-DS-DEV-730-*.patch` | 新增 | ☐ 属本单 |
> **边界声明**：仅覆盖上表文件（纲领正文由 PM 另单落笔，不带入本单 commit）。

## §十一 派单三步（建卡入管道）
1. 派单件已落盘；`pre_dispatch_check.sh DS-DEV-730` rc=0
2. 索引 #748 状态「已派发」
3. `orchestrator.py create --index-row 748 --task-id DS-DEV-730 --role DEV --title "worktree 治理：统一规范+结案清理核查+存量清理"`

## §十二 发票三步
`.venv/bin/python scripts/queue_ticket.py issue --tid DS-DEV-730 --stage check --priority P1 --pointer 虚拟团队/流转/派单-DS-DEV-730-worktree治理统一规范与存量清理-开发.md --title "worktree 治理：统一规范+结案清理核查+存量清理"`

## §十三 冲突标注
见文首 `conflict:` 块：`workspace_paths` 与 726/728/729 不重叠，但 `parallel_ok: false`——因存量清理须与 726 施工 worktree `#8` 串行协调，且 726 结案前不得清 `#8`。

## §十四 基线指纹（G-4）

| 文件 | size(B) | MD5 |
|---|---|---|
| `scripts/close_release.py` | 14605 | `0e4e61fb0e7b300c743da786704a07a8` |
| `scripts/dispatch_template.md` | 17149 | `ca6e77b00bac08534189a4880a04ac9c` |
| `虚拟团队/纲领/01-状态与流程定义.md` | 14302 | `95b4facf0794e7e6dc22ad9397fe5897` |
| `虚拟团队/纲领/05-公共条款.md` | 32424 | `f6b03a38f38c290f1ead3254679b1a8b` |

*PM 派单 · 2026-12-29 · DS-DEV-730 · 索引 #748*
