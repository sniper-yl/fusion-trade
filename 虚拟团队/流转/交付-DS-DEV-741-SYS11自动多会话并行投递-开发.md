# 交付：DS-DEV-741 · SYS-11 自动多会话并行投递 · 开发（第 1 次）

> **单号** DS-DEV-741｜**索引** #773｜**角色** 开发｜**attempt** 1
> **取件基线** `master@ddbf10ac`（worktree `.worktrees/DS-DEV-741`，仓内隔离）
> **施工日期** 2026-12-31
> **一句话**：`queue_monitor.plan_round` 增加灰度并行分支——角色上限内且与在手票不冲突就多开槽位，冲突判定调 SYS-10 `pair_conflict`、熔断沿用 SYS-9 `apply_circuit`；灰度默认关（`enabled: false`）行为与基线一致。25 项单测全过，全量回归 4 失败与基线逐条相同。

## §一 交付物清单

| 类别 | 文件 | 说明 |
|---|---|---|
| 交付件 | `交付-DS-DEV-741-SYS11自动多会话并行投递-开发.md` | 本文件（outbox 与 `虚拟团队/流转/` 根各一份） |
| 补丁 | `patch-DS-DEV-741-SYS11.patch` | 对基线 `ddbf10ac` 的正向非空 patch，3 文件 |
| 改动源件 | `sources/queue_monitor.py`、`sources/parallel_dispatch.yaml`、`sources/test_sys11_parallel_dispatch.py` | worktree 工作区实际文件副本 |
| 回放脚本 | `repro_sys11.py` | 沙箱回放 C9 ①–⑤ + 半开探活，可复现 |
| 证据日志 | `logs/replay_sys11.txt`、`logs/pytest_sys11.txt`、`logs/pytest_full.txt`、`logs/baseline_4fail.txt` | 见 §五 Evidence Matrix |

**新增/修改文件**：
- 新增 `config/parallel_dispatch.yaml`：`enabled: false`、`gray_roles: [qa]`、`limits: de 2 / dev 2 / qa 2 / ar 1 / pm 0 / guardian 0 / supervisor 0`、`inbox_multi_threshold: 2`
- 修改 `scripts/queue_monitor.py`：并行分支 + 冲突判定 + 逐票冷却 + `poll_parallel` 日志 + 熔断联动留痕
- 新增 `orchestrator/v1/tests/test_sys11_parallel_dispatch.py`：25 项沙箱单测

## §二 取件基线核对（C1）

| 件 | §二 声明 MD5 | 实算 MD5 | 结论 |
|---|---|---|---|
| `scripts/queue_monitor.py` | `f111f9845bc375b04e02bd09ee5e0d26` | `f111f9845bc375b04e02bd09ee5e0d26` | 一致 |
| `scripts/model_health.py` | `194b697a392608950cc4cd50da93aad1` | `194b697a392608950cc4cd50da93aad1` | 一致（未改） |
| `config/model_health.yaml` | `0a78a61db6354a31808e9bf51607e29b` | `0a78a61db6354a31808e9bf51607e29b` | 一致（未改） |
| `scripts/conflict_check.py` | `ff9e986d9ba8b7de41db805b70ddd145` | `ff9e986d9ba8b7de41db805b70ddd145` | 一致（未改） |

新增件实算指纹：
- `config/parallel_dispatch.yaml`：1088 B，mtime 1798692198，MD5 `6a4a1bf49f7f55cf90d946618223303d`
- `orchestrator/v1/tests/test_sys11_parallel_dispatch.py`：19446 B，mtime 1798692198，MD5 `7fb22597efd05d81710a06bf22276667`
- 改动后 `scripts/queue_monitor.py`：92444 B，mtime 1798691596，MD5 `aca20aeaf9be5b9eaa8476b443660d7a`

`git apply --check patch-DS-DEV-741-SYS11.patch` 对基线 `ddbf10ac` rc=0。

