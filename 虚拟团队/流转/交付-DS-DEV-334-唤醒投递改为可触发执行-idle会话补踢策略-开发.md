# 交付：DS-DEV-334 · 唤醒投递改为可触发执行（idle 会话补踢策略）

> 承接角色：开发　｜　线别：系统线　｜　索引：#659　｜　R11 适用：是
> 基线：派单 `1388e71`；实际工作区 HEAD=`e81bc2d`（PM-1392 派单）
> 交付时间：2026-12-15

## 【交付】本回合标准字段

- **任务对应**：DS-DEV-334（派单文件 `虚拟团队/流转/派单-DS-DEV-334-唤醒投递改为可触发执行-idle会话补踢策略-开发.md`）
- **线别**：系统线
- **改了什么**：仅 `orchestrator/v1/adapters/zcode_app.py`（`_deliver` 投递后存活窗口 + `_hold_after_delivery` + 两个常量）与 `orchestrator/v1/tests/test_zcode_adapters.py`（3 个新测试 + 假夹具 `hold` 模式）。未改 `advance_cron.sh`/`wakeup.py`/状态机/crontab。
- **怎么验收**：3 个新测试通过；全量 `pytest tests -q` = 216 passed（基线 213 + 新增 3）、0 回归；violations md5 不变；既有 `test_k5_dispatched_must_move` 的间歇 flake 已做基线对照（非本单引入，见 §三）。**§三.1 核心判据（真实链路起执行）本单未闭环，见 §四/§五 C1**——须由 R11/PM 判定是否需补真实链路取证。
- **自查结果**：新测试 3/3 通过；全量 216 passed + 6 subtests；violations md5 前后一致 `3c61a2f7efe2285a064bee41d5c9a9dc`。**未自判 §三.1 达标**（真实链路归因不干净，如实登记 C1）。自查非独立复核，R11 由测试质量出具。
- **数据口径声明**：未动任何数据清洗/填充逻辑，未读 `data/fusiontrader.db` / 分钟线库 / `new_tdx`。
- **指标来源声明**：未动指标计算，不含盘后/实时口径，未走也不新建 `indicators/`。
- **未成交/未执行记录**：不涉及回测/信号，无。
- **遗留/风险**：见 §七 C1/C2。

---

## §〇 执行摘要

| 项 | 结论 |
|---|---|
| 根因 | 主因 = 冷启动会话未应答 `session/requestRuntimePreferences` → `ensureReady operationFailed`，会话载不起来 → send「投而不醒」。**该主因在基线 `1388e71` 已修**（`_SERVER_REQUEST_RESULTS` 已含该键）。本单补丁针对**次因/保险**：warm 宿主会话的回合在宿主进程跑、子进程收尸不杀它；但子进程内自建的会话回合承载在子进程上，立即收尸即丢回合——故加投递后存活窗口作防御。 |
| 方案 | **A1**（改 `_deliver` 加投递后存活窗口），A2 被否决（见 §一） |
| 改动 | `zcode_app.py` +42 行（2 常量 + `_hold_after_delivery` + `_deliver` 调用）；测试 +44 行 |
| 真实链路 | §三.1 硬判据**未在隔离会话上闭环**（跨进程 resume 不可见 + dev 会话归因模糊），如实登记 C1，见 §四 |
| 零越权 | 未改主仓 `orchestrator/v1/**`（改在 `/tmp/dev334-wt`），未改 advance/状态机/crontab，未 add/commit/push |

## §一 检索与裁决（05 §九）

**检索范围**（命令与原始返回见 `data/dsdev334/`）：
1. `zcode-protocol/index.ts`：`zcodeSessionSendParamsSchema` 无触发执行参数；`zcodeSessionResumeParamsSchema` 无；`zcodeSessionCreateParamsSchema` 无。
2. `server-cli.js` / `zcode.cjs`：app-server 方法表仅 `session/resume`/`session/send`/`session/list`/`session/read`/`session/messages`/`session/lifecycle/*`，无 `run`/`trigger`/`execute` 类协议方法。`session/send` 服务端实现（`Y8i`）内部调 `Wtl`→`sendInput(requireIdle:true)` 起回合。
3. `@zcode/session-control`：`appControl/sendToSession` 需真实 tool-call 上下文（`callerSessionId`+`callId`），外部脚本无法伪造——排除"用 sendToSession 补踢"方案。
4. 隔离会话实测（`exp_turn.py`/`exp_survive.py`，临时工作区，会话在**同一 app-server 子进程内** create+send）：`session/send` 后不关进程 → 回合跑完（`turn-started`→`turn-completed`→`turn.terminal`）；立即收尸 → 之后新进程读该会话报 `Session is not active`。**限定**：这只证明「子进程内自建会话」的回合随子进程生死；对已在长驻宿主里的 warm 会话不成立（见 §四-B）。

