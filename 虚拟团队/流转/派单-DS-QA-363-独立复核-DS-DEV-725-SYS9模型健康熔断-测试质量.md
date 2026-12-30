# 派单：DS-QA-363 · R11 独立复核 DS-DEV-725 SYS-9 模型健康熔断 · 测试质量

> **单号** DS-QA-363｜**索引** #742｜**派单回合** PM-1708（2026-12-29）｜**刷新回合** PM-1772（2026-12-30，按 `.4` 交付刷新取件指纹）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P0
> **被复核单**：DS-DEV-725（#740）· SYS-9 模型健康熔断｜**交付** `_queue/outbox/DS-DEV-725.4/`（attempt 4，seal 2026-12-30T16:36:06+08:00）
> **施工基线**：独立 worktree `.worktrees/DS-DEV-725`（detached `bfa37576`），不碰主仓残留（主仓 `model_health.py` 为 `.2` 退件残留、`queue_monitor.py` 有并行在途改动）
> **来源**：顾问规格 `顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §三 验收判据；R7 更正注记 PM-1710。

```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/"]
  parallel_ok: true
```

## §零 前置状态核实表（PM-1772 刷新）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #740 | 待复核（粗评通过，转 R11） | PM / PM-1772 |
| 交付 attempt | `_queue/outbox/DS-DEV-725.4/` | seal 16:36:06+08 / accepted 16:37:04+08 | PM / PM-1772 |
| 施工基线 | `.worktrees/DS-DEV-725` @ `bfa37576` | 基线 4/4 指纹与派单 §二 一致 | PM / PM-1772 |
| patch 可应用 | `git archive bfa37576` 临时树 `git apply --check` | APPLY_OK（2 文件：`model_health.py`、`test_sys9_model_health.py`） | PM / PM-1772 |
| 单测回归 | `PYTHONPATH=scripts:orchestrator/v1:. pytest orchestrator/v1/tests/test_sys9_model_health.py -q` | 29 passed（含 7 条 `test_r7_*`） | PM / PM-1772 |
| 全量回归 | `PYTHONPATH=scripts:orchestrator/v1:. pytest orchestrator/v1/tests -q` | 711 passed / 2 skipped / 97 subtests | PM / PM-1772 |
| 编号占用 | `grep -rn "DS-QA-363" 虚拟团队/` | 本号已用于本轮 R11（attempt 2 票 `DS-QA-363.2`） | PM / PM-1772 |

## §一 复核对象（取件指纹，实算 · PM-1772 按 `.4` 刷新）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `.worktrees/DS-DEV-725/scripts/model_health.py` | 18179 | 2026-12-30 16:23:29 | `194b697a392608950cc4cd50da93aad1` |
| `.worktrees/DS-DEV-725/config/model_health.yaml` | 1126 | 2026-12-30 14:58:17 | `0a78a61db6354a31808e9bf51607e29b` |
| `.worktrees/DS-DEV-725/scripts/queue_monitor.py` | 56915 | 2026-12-30 14:58:17 | `0c19978a8b68a493622931f422b9968c` |
| `.worktrees/DS-DEV-725/orchestrator/v1/tests/test_sys9_model_health.py` | 17033 | 2026-12-30 16:24:00 | `42e43d6f7f1ee6ec054baa9a3eb8739b` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-725.4/交付-DS-DEV-725-SYS9模型健康熔断-开发.md` | 9942 | 2026-12-30 16:35:56 | `d9926d7ca3886f2862cf149da93da6cc` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-725.4/patch-DS-DEV-725-SYS9模型健康熔断-开发.patch` | 10356 | 2026-12-30 16:34:47 | `d5093a66bdbfb13eb821514a30c7a749` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-725.4/DONE_DS-DEV-725.md` | 255 | 2026-12-30 16:36:06 | `d7f7af1ef6427b28553c746dc318c71c` |
| `虚拟团队/流转/粗评-DS-DEV-725-SYS9模型健康熔断-PM.md` | 2716 | 2026-12-30 17:05:03 | `1ec5a2c98ca6be9becc7e53001e9f65b` |

> **PM-1772 刷新说明**：本派单原为 PM-1708 基于 `.1` 交付（施工 commit `e0e3594` / 基线 `62afb4e`）所派；`.4` 为 R7 整改重交（基线 `bfa37576`，worktree 施工），故按 PM-1710 口径刷新取件指纹为 `.4` 实物，判据 C1–C9 与 R7 双条件不变。原 `.1` 基线四件指纹已被上表替换，不再作为取件依据。

## §二 复核判据（C1–C9，逐条实跑，禁采信自述）

| 编号 | 判据 | 取证建议 |
|---|---|---|
| C1 | 四件齐 + §一 指纹逐行实算一致 | `md5sum` / `stat`，写入 evidence |
| C2 | 默认关（`enabled=false`）不改变行为：同输入下 `run_round` 投递集合与基线一致、不写 `_state/` | 沙箱 `_queue` 两张票，跑 `run_round(spawn=True)` 前后对比 |
| C3 | 连续 2 次启动死亡 → 第 3 次不投递；`circuit_<role>.json` `state=open`；`alarm.jsonl` 有 `model_circuit_trip`；票不丢不重 | 沙箱 + `model_health.py record-death` / `sweep_deaths` 组合 |
| C4 | 半开探活：`half_open_s` 后放行且只一条；探活认领 → `recover` + 计数清零；探活再死 → 重新计时 | `apply_circuit` + `trip_status` 边界 |
| C5 | 手动复位即时生效 | `reset` 后 `trip_status=closed` |
| C6 | 签名词表可配置：新增词命中、无关文本不误判 | 临时 yaml + `match_signature` |
| C7 | 接线无回归：全量 `orchestrator/v1/tests` 绿 | 独立复跑，附汇总行 |
| C8 | 零越权：未改 `_check_patch`/`_check_matrix`/K-1 判域；未写库；未改票格式；未动 `data/` | `git show e0e3594 --stat` + 逐文件 diff |
| C9 | 告警格式向后兼容（`at`/`task`/`reasons` 保留） | 读 alarm 行断言键 |

## §三 复核性质与边界

纯只读：不改码、不写库、不 commit、不碰 `data/`；沙箱用 `/tmp` 或 `--queue-root` 临时目录，结案同批删除。
不采信开发/PM 自述；所有数字由复核方独立重跑。

## §四 交付物

`复核报告-DS-QA-363-…-测试质量.md`（7 列 Evidence Matrix）+ `DONE_DS-QA-363.md`（stage=check/status=done）+ 证据文件。

## §五 结论分档

PASS / PASS_WITH_CAVEAT / FAIL（FAIL 须给出可复现反例与最小修复建议）。

## §六 依据

顾问规格 §三；`scripts/model_health.py` 文档串；`scripts/queue_monitor.py` 接线段；本派单 §一/§二。

## R7 更正注记 · PM-1710（2026-12-29，优先于前文）

本单暂缓，不认领、不重跑。首轮 `.1` 早于开发正式重交和粗评，仅保留历史反例，不作本轮 R11。待 DS-DEV-725 由开发重交、受理检查及未参与实施的 PM 粗评通过，PM 刷新取件指纹并另发新票后，才由独立测试/质量在仓内隔离环境重跑原开发单 C1–C9，包含「已认领且本轮日志命中错误签名」反例；不得沿用旧报告或回执。
