# 粗评：DS-DEV-326 · 修复 m6_e2e_drill.py 诊断路径 `--keep` 下 KeyError（O2 另单）

> 单号：DS-DEV-326　索引 #651　台账回合 PM-1370（派单）　承接角色：开发
> 基线：`8b63280`　粗评人：PM（本会话）　粗评日期：2026-12-14
> 结论：**PASS → 派 R11（DS-QA-301）**

---

## 一、受理检查（三读一核）

| 项 | 结果 |
|---|---|
| 索引 #651 状态 | **已派发**（PM-1370 派单，R11 预取 DS-QA-301、收口 PM-1371、基线 8b63280） |
| 台账回合 | PM-1370 三单派单回合（O2 另单、范围/编号/五要素投递一致） |
| 交付件落盘 mtime | 交付报告 14:28:09（14,837 B）、patch 14:03:40（5,854 B / MD5 `97f7feda6851e23a4e96b1a195fa75ec`）、新增测试 `tests/test_m6_e2e_drill.py` |
| 非 PM worktree 交接 | `/tmp/dsdev326-wt` 产出已导出到 PM 主仓 `虚拟团队/流转/`：交付件 + patch + 测试代码在 patch 内；三源齐全 |
| 三源一致 | ✅ 索引 / 台账 / 交付件 mtime 一致，判定已交付 |

## 二、粗评核验（对照派单 §三 E1–E8 + R1–R4）

PM 在独立 worktree `/tmp/pm1370-review-326`（基线 `8b63280`）`git apply --check` rc=0、`git apply` rc=0 后亲跑：

| 门 | 判据 | PM 亲跑结果 |
|---|---|---|
| E1 | `--keep --mode explode` KeyError 消除 | `python3 orchestrator/v1/drill/m6_e2e_drill.py --mode explode --keep --repeat 3 --root /tmp/pm1370-e1 --now 2026-12-14T09:00:00Z` → rc=0、`PASS（13/13 门通过）`、诊断打印含 skipped 且 channel 以 None 呈现；✅ PASS |
| E2 | 三类字段缺失健壮 | 新增测试 `test_diagnostic_missing_fields_tolerated` 注入 invalid_hold（task_id/stage/channel 全缺）、仅缺 channel、字段齐全三类记录，`--keep` 下均不抛；✅ PASS |
| E3 | 四模式正式路径不变 | null / fs_queue / explode / fail-delivery 各 `--repeat 3` 全 rc=0、均 `PASS（13/13 门通过）`；`check_r3` 门控零改动；✅ PASS |
| E4 | wakeup.py 契约不破 | `git diff 8b63280 -- wakeup.py` 为空；`test_wakeup.py` 由全量套件覆盖通过；✅ PASS |
| E5 | 回归测试到位 | `python3 -m unittest -v tests.test_m6_e2e_drill` → Ran 2 OK（含 R1/R2 两例）；✅ PASS |
| E6 | 核心零改动 | patch 只含 `orchestrator/v1/drill/m6_e2e_drill.py` 3+/3−；核心六文件 / `orchestrator.py` / `proto/` / `adapters/` / `wakeup.py` diff 全空；✅ PASS |
| E7 | 平台无关 | 无平台专名、绝对路径、`new_tdx`；✅ PASS |
| E8 | patch 可套用 | 基线 `8b63280` apply --check + apply 均 rc=0，文件清单 + MD5 一致，无越权文件；✅ PASS |

反例 R1（`--keep --mode explode`）/ R2（invalid_hold 字段全缺）/ R3（四模式不带 keep）/ R4（禁改 wakeup.py）均由上列亲跑与 diff 边界覆盖，全部符合期望。

## 三、结论与 CAVEAT

- **PASS**：E1–E8 + R1–R4 全过，修复有效、边界干净、回归到位。
- CAVEAT：无（历史 24h 未取证属 DS-DEV-319 已结案项，不随本单复述）。
- 交 R11 DS-QA-301 独立复核；本粗评不替代复核。

*PM（本会话） · 2026-12-14 · DS-DEV-326 粗评 PASS · 派 R11 DS-QA-301*