## §三 修改内容

1. **配置化上限（C2）**：`load_parallel_config()` 读 `config/parallel_dispatch.yaml`；缺/坏文件 fail-safe 默认关。`_role_parallel_limit()` 对 `pm/guardian/supervisor` 硬编码恒 0（配置写 5 也无效），`de/dev/qa=2`、`ar=1`。
2. **投递判定（C3）**：`plan_round` 增加 `parallel_cfg` 参数与并行分支：`可投数 = min(上限 − 在手数, inbox 中与在手票及已选票不冲突的票数)`。冲突判定 `_tickets_conflict()` 调 SYS-10 `conflict_check.pair_conflict`，缺/非法 conflict 块或模块不可用一律 fail-closed 不并行。灰度条件：`enabled=true` 且 role ∈ `gray_roles` 且 上限>1 且 inbox 票数 ≥ `inbox_multi_threshold`；其余走原单飞路径（零行为变化）。
3. **熔断联动（C4）**：沿用 SYS-9 `apply_circuit`——open 时该角色全部候选被过滤（可投数=0）；half_open 只放行 1 条探活（`probed` 集合按角色）；解除后自动恢复。`circuit_skipped` 增加 `tid` 字段，`run_round` 补记 `poll_parallel` 的 `skipped.circuit`。
4. **冷却粒度（C6）**：并行分支按「角色+票」key `poll|role|tid|attempt` 冷却，同票冷却内跳过、其它票照投；单飞路径原角色级冷却与 `poll_claimed_busy` / `poll_single_flight` 判据保留。
5. **日志（C7）**：每角色每轮一条 `poll_parallel`：`role/claimed_live/limit/new_opened/inbox_count/skipped`，跳过原因含 `limit/conflict/cooldown/gray_off/threshold`，熔断由 `skipped.circuit` 补记；冲突另记 `poll_parallel_conflict`。`poll_sent`/`poll_failed`/`polled`/`would_poll` 增加 `tid` 字段；并行同轮已投出的票不再被误记 `starved`。
6. **claimant 唯一（C8）**：未改 `queue_ticket.py`，沿用 `os.replace` 原子认领；单测 4 线程并发认领同一票仅 1 个成功。
7. **禁改件零改动**：`model_health.py` / `model_health.yaml` / `conflict_check.py` / `queue_ticket.py` / `orchestrator.py` / `data/` / `纲领/` / 台账 / 索引均未改。

## §四 判据 C1–C9 逐条结果

| 判据 | 结果 | 证据 |
|---|---|---|
| C1 取件指纹 4/4 + 改动面 + patch apply | 通过 | §二；`git apply --check` rc=0；改动仅 §三 所列 3 件 |
| C2 上限配置化 | 通过 | `test_config_defaults_from_repo_yaml`、`test_pm_guardian_supervisor_forced_zero`、`test_ar_limit_1_single_slot` |
| C3 冲突判定接 SYS-10 | 通过 | `test_r3_write_write_conflict_serialized`、`test_conflict_write_read_symmetric`、`test_conflict_external_source`、`test_conflict_workspace_overlap`、`test_conflict_parallel_ok_false`、`test_missing_conflict_block_fail_closed` |
| C4 熔断联动 | 通过 | `test_r4_circuit_open_zero_dispatch`、`test_circuit_half_open_one_probe`；回放 E4/E6 |
| C5 灰度默认关 | 通过 | `test_r1_disabled_zero_behavior_single`、`test_run_round_disabled_single`；回放 E5 |
| C6 冷却粒度 | 通过 | `test_cooldown_per_ticket` |
| C7 poll_parallel 日志字段 | 通过 | 回放 E1–E6 日志；`test_r2_limit_2_third_not_dispatched` |
| C8 claimant 唯一 | 通过 | `test_r5_concurrent_claim_single_winner` |
| C9 沙箱回放实测 | 通过 | `logs/replay_sys11.txt`：E1 并行 2 条不同票；E2 冲突串行 1 条；E3 上限=2 第 3 张 skipped.limit；E4 open 投递 0；E5 灰度关 1 条；E6 half_open 1 条 |
| R1–R5 反例 | 通过 | 同上逐条单测 + 回放 |

