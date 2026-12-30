```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: []
  parallel_ok: true
```

# 派单：DS-DEV-728 · 形式补正（attempt 6）· 开发

> **单号** DS-DEV-728｜**索引** #745｜**派单回合** PM-1748（2026-12-30）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P0（20:00 dsde155 定时器硬窗口）｜**R11 适用**
> **model_tier**：`strong`（结案前补正 + 用户点名今晚必须入库）
> **施工基线** `master@6e01cf4b`｜**施工 worktree** 主仓工作区（不改代码）
> **来源**：用户 2026-12-30 指令「728 立刻出形式补正票 attempt6，只补标题+解释器行重 seal、不改代码，今晚 20:00 dsde155 前必须入库；若 18:00 前仍未受理，再报我授权热修」
> **前情**：PM-1744 已判 attempt 5 受理不通过（形式件缺项：证据矩阵标题非精确 `## Evidence Matrix`、缺 `解释器` 行），实质认可；代码已在主仓工作树（patch 与 attempt 5 一致）。

## §一 只做两件事（**不改代码**）

1. **证据矩阵标题**改为**精确** `## Evidence Matrix`（H2，无括号、无后缀、无前缀）。
2. **补 `解释器` 行**：`.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` → `3.14.10`。

## §二 不变项（硬约束）

- **代码不动**：patch 与 attempt 5 完全一致（`_queue/outbox/DS-DEV-728.5/patch-…`，MD5 须逐字节一致）；不重算、不新造代码改动。
- **判据不变**：C1–C5 正向 + R1–R5 反例 + 三必答声明，一律不改。
- **交付路径**：`虚拟团队/流转/_queue/outbox/DS-DEV-728.6/`（DONE + 交付件 + patch 三件），seal 为 attempt 6。
- 不改 `data/`、不写库、不改 `.gitignore`、不改 `虚拟团队/05-台账.md` 与索引。

## §三 时限与升级（硬）

- **20:00 前必须入库**（`scripts/dsde155/daily_update.py:201` 定时器窗口）。
- **18:00 仍未受理**（PM 受理检查未通过）→ PM 报用户授权热修。
- 开发侧：seal 后立即回执；遇阻塞（工具/环境/口径）**立刻报 PM**，不得静默等待。

## §四 前置核实

| 核查项 | 结果 | 时间 |
|---|---|---|
| G-4 取件指纹 | `verify-dispatch --tid DS-DEV-728` 2/2 PASS（基线已按主仓工作树现值重出，见原派单 §二 更正注记） | PM-1748 |
| SYS-10 冲突 | PASS（`workspace_paths: []`，不改仓库文件） | PM-1748 |
| 索引状态 | #745「执行中」 | PM-1748 |
| 同主题在办 | 无 | PM-1748 |

## §五 交付物与取证

- `outbox/DS-DEV-728.6/`：`DONE_DS-DEV-728.md` + 交付件（含精确 `## Evidence Matrix` 七列 + `解释器` 行 `3.14.10` + 三必答）+ 与 attempt 5 逐字节一致的 patch。
- 交付件须写明：本 attempt 仅形式补正两项，代码/判据/证据与 attempt 5 相同。

## §六 Git 结案提交锁定

| 项 | 值 |
|---|---|
| ① 归属线 | 协调线（PM 结案提交） |
| ② 预取结案编号 | `PM-1749`（本线最大 PM-1748 +1，锁定 2026-12-30） |
| ③ 结案判据 | 受理检查通过 + 粗评 C1–C5/R1–R5 全过 + R11 PASS |
| ④ 交付物边界 | 仅 `scripts/db_snapshot.py`、`scripts/backup_scope_check.py`、`scripts/dispatch_template.md` 三件（随 attempt 6 结案提交，逐文件点名，走 `scripts/safe_commit.sh`） |

*PM · 2026-12-30 · PM-1748 · DS-DEV-728 attempt 6 形式补正票*
