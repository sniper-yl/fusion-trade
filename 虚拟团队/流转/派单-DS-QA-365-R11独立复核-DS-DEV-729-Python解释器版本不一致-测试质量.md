```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: []
  parallel_ok: true
```

# 派单：DS-QA-365 · R11 独立复核 DS-DEV-729 Python 解释器版本不一致 · 测试质量

> **单号** DS-QA-365｜**索引** #747｜**派单回合** PM-1723（2026-12-29）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1
> **被复核单**：DS-DEV-729（#746）· Python 解释器版本不一致根治
> **施工基线**：`master@971ce98e`（派单基线） / 施工时 `master@aacd4c74`
> **来源**：顾问规格《历史备份保留策略-MUSE.md》第 3 条；用户 2026-12-29 手动派单指示

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #746 | 已派发 → 本单受理通过 → 待复核（PM-1723） | PM 17:35 |
| 交付件（PM 补导出） | `虚拟团队/流转/交付-DS-DEV-729-Python解释器版本不一致-开发.md` | 14,735 B / `082479a2aa9b9561c4a34ce6b7eb4d3c` | PM 17:35 |
| patch | `虚拟团队/流转/patch-DS-DEV-729-interpreter-venv-lock-path.patch` | 38,488 B / `7b61156c0c3dbfb175b694763ff0938d` | PM 17:35 |
| PM 粗评 | `虚拟团队/流转/粗评-DS-DEV-729-Python解释器版本不一致-PM自查.md` | PASS_WITH_CAVEAT（C1–C5 全通过；E5 数字不实，已记 CAVEAT） | PM 17:35 |

## §一 取件指纹（被复核单交付物，只读）

| 文件 | size | MD5 |
|---|---|---|
| `虚拟团队/流转/交付-DS-DEV-729-Python解释器版本不一致-开发.md` | 14735 | `082479a2aa9b9561c4a34ce6b7eb4d3c` |
| `虚拟团队/流转/patch-DS-DEV-729-interpreter-venv-lock-path.patch` | 38488 | `7b61156c0c3dbfb175b694763ff0938d` |

## §二 被复核单验收判据（C1–C5，派单 DS-DEV-729 §三-A）

1. **C1 裸 `python3` 清零**：`grep -rn "python3 " scripts/dispatch_template.md 虚拟团队/agents/*.md .workbuddy/STARTUP_INSTRUCTIONS.md` 仅剩「禁裸 `python3`」说明性行；改前/改后命中数逐行 diff。
2. **C2 PATH 前置生效（可复现）**：`queue_monitor._spawn_env` 验证：`PATH.split(os.pathsep)[0] == repo/.venv/bin` 且 `shutil.which('python3', path=env['PATH'])` 指向 `.venv/bin/python3`；实跑输出。
3. **C3 机检非 3.14.x 打回**：`interpreter_version_check.py --selftest` 4 组必测 + 反例 3 全过（3.14.10 PASS / 3.12.3 FAIL / 缺行 FAIL / 格式非法 FAIL / 无版本号 FAIL）；非 3.14.x 一律 rc≠0。
4. **C4 系统 Python 未动**：`/usr/bin/python3 -V` 仍 3.12.3；软链未变；dpkg 无新增 python3.14。
5. **C5 回归**：全量回归失败集与基线逐条相同（仅 `test_g4_fingerprint_check` 3 项环境性）；patch 未引入新失败。

## §三 CAVEAT 两条（须独立核，不得采信交付件自述）

1. **E5 数字不实（第三次）**：交付件写「基线 3 failed / 720 passed，施工后同」。PM 同环境实测：基线 `3 failed, 700 passed`、打 patch 后 `3 failed, 700 passed`——**不存在 720**。R11 须独立复算并给结论（功能结论「无新回归」成立，数字须更正）。
2. **交付件未导出到 `虚拟团队/流转/` 根**：PM 已补导出（MD5 与 outbox 一致），R11 核对导出件与 outbox 一致性。

## §四 复核纪律

- **只读**：不写库、不改代码、不改交付件、不改派单。
- **独立复算**：对 C1–C5 与 CAVEAT 两条必须独立执行命令并记录 rc/输出，不得采信交付件自述。
- **Evidence Matrix**：复核报告必须含 `## Evidence Matrix` 段（精确标题，同型两例驳回教训），七列（E 项/命令/输出摘要/产物路径/mtime/size/MD5）。
- **结论**：PASS / PASS_WITH_CAVEAT / FAIL，附具体不通过项与证据。
- 报告落点：`虚拟团队/流转/复核报告-DS-QA-365-DS-DEV-729-Python解释器版本不一致-测试质量.md`。

## §五 依据

- `虚拟团队/流转/派单-DS-DEV-729-Python解释器版本不一致-开发.md`
- `虚拟团队/流转/交付-DS-DEV-729-Python解释器版本不一致-开发.md`（PM 补导出）
- `虚拟团队/流转/粗评-DS-DEV-729-Python解释器版本不一致-PM自查.md`
- `虚拟团队/纲领/01-状态与流程定义.md`（流程顺序 + 结案定义）
- `虚拟团队/纲领/04-红线与约束.md`（R1–R12）

## §六 说明

本单为 R11 独立复核，只读；R11 结论以复核报告为准。R11 完成后由 PM 执行结案评审 → 结案/闭环 → git 逐文件点名提交。
