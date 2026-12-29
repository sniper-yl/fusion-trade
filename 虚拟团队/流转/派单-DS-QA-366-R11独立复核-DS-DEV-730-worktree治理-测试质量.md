```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: []
  parallel_ok: true
```

# 派单：DS-QA-366 · R11 独立复核 DS-DEV-730 worktree 治理统一规范与存量清理 · 测试质量

> **单号** DS-QA-366｜**索引** #750｜**派单回合** PM-1730（2026-12-29）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1
> **被复核单**：DS-DEV-730（#748）· 第 2 次交付
> **施工基线**：`master@aacd4c74`（派单基线） / 交付时 HEAD `4d1189bf`

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #748 | 已派发 → 本单受理通过 → 待复核（PM-1730） | PM 2026-12-29 |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-730-worktree治理统一规范与存量清理-开发.md` | 15,030 B / `c354c661…` | PM 2026-12-29 |
| patch | `虚拟团队/流转/patch-DS-DEV-730-worktree-policy-close-check.patch` | 46,882 B / `59c61912…` | PM 2026-12-29 |
| PM 粗评 | `虚拟团队/流转/粗评-DS-DEV-730-worktree治理统一规范与存量清理-PM自查.md` | PASS_WITH_CAVEAT（C1–C5 + R1–R5 全过） | PM 2026-12-29 |

## §一 取件指纹（被复核单交付物，只读）

| 文件 | size(B) | MD5 |
|---|---|---|
| `虚拟团队/流转/交付-DS-DEV-730-worktree治理统一规范与存量清理-开发.md` | 15030 | `c354c6618d2c580b5b74b2f4ad848205` |
| `虚拟团队/流转/patch-DS-DEV-730-worktree-policy-close-check.patch` | 46882 | `59c61912f3828fcadcf043afb1e6dc55` |

## §二 复核判据（C1–C5 + R1–R5，须独立复算，不采信交付件/PM 自述）

1. **C1 规范落地**：`worktree_policy.py plan/audit/check-close`；`plan --tid DS-DEV-730` → `.worktrees/DS-DEV-730`；`audit` 逐件标 `under_data`/`missing_ticket_number`/`non_compliant_path`；建议文本已交 PM 落笔且未改纲领正文。
2. **C2 结案评审清理核查**：`close_release.py --worktree-check` 有件 rc=1 点名 remove+prune、无件 rc=0；原 `close_release` 行为不回退。
3. **C3 存量清理**：逐件归档证据 `evidence/worktrees/` 与确认清单 `worktree-removal-confirmed.json` 齐备，无未归档 `--force`；`.worktrees/DS-DEV-726.3` 保留未动；`/tmp` 4 件消失如实披露（CAVEAT 2）。
4. **C4 单测与证据矩阵**：45 定向单测全过；交付件 `## Evidence Matrix` 七列，含 `解释器` 行 `3.14.10`，`interpreter_version_check.py` PASS。
5. **C5 回归与边界**：全量回归基线 `3 failed/700 passed` vs 打 patch `3 failed/715 passed`，失败集逐条相同；patch 仅 4 目标文件，零写库、零改 `data/`、零改纲领正文、零改 `.gitignore`。
6. **反例 R1–R5**：非法单号、无 `--confirmed`、主仓/保留件、close 阻断、脏未归档强删，全部实测拒绝。

## §三 CAVEAT 三条（须独立核实，不得采信自述）

1. 派单 §十四 `scripts/dispatch_template.md` 基线指纹因 726 结案融合漂移（PM 侧动作），非开发缺陷；
2. `/tmp` 4 件在开工前因主机重启/外部清理消失，无法现场归档/remove，交付件如实披露；
3. 交付后又出现 2 个 `/tmp` 验证副本（`/tmp/ft729_base_aacd`、`/tmp/ft729_baseline`），须在相关 R11 结束后清理，不计入 730 交付缺陷。

## §四 复核纪律

- **只读**：不写库、不改代码、不改交付件、不改派单。
- **独立复算**：对 C1–C5、R1–R5 与 CAVEAT 逐条执行命令并记录 rc/输出。
- **Evidence Matrix**：复核报告必须含 `## Evidence Matrix` 段（精确标题），七列（E 项/命令/输出摘要/产物路径/mtime/size/MD5）。
- **结论**：PASS / PASS_WITH_CAVEAT / FAIL，附具体不通过项与证据。
- 报告落点：`虚拟团队/流转/复核报告-DS-QA-366-DS-DEV-730-worktree治理-测试质量.md`。

## §五 依据
- `虚拟团队/流转/派单-DS-DEV-730-worktree治理统一规范与存量清理-开发.md`
- `虚拟团队/流转/交付-DS-DEV-730-worktree治理统一规范与存量清理-开发.md`
- `虚拟团队/流转/粗评-DS-DEV-730-worktree治理统一规范与存量清理-PM自查.md`
- `虚拟团队/纲领/01-状态与流程定义.md`、`虚拟团队/纲领/04-红线与约束.md`

## §六 说明
R11 完成后由 PM 执行结案评审 → 结案/闭环 → git 逐文件点名提交，并落笔规范建议文本进纲领。

*PM 派单 · 2026-12-29 · DS-QA-366 · 索引 #750*
