```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_ticket.py", "orchestrator/v1/tests/test_seal_patch_applied.py"]
  parallel_ok: true
```

# 派单：DS-DEV-732 · 盖章检查增「patch 内容已在 HEAD 中视为已应用判 PASS」· 开发

> **单号** DS-DEV-732｜**索引** #751｜**派单回合** PM-1731（2026-12-29）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@92dccdc9`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-732`
> **来源**：守门人提报 `虚拟团队/流转/提报-PM-SL-DE-152-盖章检查补丁已在HEAD视为已应用-守门人.md`（SL-428）；用户 2026-12-29 裁定「请 PM 派开发单治本——盖章检查增『patch 内容已在 HEAD 中视为已应用判 PASS』，防形式补正票再死锁空转」
> **PM 口径**：执行用户点名的唯一请求（`_check_patch` 已应用判定）；提报 §四附带观察「只读零写 DE 单免 patch」**不并入本单**（涉及 `PATCH_ROLES` 语义与门禁放松，另行评估/另单），本单不得改 `PATCH_ROLES`。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-732 虚拟团队/白名单.md` | 否 | PM 2026-12-29 |
| 读索引实行 | `grep -n "DS-DEV-732" 00-任务闭环索引.md` | 不存在（新立 #751） | PM 2026-12-29 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md` | PM-1730（730 受理/粗评 + R11 366） | PM 2026-12-29 |
| 读交付件 mtime | 新单无交付件 | 不适用 | PM 2026-12-29 |
| 三源一致性 | 索引/台账/交付件 | 一致（新单） | PM 2026-12-29 |
| G-4 取件指纹 | `.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-732` | 基线 PASS | PM 2026-12-29 |

## §一 实证（PM 独立复算，提报属实）

- `scripts/queue_ticket.py:522` `_check_patch()` 在 clean HEAD 归档上只跑 `git apply --check --whitespace=nowarn`，rc≠0 即 `return False`，无「已应用」判定。
- SL-DE-152（#5079）patch `虚拟团队/流转/_queue/outbox/SL-DE-152.2/patch-SL-DE-152-scripts.patch`（目标 `scripts/slde152_st_gap_fix.py`）已由 PM `e3cd5866`（SL-420）入库 HEAD。PM 在 clean HEAD 归档独立复算：
  - `git apply --check` → **rc=1**，`error: scripts/slde152_st_gap_fix.py：已经存在于工作区中`
  - `git apply --check --reverse` → **rc=0**
- 结果：seal 死锁 14 次、12+ 个 DE 会话空转；SL-DE-152 已由用户裁定判废票手工收 DONE 结案（SL-428），本单治本防复发。

## §二 施工内容（唯一请求）

仅改 `scripts/queue_ticket.py::_check_patch()` 与其提示文本：
- 当 `git apply --check --whitespace=nowarn <patch>` 在 clean HEAD 归档上 rc≠0 时，补跑 `git apply --check --reverse --whitespace=nowarn <patch>`：
  - 若 reverse-check **rc=0**（等价 patch post-image 与 HEAD 内容逐字节一致，即全量已应用）→ 判 **PASS**，提示文本写「patch 内容已在 HEAD 中（已应用）」，保留 `head_note` 警告口径；
  - 其余失败（reverse-check rc≠0）→ 维持原 `return False` 与 fail-closed 行为，提示文本可附 reverse-check 诊断。
- **不得改 `PATCH_ROLES`（357 行）**，不得改 `_check_patch` 之外的 seal 检查项，不得放宽未应用/坏 patch/空 patch/缺 patch 的拒绝逻辑。
- 新增单测 `orchestrator/v1/tests/test_seal_patch_applied.py` 覆盖 C1–C3 与反例 R1–R5（在临时 git 仓库构造 clean HEAD 归档与 patch，不碰主仓业务文件）。

## §二-B 备份范围
**不适用**（零写库、零快照）。

## §三 验收门槛

### §三-A 正向门槛（C1–C5）
- **C1 已应用场景**：用 SL-DE-152 patch 于当前 HEAD 复跑 `_check_patch` → PASS 且提示「patch 内容已在 HEAD 中（已应用）」；反例 R5 部分已应用不得判 PASS。
- **C2 未应用场景**：正向 `git apply --check` rc=0 的现有 patch → 保持 PASS，原提示与行为不回归。
- **C3 fail-closed**：坏 patch / 空 patch / 缺 patch / 冲突 patch（正反向均失败）→ 保持 FAIL。
- **C4 回归与证据**：改动限 `_check_patch` 与提示文本；现有队列相关单测 + 全量回归失败集与基线逐条相同；交付件 `## Evidence Matrix` 七列含 `解释器` 行 `3.14.10`（机检 `interpreter_version_check.py` PASS）。
- **C5 零越权**：`PATCH_ROLES` 未变；零写库、零改 `data/`、零改纲领正文、零改 `.gitignore`。

### §三-B 反例门槛（必填，不得少于 3 条）

