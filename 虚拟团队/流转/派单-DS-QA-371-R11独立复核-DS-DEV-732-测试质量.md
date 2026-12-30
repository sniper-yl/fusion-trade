```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-732.2", "/tmp/pm_732*"]
  parallel_ok: true
```

# 派单：DS-QA-371 · R11 独立复核 DS-DEV-732（#751）盖章检查 patch 已在 HEAD 视为已应用 · 测试质量

> **单号** DS-QA-371｜**索引** #758｜**派单回合** PM-1756（2026-12-30）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`strong`
> **被复核单**：DS-DEV-732（#751）· attempt 2 交付（outbox `DS-DEV-732.2`，未 seal；PM 按 05 §十二 补齐形式后受理）

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #751 | 已派发 → 待复核（PM-1756，形补正后粗评通过） | PM 2026-12-30 |
| **补正件（复核用交付）** | `虚拟团队/流转/交付-DS-DEV-732-2-PM形式补正.md` | 3,802 B / `f35c6565…`（精确标题 + 解释器行 + 相对路径，实质未改） | PM 2026-12-30 |
| **完整 patch** | `虚拟团队/流转/patch-DS-DEV-732-2-full.patch` | 8,984 B / `3f549f15…`（`queue_ticket.py` + `test_seal_patch_applied.py` 两件，235 行） | PM 2026-12-30 |
| 原交付留档 | outbox `DS-DEV-732.2/交付-DS-DEV-732-2.md` | 5,452 B / `a0bdee0e…`；原 patch `patch-DS-DEV-732-2.patch` 2,082 B / `5d70aaeb…`（仅 `queue_ticket.py`，形式缺件不用于复核） | PM 2026-12-30 |
| PM 粗评 | `虚拟团队/流转/粗评-DS-DEV-732-attempt2返工形式补正-PM.md` | 通过（可派 R11），受理补正项：有（3 项） | PM 2026-12-30 |

## §一 取件指纹（复核判据以补正件 + 完整 patch 为准）

| 文件 | size(B) | MD5 |
|---|---|---|
| `虚拟团队/流转/交付-DS-DEV-732-2-PM形式补正.md` | 5532 | `f35c65650b372935c3f56a5585d9692e` |
| `虚拟团队/流转/patch-DS-DEV-732-2-full.patch` | 10154 | `3f549f15ec869bc87aa1e0379b8ffc58` |
| `虚拟团队/流转/粗评-DS-DEV-732-attempt2返工形式补正-PM.md` | — | （PM 件，辅证） |

## §二 复核判据（C1–C5 + R1–R5，独立复算）

1. **C1 改动点**：`_check_patch` 正向 `git apply --check` 失败后补跑 `git apply --check --reverse`，rc=0 判「patch 内容已在 HEAD 中（已应用）」PASS，其余 fail-closed；不动 `PATCH_ROLES`。
2. **C2 定向测试**：`git archive HEAD` 干净树应用完整 patch 后跑 `orchestrator/v1/tests/test_seal_patch_applied.py` → 8 passed（C1–C3 + R1–R5）。
3. **C3 反例**：0 字节 patch → FAIL rc=128；缺 patch/缺文件/部分已应用/脏工作区按 clean HEAD 判，全部 fail-closed（自建 /tmp 沙箱复现，禁触生产）。
4. **C4 回归**：`FT_ZCODE_MODE=inline pytest -q`（orchestrator/v1）对比基线 `ca2fe4a0` 与修复 `233cebd3`：失败集一致、+8 新增通过（交付 E2，PM 侧已复算一次）。
5. **C5 形式**：补正件 `form_precheck.py` 5/5 PASS；补正前后差异只限于标题/解释器行/路径前缀/完整 patch 四类纯形式，实质判据与证据数字未改。
6. **反例 R1–R5**：R1 空 patch FAIL、R2 缺 patch FAIL、R3 缺文件 FAIL、R4 部分已应用 FAIL、R5 脏工作区按 clean HEAD 判。

## §三 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；三必答齐全；结论 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`。
- 不采信开发/PM 自述，全部命令独立实跑落盘留证；沙箱放 `/tmp`，结案同批清理；禁写库、禁改 `data/`、禁代签。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。
