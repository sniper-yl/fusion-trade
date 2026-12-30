```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["orchestrator/v1/adapters/", "orchestrator/v1/config/"]
  parallel_ok: true
```

# 派单：DS-DEV-727 · CodeBuddy 唤醒通道 qa 灰度 · 开发

> **单号** DS-DEV-727｜**索引** #744｜**派单回合** PM-1713（2026-12-29）
> **承接角色**：开发｜**优先级** P1
> **来源**：用户 2026-12-29 指示，按 `虚拟团队/流转/顾问规格-CodeBuddy唤醒通道灰度-qa先行-MUSE.md` 派开发单
> **基线**：master `196d8ba9`（施工时 HEAD）｜**性质**：新派单
> **并行声明**：与 SYS-9（#740）、SYS-10（#741）整改顺序不变。本单改动面为 `orchestrator/v1/adapters/` 新文件与 `orchestrator/v1/config/agents.yaml` qa 段，与两单的 `scripts/`、`orchestrator/v1/tests/` 无路径前缀重叠，可并行。开发本人须控制同一会话的实际作业顺序，不混补丁。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| **白名单检查** | `grep 任务编号 白名单.md` | 否（非白名单任务） | PM / PM-1713 |
| **读索引实行** | 系统线任务表主表 | #738–#743 已核；无 DS-DEV-727 或 #744 既存；#740/#741 在办 | PM / PM-1713 |
| **读台账最新回合** | 末三回合 | PM-1712、SL-421、SL-420；无 727 记录 | PM / PM-1713 |
| **读交付件/报告 mtime** | `ls 流转/*727*` | 无既存交付或票，新单无重复 | PM / PM-1713 |
| **三源一致性** | 索引 + 台账 + 队列/任务卡 | 一致，可派 | PM / PM-1713 |
| **hm_map 专项** | 不涉及 | 不适用（零写库） | PM / PM-1713 |

## §一 任务目标

按顾问规格实现 **CodeBuddy 唤醒通道 qa 单角色灰度**，为后续角色扩围建立可回滚的适配层，不改唤醒主逻辑。

1. 新增 `orchestrator/v1/adapters/codebuddy_oneshot.py`，接口与 `adapters/zcode_oneshot.py` 对齐：detached spawn（`Popen + start_new_session`）、timeout / `max_runtime_s`、完成判据=角色落盘 DONE 回执、异常留痕与 `ExceptionSafeAdapter` 语义不变。
2. 命令固定为：`codebuddy -p <§二 模板 prompt> -y --model custom-local:never-stuck --session-id <单号>-<attempt>`。`session-id` 须字母或数字开头，用 `DS-QA-<号>-<attempt>` 这类值，保证侧边栏可辨认。
3. binary 解析沿用 `zcode_oneshot` 的既有规则：yaml `binary: "${CODEBUDDY_BIN}"` → 环境变量 → `which codebuddy`。环境变量未定义时不得把 `${CODEBUDDY_BIN}` 字面当路径；解析失败保持适配器自身的可重试/失败语义，不得静默假投递。
4. 在 `orchestrator/v1/config/agents.yaml` 的 **qa 链首**插入 `{type: codebuddy_oneshot, binary: "${CODEBUDDY_BIN}"}`，改后链为 `[codebuddy_oneshot, zcode_oneshot, zcode_app, orca_cli, fs_queue]`；其余角色链不动。
5. 回滚口径：删除 qa 段新增的 `codebuddy_oneshot` 一行，即回落既有 zcode 链，零代码改动。须做一次真实回滚演练并留证。
6. 验收按规格 **C1–C5**。qa **连续 3 张真实单**走完「认领 → 交付 → seal」观察期，且侧边栏可见、magpie 模型为 never-stuck，才具备向用户报扩围的条件。

## §二 取件指纹（机出，禁止手抄；新单无 outbox，取施工件基线）

| 件 | size | mtime | MD5 |
|---|---|---|---|
| `orchestrator/v1/config/agents.yaml` | 5948 B | 2026-12-29 15:53:57 | `8de721afc7b81c0f672368abf164607f` |
| `orchestrator/v1/adapters/zcode_oneshot.py` | 18988 B | 2026-12-23 17:58:07 | `3018f4b1f6cf0179baef56c90c2d7495` |
| `orchestrator/v1/tests/test_adapters.py` | 30402 B | 2026-12-29 17:00:54 | `6c67091d5dd05bf064487db2733c19a3` |
| `orchestrator/v1/tests/test_zcode_adapters.py` | 37524 B | 2026-12-29 17:38:39 | `93b2c32e7881b216ffce92c4bb320139` |