| # | 反例输入（怎么造） | 期望行为（拒绝/告警/不落盘） |
|---|---|---|
| R1 | 截断/语法损坏的 patch（正反向 `apply --check` 均失败） | `_check_patch` 返回 FAIL（fail-closed），不放宽 |
| R2 | 0 字节空 patch | 返回 FAIL |
| R3 | outbox 内无 `patch-<单号>-*.patch` | 返回 FAIL「缺 patch-<单号>-*.patch」 |
| R4 | 与 HEAD 冲突的 patch（目标文件内容既非 pre-image 也非 post-image） | 正反向均失败 → 返回 FAIL |
| R5 | patch 仅部分内容已在 HEAD（reverse-check rc≠0） | 返回 FAIL，不得按「已应用」放行 |

**判定**：五条全过才算交付；任一未验＝交付不完整。

## §四 结论分档
PASS / PASS_WITH_CAVEAT / FAIL；R11 独立复核后由 PM 结案评审。

## §五 执行约束
- 🐍 **Python 硬约束**：一切 Python 调用写 `.venv/bin/python`，禁裸 `python3`/`python`；禁升系统 Python（`/usr/bin/python3` 仍 3.12.3）。
- 📊 **Evidence Matrix `解释器` 行**：七列，命令 `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'`，摘要 `3.14.10`；机检 `interpreter_version_check.py`。
- 🚫 禁 `git add .`/`-A`/裸 commit；交付件 + patch + 证据同批导出到 `虚拟团队/流转/` 根。
- 🚫 禁改 `PATCH_ROLES`、禁扩围只读零写单口径、禁改仓库外文件、禁写库、禁碰 `data/`。

## §六 交付物与取证
1. `scripts/queue_ticket.py`（修改）
2. `orchestrator/v1/tests/test_seal_patch_applied.py`（新增）
3. 交付件 `虚拟团队/流转/交付-DS-DEV-732-盖章检查patch已在HEAD视为已应用-开发.md` + patch + 证据 + DONE 回执。

## §七 零越权边界
不改 `PATCH_ROLES`、不改只读单免 patch 口径、不写库、不碰 data/、不代 PM 结案评审、不代 R11。

## §八 后续流程
受理检查 → PM 粗评 → R11 独立复核（测试质量，报告精确标题 `## Evidence Matrix`）→ 结案评审 → 结案/闭环 → git 逐文件点名提交。本单落地后由守门人在策略线复测 SL-DE-154 类只读单是否仍需另单。

## §九 依据
- 用户 2026-12-29 裁定（SL-428）
- 守门人提报 `虚拟团队/流转/提报-PM-SL-DE-152-盖章检查补丁已在HEAD视为已应用-守门人.md`
- `scripts/queue_ticket.py::_check_patch`（522 行起）、`PATCH_ROLES`（357 行）
- 业界参考：【照搬】`git apply --check --reverse` 判定补丁已应用（等价于 post-image 与 HEAD 逐字节一致），幂等防重放、失败保持 fail-closed。

## §十 Git 结案提交锁定

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | 协调线（结案人=PM，DS-DEV-732） |
| 判定依据 | DS- 系统线，改 `scripts/queue_ticket.py` + `orchestrator/v1/tests/` |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1730 |
| 预取结案编号 | PM-1731（结案时按实际最大号 +1 重算并说明漂移） |
| 锁定时点 | 2026-12-29 |

### ③ 结案判据
- [ ] 判据 1：C1 已应用场景 PASS（SL-DE-152 patch 复跑）+ R5 部分已应用拒绝
- [ ] 判据 2：C2 未应用不回归 + C3 fail-closed（R1–R4）
- [ ] 判据 3：C4 单测/回归/解释器行
- [ ] 判据 4：C5 零越权（`PATCH_ROLES` 未变、零写库）
- [ ] 独立复核：R11 适用，测试质量出 `## Evidence Matrix` 报告
- **结案判定**：☐ 全部通过 → 结案放行　☐ 未通过 → 退回/返工

### ④ 交付物文件边界（结案 commit 只 add 这些）
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `scripts/queue_ticket.py` | 修改 | ☐ 属本单 |
| 2 | `orchestrator/v1/tests/test_seal_patch_applied.py` | 新增 | ☐ 属本单 |
| 3 | `虚拟团队/流转/交付-DS-DEV-732-*.md` 与 `patch-DS-DEV-732-*.patch` | 新增 | ☐ 属本单 |
> **边界声明**：仅覆盖上表文件。

## §十一 派单三步
1. 派单件已落盘；`pre_dispatch_check.sh DS-DEV-732` rc=0
2. 索引 #751 状态「已派发」
3. `orchestrator.py create --index-row 751 --task-id DS-DEV-732 --role DEV --title "盖章检查 patch 已在 HEAD 视为已应用"`

## §十二 发票三步
`.venv/bin/python scripts/queue_ticket.py issue --tid DS-DEV-732 --stage check --priority P1 --pointer 虚拟团队/流转/派单-DS-DEV-732-盖章检查patch已在HEAD视为已应用-开发.md --title "盖章检查 patch 已在 HEAD 视为已应用"`

## §十三 冲突标注
见文首 `conflict:` 块：`workspace_paths` 仅 `scripts/queue_ticket.py` + 新测，与在办 728/729/730/731 不重叠，`parallel_ok: true`。

## §十四 基线指纹（G-4）

| 文件 | size(B) | MD5 |
|---|---|---|
| `scripts/queue_ticket.py` | 61530 | `8c9bb04b192b869ceaba7370188fdcac` |

*PM 派单 · 2026-12-29 · DS-DEV-732 · 索引 #751*
