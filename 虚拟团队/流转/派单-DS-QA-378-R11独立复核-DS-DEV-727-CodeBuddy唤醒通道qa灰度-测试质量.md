```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-727.5", "虚拟团队/流转/粗评-DS-DEV-727-CodeBuddy唤醒通道qa灰度-PM.md", ".worktrees/DS-DEV-727-R11"]
  parallel_ok: true
```

# 派单：DS-QA-378 · R11 独立复核 DS-DEV-727（#744）CodeBuddy 唤醒通道 qa 灰度 · attempt 5 · 测试质量

> **单号** DS-QA-378｜**索引** #771｜**派单回合** PM-1786（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-727（#744，系统线）· attempt 5 交付（outbox `DS-DEV-727.5`，seal 22:26；PM 粗评通过 PM-1786，`粗评-DS-DEV-727-CodeBuddy唤醒通道qa灰度-PM.md`）
> **前置**：attempt 4 补验复跑后重派（PM-1779）；R11 适用

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #744 + `orchestrator.py show` | PM 受理通过 + 粗评 PASS（PM-1786）→ 已 r11 派发 → test（等 QA 报告） | PM 2026-12-30 |
| 施工基线 | `git log -1 db4395e3` | `db4395e3`（PM-1777） | PM 2026-12-30 |
| 独立 worktree 状态 | `git -C .worktrees/DS-DEV-727-R11 status --short` | patch 已应用（3 改 + 2 新增）；5 文件 md5 见 §二 | PM 2026-12-30 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | `3.14.10` | PM 2026-12-30 |

## §一 复核范围与判据

对 `_queue/outbox/DS-DEV-727.5/`（交付件/patch/DONE 3 件）与 worktree `.worktrees/DS-DEV-727-R11`（基线 `db4395e3` + patch 应用后）独立重跑，**不采信开发/PM 自述**：

1. **C1 唤醒与可见**：qa 单经 `codebuddy_oneshot` 唤醒，日志 `channel=codebuddy_oneshot`；侧边栏 2 分钟内可见。
2. **C2 五步链一致**：认领→交付→seal 五步不跳步、不伪造。
3. **C3 模型与成本**：magpie usage 记录 `group/never-stuck`，CodeBuddy 积分无消耗。
4. **C4 回滚演练**：删 qa 段 `codebuddy_oneshot` 一行后回落 `zcode_oneshot` 且能正常投递；留真实命令/时间/退出码/日志。
5. **C5 上下文成本**：记录单会话 input token 量级并与 zcode 对比；显著高时给 prompt 裁剪评估。
6. **R1–R5**：零越界（4 改 + 2 新增）、不碰 `data/`、不改 `纲领/`、不改票格式、证据真实（实际运行输出，rc 非 0 无效）。

## §二 取件指纹（G-4，逐件实核）

| 路径 | size | md5 |
|---|---|---|
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/adapters/codebuddy_oneshot.py` | 18734 | `b6abbb559275e5f53fe348f2bf95ac02` |
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/tests/test_codebuddy_oneshot.py` | 12349 | `75e7ad3c440f2d0ab9e8b69331331c84` |
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/config/agents.yaml` | 5948 | `8de721afc7b81c0f672368abf164607f` |
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/tests/test_adapters.py` | 30402 | `6c67091d5dd05bf064487db2733c19a3` |
| `.worktrees/DS-DEV-727-R11/orchestrator/v1/tests/test_zcode_adapters.py` | 37524 | `93b2c32e7881b216ffce92c4bb320139` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-727.5/交付-DS-DEV-727-CodeBuddy唤醒通道qa灰度-开发.md` | 6749 | `92d6475d0664398d47bf22572ee574e2` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-727.5/patch-DS-DEV-727-codebuddy唤醒通道qa灰度.patch` | 37853 | `30b6ba30339346201ed9f7c78d6d04c6` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-727.5/DONE_DS-DEV-727.md` | 251 | `af3b89d0ce138efd1f979dbb606a5718` |
| `虚拟团队/流转/粗评-DS-DEV-727-CodeBuddy唤醒通道qa灰度-PM.md` | 1825 | `5cc0cac493fcd0d23be5da9e756a3efd` |

## §三-A 正向门槛（须全部 PASS）

- 隔离 worktree 复跑：`pytest orchestrator/v1/tests/test_codebuddy_oneshot.py orchestrator/v1/tests/test_adapters.py orchestrator/v1/tests/test_zcode_adapters.py` → 全绿（≥89 passed）。
- C1–C5 逐条独立核验（真实日志 + 命令 + rc）。
- 零越界：改动仅 4 改 + 2 新增；`data/`、`纲领/`、票格式未触碰。

## §三-B 反例门槛（须给出 ≥3 条）

1. 反例 1：`CODEBUDDY_BIN` unset 或二进制缺失时仍判成功/无限重试（须 fail-closed 链式降级）。
2. 反例 2：`session-id` 非法（非字母/数字开头）仍交 CLI（须拒绝并留痕）。
3. 反例 3：已认领票重复 spawn（须 `skipped_duplicate` 守卫）。
4. 反例 4：改动触及授权外文件（`data/`、`纲领/` 等）→ FAIL。

## §五 执行约束

- 🐍 Python 一律 `.venv/bin/python`；禁裸 `python3`/`python`；禁升系统 Python。
- 证据文件须含实际运行输出（命令 + 输出 + rc），`rc` 非 0 的证据无效。
- 只读复核，不改源码；发现问题写报告。
- 报告须含 `## 结论`、`## Evidence Matrix`（七列表头）、三必答声明、解释器行。

## §六 交付物与取证

- `虚拟团队/流转/复核报告-DS-QA-378-R11独立复核-DS-DEV-727-CodeBuddy唤醒通道qa灰度-测试质量.md`
- `DONE_DS-QA-378.md`（`stage: check`、`status: done`）落 `_queue/outbox/DS-QA-378.1/`
- 证据目录 `虚拟团队/流转/_evidence/DS-QA-378/`

## §七 零越权边界

只读复核；不写台账/索引/流水；不碰 `data/`；不改 `纲领/`；不修改被复核单源码；worktree 用完不删（PM 结案时清）。

## §八 后续流程

交付 → PM 受理检查 → 结案评审（`sign close`）→ 结案。

## §九 依据

`虚拟团队/流转/派单-DS-DEV-727-CodeBuddy唤醒通道qa灰度-开发.md`、`虚拟团队/纲领/05-公共条款.md` §四/§十二/§十三。

## §十 Git 结案提交锁定

| 字段 | 值 |
|---|---|
| 归属线 | 系统线（PM 入库） |
| 预取编号 | PM-1788 |
| 交付物边界 | 复核报告 + DONE + 证据目录（不进 `data/`） |
| 提交人 | PM（结案时） |

## §十一 派单三步 + 出票

① 派单件已落盘；② 索引 #771 状态列改「已派发」；③ `orchestrator.py create --index-row 771 --task-id DS-QA-378 --role QA --title "R11 独立复核 DS-DEV-727 CodeBuddy 唤醒通道 qa 灰度"`；出票：`queue_ticket.py issue --tid DS-QA-378 --stage check --priority P1 --pointer ... --role qa --attempt 1 --by PM --title ...`。

*PM · 2026-12-30 · PM-1786*