全量回归：`4 failed, 889 passed, 3 skipped, 111 subtests passed`；4 失败与基线 `ddbf10ac` 逐条相同（`test_done_stage_352` 1 条、`test_g4_fingerprint_check` 3 条，环境性，非本单引入）。

## §五 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-741.1/repro_sys11.py .worktrees/DS-DEV-741 虚拟团队/流转/_queue/outbox/DS-DEV-741.1/logs/replay_sys11.txt` | E1 并行 polled 2 条不同票 / E2 冲突串行 1 条 / E3 上限 2 skipped.limit / E4 熔断 0 / E5 灰度关 1 / E6 half_open 1 | 虚拟团队/流转/_queue/outbox/DS-DEV-741.1/logs/replay_sys11.txt | 1798691978 | 5466 | 22fe3b8d6b9a8b29059fef6fffe7e5f0 |
| E2 | `PYTHONPATH=orchestrator/v1:scripts FT_ZCODE_MODE=inline .venv/bin/python -m pytest orchestrator/v1/tests/test_sys11_parallel_dispatch.py -q` | 25 passed | 虚拟团队/流转/_queue/outbox/DS-DEV-741.1/logs/pytest_sys11.txt | 1798691993 | 5574 | 83014f3ff4edb1bc17e34e976b0f8b2d |
| E3 | `PYTHONPATH=orchestrator/v1:scripts FT_ZCODE_MODE=inline .venv/bin/python -m pytest orchestrator/v1/tests/ -q` | 4 failed 889 passed 3 skipped | 虚拟团队/流转/_queue/outbox/DS-DEV-741.1/logs/pytest_full.txt | 1798692110 | 5438 | 65230ab120bd68a03ee339b445ce0a91 |
| E4 | `pytest test_done_stage_352.py test_g4_fingerprint_check.py -q` 于基线 ddbf10ac worktree | 4 failed 17 passed 与改动后逐条相同 | 虚拟团队/流转/_queue/outbox/DS-DEV-741.1/logs/baseline_4fail.txt | 1798692125 | 4515 | be66a227c208069dca5f22591688464b |
| E5 | `git apply --check patch-DS-DEV-741-SYS11.patch` | rc=0 正向非空 3 文件 | 虚拟团队/流转/_queue/outbox/DS-DEV-741.1/patch-DS-DEV-741-SYS11.patch | 1798692133 | 39168 | 0dd1c37c7e7d63550b20e40765e10418 |

## §六 三必答声明

- **数据口径声明**：本单不读写生产库、不涉及行情/财务数据口径；沙箱回放全部在 `/tmp` 临时 queue 根与沙箱 alarm 路径内进行，未触碰生产 `虚拟团队/流转/_queue`、`orchestrator/v1/state/alarm.jsonl`。
- **指标来源声明**：25 项单测与全量回归结果取自 pytest 实跑输出 `logs/pytest_sys11.txt`、`logs/pytest_full.txt`；基线 4 失败对照取自 `logs/baseline_4fail.txt`；回放结果取自 `logs/replay_sys11.txt`。
- **未成交·未执行记录声明**：本单为工具链代码改动，无交易、无成交、无库写入；未执行任何生产投递或 `git add .`/`git add -A`；仅在本 worktree 分支 `DS-DEV-741` 施工，未提交入库。

## §七 备注

- worktree `.worktrees/DS-DEV-741`（分支 `DS-DEV-741`，基线 `ddbf10ac`）保留，供 PM 取件核对。
- 回滚方式：`config/parallel_dispatch.yaml` 置 `enabled: false` 即恢复基线单飞行为。
