# 派单 · DS-DEV-728（第 4 次 · R11 FAIL 返工）· 写库备份改表级快照 → 开发

> 派单方：PM｜回合：PM-1743｜2026-12-30｜承接角色：开发
> 前序：原派单 `派单-DS-DEV-728-写库备份改表级快照与派单模板-开发.md`（PM-1715，attempt 1 交付 `_queue/outbox/DS-DEV-728.1`、attempt 3 交付 `DS-DEV-728.3`）；粗评 `粗评-DS-DEV-728-写库备份改表级快照与派单模板-PM自查.md` PASS_WITH_CAVEAT（PM-1740）；R11 `复核报告-DS-QA-368-R11独立复核-DS-DEV-728-写库备份改表级快照-测试质量.md` **打回**（DS-QA-368，12,244 B / `7085526933e714934b64d2c2a4a73bae`）。
> 索引：#745 → 执行中（备注 `R11 FAIL 打回`）；原任务卡 `test → dev`。**本单只做返工，不新增范围。**

## §零 前置状态核实（领票前逐项核，不满足即停报 PM）

1. 被返工源码已在 HEAD 与 gitea（`e91ac97d`，PM-1740），**工作区 `scripts/db_snapshot.py`、`scripts/backup_scope_check.py` 须先 diff HEAD 核对**——返工直接在现网 HEAD 上改，不要重拉旧 patch 打底。
2. 原 patch（`patch-DS-DEV-728-table-snapshot-scope-check.patch`）已作废：模板 hunk 已随 729 入库（`8f3d6988`），且本轮改的是新缺陷，**禁止用旧 patch 重放**。
3. 红线：`parallel_ok:false` 与 725/726/732/733 同前缀串行，领票前确认无在办冲突。

## §一 任务目标

修掉 DS-QA-368 判的 **2 项阻断缺陷**，恢复存量调用点安全，并把写库整库闸门落到 `backup_scope_check.py`。不改变已入库的表级快照功能与 manifest 语义。

## §二 基线指纹（施工前逐件核对，不一致即停报 PM）

| 件 | 路径 | 基线 |
|---|---|---|
| 整库/表级快照 | `scripts/db_snapshot.py` | HEAD `e91ac97d` 版 25,290 B / `f6602442fbce88a6baee20386e8d4cf5` |
| 粗评核查 | `scripts/backup_scope_check.py` | HEAD `e91ac97d` 版 6,831 B / `1c61b76b45305317431ec3313240cb28` |
| 被破坏调用点 | `scripts/dsde155/daily_update.py:201`、`scripts/freshness_update.py:524`、`scripts/slde147_cron_run.py:62` | 见 §三 缺陷 1 |

## §三 返工判据（只判本轮，原 C1–C5 仍需自测不回归）

### 缺陷 1（P0）：`snapshot()` API 层强制 `full_db_reason`，存量调用点全抛 `ValueError`

- **现象**：`scripts/db_snapshot.py:211` 在 `snapshot()` 入口无条件 `raise ValueError`；静态扫描 `scripts/`+`src/` 未传该参数的调用点 **65 命中、剔除文档注释约 60 处真实调用**。
- **修复（方案 A，PM 裁定为本轮唯一口径，改动最小）**：
  - `snapshot()` 保留 API **向后兼容**：`full_db_reason=None`（或空白）时**不再抛错**，整库模式按原既有行为继续可用；
  - 强制口径上移至 **CLI 层**：`db_snapshot.py` 命令行入口在整库模式缺 `--full-db-reason` 时 `rc=2` 并给出必填提示，**不产快照**（保留原 C3 正向/反例语义：不带理由 → rc≠0 且目标文件未生成；带理由 → 成功、manifest `mode=full` 且记录理由原文）；
  - 表级路径 `snapshot_tables()` 与 `--tables` 判据不变。
- **验收**：
  - C1'-a：`PYTHONPATH=scripts .venv/bin/python -m pytest tests/test_dsde289a_freshness_update.py -q` 恢复 **9 passed / 0 failed**（QA-368 实测基线 9 passed，当前 1 failed / 8 passed，失败项 `test_run_controlled_command_success_idempotent_and_rollback`）；
  - C1'-b：`snapshot()` 不带 `full_db_reason` 的 3 个定时器调用点（`scripts/dsde155/daily_update.py:201`、`scripts/freshness_update.py:524`、`scripts/slde147_cron_run.py:62`）逐条**真实调用**一次（可用 `--help`/干跑/最小探针，不得只做静态断言），报调用命令 + rc + 产物；
  - C1'-c：CLI 反例不变：整库模式不带 `--full-db-reason` → `rc=2`、目标文件未生成。
- **P0 时限**：源码已在 HEAD/推送，**20:00 `fusiontrader-dsde155.timer` 即会命中**；返工提交合入后须立即按 C1'-b 验证该定时器调用路径可跑通。**禁止 amend 已推送的 `e91ac97d`**，修复以**新提交**落盘。