> **§二-补 · attempt 4 补验复跑（PM-1778 · 2026-12-30）**：上表已按**主仓 WT 实物**刷新（`test_zcode_adapters.py` 12-29 17:38 落地 `.3` patch 后为 37524 B / `93b2c32e…`；`test_adapters.py` mtime 更正为 17:00:54）。主仓 WT 现状 = `HEAD db4395e3` + `DS-DEV-727.3 patch`（PM-1778 已实测：HEAD 树打 `.3` patch 后四件 MD5 与 WT 逐件一致）。
> 本单 `.3` 粗评 FAIL 的唯一阻塞是 C1/C2/C3/C5 真实 qa 唤醒验收 NOT_MET（缺 731 接线）。**731（#749）已结案入库**（`ae5eeb43` + `c9c64fee` 均在 `HEAD`，`queue_monitor.py` 含 `_resolve_codebuddy_bin`/`_codebuddy_spawn`），阻塞已解。
> **attempt 4 任务**：对 **731-wired HEAD（`db4395e3`）** 重测 C1–C5 并补真实证据（qa 票经 `codebuddy_oneshot` 唤醒、侧边栏可见、magpie usage 为 `group/never-stuck`、回滚演练、token 成本）；若代码需改，patch 从 `db4395e3` 基线生成。原 `§三` C1–C5 / `§三-B` 反例门槛不变；`§五` 的基线 `196d8ba9` 以本节 `db4395e3` 为准。

## §三 验收门槛

### §三-A 正向门槛

- [ ] **C1 唤醒与可见**：qa 单经 `codebuddy_oneshot` 唤醒，日志 `channel=codebuddy_oneshot`；用户侧边栏 2 分钟内可见该会话，标题含单号或任务描述。
- [ ] **C2 五步链一致**：交付 / seal / DONE 回执链与 zcode 通道一致，认领→交付→seal 五步不跳步、不伪造。
- [ ] **C3 模型与成本**：magpie usage 记录该会话请求模型为 `group/never-stuck`，CodeBuddy 积分无消耗。
- [ ] **C4 回滚演练**：删除 qa 段 `codebuddy_oneshot` 一行后，qa 回落 `zcode_oneshot` 且能正常投递；留真实命令、时间、退出码与日志。
- [ ] **C5 上下文成本**：记录单会话 input token 量级并与 zcode 通道对比；若显著高于 zcode，给出 prompt 模板裁剪评估，不擅自改规格范围。
- [ ] **边界未破**：只改 qa 链，不扩其他角色；不改 `queue_monitor` 主逻辑；不动 SYS-9/10/11 顺序；不引入 Pirten 模型。

### §三-B 反例门槛（不得少于 3 条）

1. **未设 `CODEBUDDY_BIN`**：环境变量缺失且 `which codebuddy` 命中时，适配器须解析到真实 binary 并正常投递；不得把 `${CODEBUDDY_BIN}` 字面传给 CLI，也不得静默假投递。
2. **`CODEBUDDY_BIN` 指向不存在的路径**：须按既有失败语义显式报错/可重试留痕，不得回退成伪造成功或空跑。
3. **session-id 非法**：以非字母/数字开头构造 `--session-id`，须在提交命令前校验并拒绝，不得把非法值直接交 CLI。
4. **回滚回归**：删除 `codebuddy_oneshot` 后，qa 链解析、降级与投递行为回到 zcode 通道基线，且无残留 `codebuddy_oneshot` 生效。

## §四 三个必答声明

1. **数据口径声明**：本轮不涉及数据清洗/填充逻辑，零写库。
2. **指标来源声明**：本轮不改指标计算，不涉及 indicators 同步。
3. **未成交/未执行记录**：不涉及回测或信号，无信号触发但未成交记录。

## §五 执行约束

- 在 PM 主仓工作区独立作业，先核 `master@196d8ba9` 的四件基线与 §二 指纹一致；不一致即停报 PM。
- **不得与 SYS-9/10 混补丁**。两单分别改 `scripts/`、`orchestrator/v1/tests/`，本单只改 `orchestrator/v1/adapters/` 与 `orchestrator/v1/config/agents.yaml`；发现基线漂移、隔离不成立或路径冲突，立即停手报 PM。
- 不写库、不造数、不改状态机、不自审当独立复核。交付自查只写进自查结果。
- 新增适配器文件与 yaml 段之外，不得顺手改无关配置或其它角色链。

## §六 交付物

| 件 | 内容 |
|---|---|
| 代码 | `adapters/codebuddy_oneshot.py`、`config/agents.yaml` qa 段 |
| 正向 patch | 仅含本单改动，`git diff` 从基线生成 |
| 证据 | C1–C5 日志：唤醒 channel、侧边栏可见记录、magpie usage、回滚演练、token 成本对比 |
| 回执 | `DONE_DS-DEV-727.md`，front-matter `task_id` / `role: dev` / 实际 `stage` |
| 交付件 | 交付说明 + 证据矩阵七列（路径/mtime/size/MD5） |

**PM 主仓落点**：`虚拟团队/流转/`。非 PM worktree 产出时，交付件、patch 与证据须同批导出至 PM 主仓；未导出 = 未交付。交付时实算 MD5，不手抄。

## §七 零越权边界

- 不派 QA、不判 gate、不签放行、不执行结案评审。
- 不扩大灰度到 qa 之外角色，不改 queue_monitor 主逻辑。
- 不代替 PM 或用户批准扩围。连续 3 张真实单观察期结果只如实上报，由 PM 整理、用户裁定。

## §十 Git 结案提交锁定

归属线：系统线（结案人=PM）。开发只交付，不自行提交业务代码；PM 按双线结案流程逐文件点名提交。
