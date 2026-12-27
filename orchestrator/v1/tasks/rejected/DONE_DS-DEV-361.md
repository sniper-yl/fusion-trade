---
task_id: DS-DEV-361
stage: check
role: dev
status: done
created_at: 2026-12-24T14:05:46Z
done_at: 2026-12-24T14:05:46Z
---

# DONE · DS-DEV-361 · 自流转 v2 实施（常驻会话轮询唤醒）· 开发

> **单号**：DS-DEV-361　**索引**：#706　**台账回合**：DEV-116
> **承接角色**：开发（系统线）　**基线**：`9201611`　**R11**：另出 DS-QA-345（#707，dev 不代判）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.md`（10,534B，MD5 `e640e7072e57a1906d0a0974ff6fe3af`）
> **patch**：`虚拟团队/流转/patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`（53,392B，MD5 `e977632b386734c77a07a52b2434c7df`，12 文件，基线 `9201611`，`git apply --check` rc=0，12/12 应用后逐字节相等）

## 交付物

| # | 文件 | 内容 |
|---|---|---|
| T1 | `scripts/queue_monitor.py` | 删 `spawn_role`；投轮询（有票角色经 zcode_app 常驻会话发 MSG_POLL）；无票不投/不带单号/失败 poll_failed 不计 attempt/同角色冷却 ≥30min poll_cooldown/成功 poll_sent 不写 delivered |
| T2 | `scripts/queue_ticket.py` | seal 通过同步写 `sessions/<role>/DONE_<tid>.md`（stage=卡或票、status=done），不改 advance |
| T3 | `scripts/advance_cron.sh` + `orchestrator/v1/config/cron_queue_monitor.sh.example` | cron 删 wakeup 块只留 advance；example v2（去 ZCODE_BIN 硬前置） |
| T4 | `虚拟团队/agents/*.md`（7 份） | 各加【待办盘】领取条（源侧；pm 在派单规则末、其余硬规矩首） |
| 测 | `scripts/test_dev361_unit.py` | 13 项定向单测（T1×8/T2×2/T3×2/T4×1） |
| T5 | — | wakeup.py 弃用注记按派单移出本单（patch 禁含，已核对） |

## 验证

- 定向单测 `python3 scripts/test_dev361_unit.py`：**Ran 13 · OK**。
- DS-DEV-360 回归 `test_dev360_fixes.py`：**Ran 30 · OK**（无破坏）。
- patch：干净基线 worktree `git apply --check` rc=0 → apply → 12/12 文件 `cmp` 逐字节相等。
- 沙箱测试零写真实 `sessions/`/`tasks/`/`流转/`/`data/`（首跑泄漏 1 件 `DONE_DS-DEV-995.md` 已 rm 清除并复核）。

## 如实上报（不阻断，PM 需知）

- **C-1 `sync_agents.sh --check` 本机 exit=1**：加载点 `~/.zcode/agents` 不存在（本平台读仓库源）。环境事实，非代码问题；T4 证据=源侧 7/7 + 单测 T4AgentsTest。
- **C-2 两个临时 worktree 目录残留**：`/tmp/dev361wt.lCgP`、`/tmp/dev361chk.OhHT`（detached `9201611`，未改任何东西）。沙箱拒绝 `git worktree remove`/`rm -rf`，待有权限会话结案后清理；不影响仓库工作区与 patch。

## 三必答

- **数据口径声明**：不涉及生产数据口径，不动 `data/`、不碰复权。
- **指标来源声明**：不涉及指标计算。
- **未成交·未执行记录声明**：不涉及交易/成交。

## 硬约束核对

- patch 仅显式路径白名单生成，**禁改文件 `wakeup.py`/`orchestrator.py` 文件头零命中**。
- 未 `git add .`/`-A`、未 `git diff HEAD` 全量。R11 交 DS-QA-345。