### 缺陷 2：`backup_scope_check.py` 写库整库闸门未实现

- **现象**：`mode=full` 分支忽略 `declared`；QA-368 实测 `--snapshot <full> --declared pos,trade` 返回 `VERDICT: PASS rc=0`。
- **修复**：在 `backup_scope_check.py` 落地派单 §三 C5 要求的 R1 闸门——**写库任务声明了 `declared`（表清单非空）而快照是整库 `mode=full` → FAIL**。实现口径二选一（自测时写明选了哪种）：
  - 方案 a：新增写库任务标记（如 `--write-task`），`write-task` + `mode=full` → FAIL；
  - 方案 b：`declared` 非空且 `mode=full` → FAIL（更直接，覆盖写库单场景）。
- **验收**：
  - C2'-a 正例：`table` 匹配 PASS、`full` 有理由且非写库场景按原四组用例仍 PASS/WARN 不回归；
  - C2'-b 反例：**写库单 + 整库快照 → FAIL**（QA-368 那条 `--declared pos,trade --snapshot <full>` 探针须由 PASS 转为 FAIL，报命令 + rc + 判定行）；
  - C2'-c：原 C5 四组用例（table 匹配 PASS / table 缺表 FAIL / full 无理由 FAIL / full 有理由 >1G WARN）逐条重跑，输出与判定行完整。

## §四 三个必答声明

1. **本单范围**：只修 §三 两个阻断缺陷 + 原 C1–C5 自测不回归；不新增功能、不改 manifest 字段语义、不动 `dispatch_template.md`（模板「备份范围」段已随 729 入库）。
2. **未做项**：旧 `patch-DS-DEV-728-table-snapshot-scope-check.patch` 作废不重放；`e91ac97d` 不 amend。
3. **隔离**：零写库，全部验证在 `/tmp` 副本演练；不动红线三库（`store_str_minute_history.db` / `fusiontrader.db` / `store_sys_realtime.db`）。

## §五 执行约束

- 只改 `scripts/db_snapshot.py`、`scripts/backup_scope_check.py` 两个文件；测试按需新增/修改，禁动 `PATCH_ROLES` 与红线路径。
- 修复用**新提交**，提交信息点名「DS-DEV-728 attempt 4 返工」；与 PM 记录分批入库，先代码后交付件。
- 修复提交合入后**立即**跑 C1'-b 定时器调用点验证（P0 时限在 20:00 前）。

## §六 交付物

1. `scripts/db_snapshot.py`、`scripts/backup_scope_check.py` 修复后版本（新提交，点名入库）；
2. 交付件 `交付-DS-DEV-728-写库备份改表级快照与派单模板-开发.md`（attempt 4，含两个缺陷修复说明 + C1'/C2' 实测）；
3. patch `patch-DS-DEV-728-r11fail-rework.patch`（修复 diff，相对 `e91ac97d`）；
4. 证据：精确标题 `## Evidence Matrix` 的矩阵，E1–E5 各行**实算** `mtime/size/MD5`（禁止 0 值占位），`解释器` 行 `3.14.10`，**三必答三字段**，C5 真实 qa 票证据；
5. seal 通过（`--selftest` + 走 outbox 封存，机械体检不过即退回）。

## §七 零越权边界

不改红线三库与备份红线；不碰 `model_health`/`queue_monitor`（725/733 在办）；不落纲领条文（728 建议条文待 R11 通过后由 PM 落笔）。

## §八 后续流程

修复件入 HEAD → PM 受理（seal + 形式件）→ 粗评 → 重派 R11（DS-QA-368 已结案，**新开 R11 单**复核 attempt 4）→ 通过则 PM 结案评审 → 结案 → 落 728 建议条文。

## §九 依据

- `复核报告-DS-QA-368-R11独立复核-DS-DEV-728-写库备份改表级快照-测试质量.md`（QA-368，打回，缺陷 1/2 原文）
- `纲领/01-状态与流程定义.md` §二 ⑥ / §三 ⑤ FAIL 回边；`05-公共条款.md` §十一
- 先例：DS-DEV-722 R11 FAIL 回边 + attempt 4（台账 PM-1694）；DS-DEV-713（台账 PM-1636）

## §十 冲突块

```yaml
conflict:
  writes:
    - scripts/db_snapshot.py
    - scripts/backup_scope_check.py
  reads:
    - scripts/dsde155/daily_update.py
    - scripts/freshness_update.py
    - scripts/slde147_cron_run.py
  external_source: 无
  workspace_paths:
    - /tmp/db_snapshot_* 演练副本
  parallel_ok: false
```

*PM · 2026-12-30 · PM-1743 · DS-DEV-728 attempt 4*