**裁决：选 A1，否决 A2。**
- A2（投后检测无新回合则补踢）无法区分「真没醒」与「正在跑」，会重复投递同一指针、叠加回合，且依赖外部定时器；
- A1 一次投递即起，无重复投递面。

## §二 实现（独立 worktree `/tmp/dev334-wt`，基线 `1388e71`）

`zcode_app.py`：

```python
HOLD_AFTER_DELIVERY_MIN = 3.0
HOLD_AFTER_DELIVERY_MAX = 20.0

def _hold_after_delivery(self, proc, client) -> float:
    """投递后等一小段，让承载在子进程上的回合跑完；返回实际存活秒数。
    0 = 进程已自行退出（短提示词可能秒完），不阻塞。"""
    if proc.poll() is not None:
        return 0.0
    start = time.monotonic()
    deadline = start + self.HOLD_AFTER_DELIVERY_MAX
    while time.monotonic() < deadline:
        try:
            msg = client._read_message(min(deadline - time.monotonic(), 1.0))
        except _ProtocolError:
            if proc.poll() is not None:
                break
            continue
        kind = msg.get("method", "")
        if kind in ("state.updated", "v4/telemetry/event"):
            params = msg.get("params", {})
            status = params.get("patch", {}).get("status") if kind == "state.updated" else None
            ev_kind = params.get("kind") if kind == "v4/telemetry/event" else None
            if status == "idle" or ev_kind in ("turn.completed", "turn.terminal"):
                break
    return round(time.monotonic() - start, 2)
```

**更正（重要）**：我一度以为基线 `1388e71` 缺 `session/requestRuntimePreferences` 应答、需本单补——**错了**。worktree grep 证实该键在基线第 46 行**已存在**。我第一次隔离实验里 `SESSION_ID=None` 是**我自己的实验脚本**把所有 server-init 请求都回 `{}` 所致，非适配器缺陷。因此本单**不含**该修复，只含存活窗口。

`_deliver` 在 `accepted` 后调用 `_hold_after_delivery` 并记入 detail；`_shutdown` 不变。

## §三 测试

```
tests.test_zcode_adapters.TestZcodeApp.test_hold_after_delivery_waits_for_idle  ok
tests.test_zcode_adapters.TestZcodeApp.test_hold_after_delivery_short_circuit_on_exit  ok
tests.test_zcode_adapters.TestZcodeApp.test_hold_after_delivery_max_is_bounded  ok
```

全量：`216 passed, 6 subtests passed`（= 基线 213 + 本单新增 3），91.25s（交付前复跑一次仍为此数，见 `data/dsdev334/full_suite_tail.txt`）；`test_min_loop_contract` 整文件 9 passed + 6 subtests；`state/violations.jsonl` md5 前后均为 `3c61a2f7efe2285a064bee41d5c9a9dc`。**注**：存活窗口上限 20s 使 mode=ok 类用例每单测多耗约 20s，全量从基线 ~12s 升到 ~92s——见 §五 C2。

**k5 如实更正**：我先前写「k5 单测 5/5 OK」不准确。改跑隔离循环 8 次实测：
- 打过补丁：`3 failed / 5 passed`（`data/dsdev334/k5_x8_patched.txt`）
- 基线（stash 掉本单两文件后同法跑）：`2 failed / 6 passed`（`data/dsdev334/k5_x8_baseline.txt`）

`test_k5_dispatched_must_move` 是**既有的间歇性 flake**（`grep` 证实 `tests/test_min_loop_contract.py` 不 import `adapters/*`，与本单改动无耦合；整文件跑与全量跑均通过，隔离重跑才偶发失败）。本单**未修**它，也**不应**由本单背。

## §四 真实链路 E2E（核心判据 §三.1）— 未闭环，如实登记

派单 §三.1 硬判据要求：idle 会话经 **cron/wakeup 真实链路**投递后**真起 main_turn**（`finishReason=tool-calls`、`updatedAt` 跳动），非仅 `session/send accepted`。**本单未能干净闭环该判据**，原因如下，逐条附实测：

