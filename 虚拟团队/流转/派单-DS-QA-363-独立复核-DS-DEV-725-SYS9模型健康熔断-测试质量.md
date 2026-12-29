# 派单：DS-QA-363 · R11 独立复核 DS-DEV-725 SYS-9 模型健康熔断 · 测试质量

> **单号** DS-QA-363｜**索引** #742｜**派单回合** PM-1708（2026-12-29）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P0
> **被复核单**：DS-DEV-725（#740）· SYS-9 模型健康熔断｜**施工 commit** `e0e3594`（基线 `62afb4e`）
> **来源**：顾问规格 `顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §三 验收判据。

```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/"]
  parallel_ok: true
```

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #740 | 已派发 | PM / PM-1708 |
| 施工 commit | `git show e0e3594 --stat` | 4 件施工 + 文档，无夹带 | PM / PM-1708 |
| 全量回归 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` | 709 passed | PM / PM-1708 |
| 编号占用 | `grep -rn "DS-QA-363" 虚拟团队/` | 未占用 | PM / PM-1708 |

## §一 复核对象（取件指纹，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `scripts/model_health.py` | 17739 | 2026-12-29 10:11:31 | `502a3fb42bceb9101639b671b3fb6829` |
| `config/model_health.yaml` | 1126 | 2026-12-29 10:11:36 | `0a78a61db6354a31808e9bf51607e29b` |
| `scripts/queue_monitor.py` | 56915 | 2026-12-29 10:12:13 | `0c19978a8b68a493622931f422b9968c` |
| `orchestrator/v1/tests/test_sys9_model_health.py` | 10329 | 2026-12-29 10:12:30 | `c2a0ff6212c4aea8589933715319cf0d` |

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
