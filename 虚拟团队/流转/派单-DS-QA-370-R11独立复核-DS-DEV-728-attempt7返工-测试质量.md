```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-728.7", "/tmp/pm728_*"]
  parallel_ok: true
```

# 派单：DS-QA-370 · R11 独立复核 DS-DEV-728 attempt 7 返工（API 兼容 + 写库闸门）· 测试质量

> **单号** DS-QA-370｜**索引** #757｜**派单回合** PM-1755（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`strong`
> **被复核单**：DS-DEV-728（#745）· attempt 7 返工交付（outbox `DS-DEV-728.7`，已 seal）
> **注意**：主仓工作区三件已与 patch 输出一致（未提交，随本单结案入库）；复核可直接在主仓跑，也可按 §一 patch 在干净树复现。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #745 | 待复核（PM-1755，粗评通过） | PM 2026-12-30 |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-728-写库备份改表级快照与派单模板-开发.md` | 8,589 B / `ce23bde2ccb8a27439e09e27d073940b`（= outbox `.7` 内同件） | PM 2026-12-30 |
| patch | `虚拟团队/流转/patch-DS-DEV-728-api-compat-scope-gate.patch` | 12,220 B / `57f42bfa5c54a2a50aae1e182b1f1ae5` | PM 2026-12-30 |
| PM 粗评 | `虚拟团队/流转/粗评-DS-DEV-728-attempt7返工-PM.md` | 通过（可派 R11），受理补正项：无 | PM 2026-12-30 |

## §一 取件指纹（被复核单交付物，只读）

| 文件 | size(B) | MD5 |
|---|---|---|
| 交付件（流转根 = outbox `DS-DEV-728.7/`） | 8589 | `ce23bde2ccb8a27439e09e27d073940b` |
| patch | 12220 | `57f42bfa5c54a2a50aae1e182b1f1ae5` |
| `虚拟团队/流转/粗评-DS-DEV-728-attempt7返工-PM.md` | 2855 | `5954662b12b5473235683676b35a235d` |

## §二 复核判据（C1–C6 + R1–R5，须独立复算，不采信交付件/PM 自述）

1. **C1 API/CLI 分层**：`snapshot()` API 层 `full_db_reason` 缺省不抛异常、manifest 记 `null`；CLI 层缺 `--full-db-reason` → rc=2 且不产快照。两段各给命令 + rc 独立实跑。
2. **C2 写库单闸门**：`backup_scope_check.py --write-op` + full 快照 → FAIL rc=2，**已填 `full_db_reason` 也不豁免**（交付 E4 第 3 组语义）；非写库单 full 有理由 → PASS。
3. **C3 回归**：`PYTHONPATH=scripts .venv/bin/python -m pytest tests/test_dsde289a_freshness_update.py -q` → 9 passed；`db_snapshot.py --selftest` rc=0（含 R3a/R3b 两段断言、keep=2 轮转）。
4. **C4 模板同步**：`scripts/dispatch_template.md` §二-B 含 `[--write-op]` 核查命令与语义、§三-B R4 反例改写为「写库单 + full → FAIL，填理由不豁免」；与 18,157 B/`530f5e40…` 逐段一致。
5. **C5 patch 一致性**：patch 在 `git archive HEAD`（基线 `fd74ae60`）干净树 `git apply --check` rc=0，应用后三件 MD5 = `b531fd0c…`/`6c0a1f78…`/`530f5e40…`。
6. **C6 边界**：改动面恰好三件（`db_snapshot.py`/`backup_scope_check.py`/`dispatch_template.md`）；未触碰 `data_copy_sweep.py`、`data/`、纲领正文、队列脚本。
7. **反例 R1–R5**：R1 写库单+full（含已填理由）FAIL；R2 表级缺声明表 FAIL 列 missing；R3 CLI 缺理由 rc=2 不产快照；R4 API 缺理由不抛异常；R5 非写库单 full 有理由 PASS。全部沙箱/自建库复现，禁触生产库。

## §三 CAVEAT 两条（须独立核实）

1. **`--write-op` 是人工开关**：机械闸门依赖粗评方在写库单核查命令上确实传该开关；派单模板 §二-B 已写入「写库单必带」，PM 受理清单是否再列待用户/后续单裁定。
2. **存量 57 处调用点产出 `full_db_reason=null` 整库快照**：向后兼容代价（保 20:00/21:45 定时链路），若改表级属独立改造单不在本单。

## §四 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；三必答齐全；结论 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 不采信开发/PM 自述，全部命令独立实跑落盘留证；沙箱库放 `/tmp`，结案同批清理；禁写库、禁改 `data/`、禁代签结案。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。