### §四-A 隔离会话机制证明（成立，但范围受限）
`exp_survive.py`（同一 app-server 子进程内 create+send，`/tmp/ft334-ws-*`，原始返回 `data/dsdev334/e2e_turn_lifecycle_raw.txt`）：
- 收尸前保持存活 20s：可见 `turn-started`→`turn-completed`→`turn.terminal` 全生命周期；
- `accepted` 后立即收尸：之后新进程读该会话报 `Session is not active`。
→ 证明「子进程内自建会话」的回合承载在该子进程上，立即收尸会丢。**局限**：这不等于长驻宿主里的 warm 角色会话（见 §四-C）。

### §四-B 用 worktree 真实 `_deliver` 打隔离会话（失败，暴露跨进程可见性问题）
`e2e_strict.py`：create 会话后用 worktree `ZcodeAppAdapter._deliver` 投递 → **`ok=False, detail="会话不存在（sessionNotFound）"`**（`data/dsdev334/e2e_strict_run_raw.txt`）。原因：`_deliver` 新起独立 app-server 子进程，`session/resume` 看不到**别的进程**里 create 的临时会话（未落共享索引）。故无法用 throwaway 会话走真实 `_deliver` 闭环。

### §四-C 真实 dev 会话投递（时间线无法唯一归因）
`wakeup.jsonl`：`2026-12-15T10:30:19Z DS-DEV-334 event=delivered channel=zcode_app session/send accepted`。`model-io-sess_1038e082…jsonl`（`data/dsdev334/e2e_model_io_before.jsonl` 基线 + 现场）：10:30:42Z 起确有连续 `turn_4941debd…` 回合。
**但**：该投递由**长驻 live cron（主仓旧代码，立即收尸）**触发，且 dev 会话当时本就活跃（我在跑 333/334）。turnCount/updatedAt 跳动无法唯一归因到「本次投递」，也不能证明「若无存活窗口就会投而不醒」。**不能据此宣称 §三.1 达标。**

**结论**：§三.1 核心判据**未闭环**，按派单 §四「PASS_WITH_CAVEAT」乃至「FAIL」边界，交由 R11 独立复核与 PM 裁决。我不伪造「达标」。

## §五 已消解项 / 未查证项（如实）

- **根因主因已在基线修**：`session/requestRuntimePreferences`→`nativeSearchEnhancementsEnabled` 应答在基线 `1388e71` 第 46 行已存在；我一度误判需补，已更正（§二）。若「投而不醒」的真实根因就是这条冷启动应答，那**它在 PM-1390/1391 已被顺带修掉，本单存活窗口未必是必需项**。
- **C1（核心，判据未闭环）**：§三.1 硬判据（idle 会话经真实 cron/wakeup 链路投递→真起 main_turn）**未干净闭环**（§四）。需要：一个真正 idle 且非本会话的角色会话、由 live cron 新代码投递、隔离归因的 turnCount 0→1 证据。当前只有机制级证明 + 时间线级旁证。建议按 §四「PASS_WITH_CAVEAT / FAIL」由 R11 与 PM 裁定；若判 FAIL 需补做真实链路闭环取证。
- **C2**：存活窗口上限 20s 为经验值；且它使全量测试每单测多耗约 20s（92s）。可改为可配置/更小默认，或将 `mode=ok` 类夹具改为发一次 idle 让窗口快速短路。未查证 60s+ 长回合表现。
- **C3**：跨进程会话可见性——`_deliver` 新起子进程 `session/resume` 看不到其它进程 create 的临时会话（§四-B）。真实角色会话是否总能在投递进程的共享索引里被 resume 成功，未在受控条件下逐例验证。

## §六 改动文件清单 / 四字段

本单改动（供 PM 点名 add）：
1. `orchestrator/v1/adapters/zcode_app.py`
2. `orchestrator/v1/tests/test_zcode_adapters.py`

`DS-DEV-334.patch`（独立 worktree `git diff` 生成，122 行 / 2 文件 / +86，MD5 `bca12ef373548435adad2c4056d3719d`）已导出到 `虚拟团队/流转/DS-DEV-334.patch`（与 DS-DEV-326~329 同址同惯例）。取证件 `data/dsdev334/` 不入库（AGENTS §二-2）。

派单 §十② 预取编号 **PM-1392**（台账已锁定）。

---

*本件为交付件，非复核报告；R11 由测试质量出具，开发不自审、不判 gate、不 commit/push。*
