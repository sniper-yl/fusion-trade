---
task_id: DS-DEV-359
stage: dev
role: dev
status: done
created_at: 2026-12-24T16:24:04Z
done_at: 2026-12-24T16:24:04Z
---

# DONE · DS-DEV-359 · 自流转维护小单（切片：M1/F-5 PM 签字段零 spawn）· 开发

> **单号**：DS-DEV-359　**索引**：#701　**台账回合**：DEV-114（派单预取 DEV-111 已被 SL-DEV-062 占用，顺延）
> **承接角色**：开发（系统线）　**基线**：`14b2350`　**R11**：另出 DS-QA-342（#702，dev 不代判）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-359-自流转维护小单-开发.md`（11,965B，MD5 `eb7fcef4e4798f743503af200ef3028b`）
> **patch**：`虚拟团队/流转/patch-DS-DEV-359-M1-F5-PM签字段零spawn-开发.patch`（24,458B，MD5 `a13ed5eb83f6eeb6bc7e77aac1b66fae`，4 文件，基线 `14b2350`，`git apply --check` rc=0，4/4 应用后 MD5=工作区）

## 交付物

| # | 文件 | 内容 |
|---|---|---|
| M1 | `orchestrator/v1/wakeup.py` | PM_SIGN_STAGES / PM_SIGN_ACTIONS / `pm_manual_sign_request()` 新增；`run()` 短路（`role=="pm"` 且 `stage` ∈ {pm-review, test-review} → 写 `state/pm_inbox/<单号>.md` 待人工签 + `state/wakeup.jsonl` 事件 `manual_sign_required`（reason=`pm_sign_not_automatable`），零 adapter 投递，不写 delivered，不计 backoff/max_wakes |
| M1 | `orchestrator/v1/tests/test_dev359_fixes.py` | 新文件（E1 四例 + D2 幂等 + D3 对照，6 passed） |
| M1 | `orchestrator/v1/tests/test_wakeup.py` | 断言修写：pm+pm-review 零 spawn 改为 manual_sign_required 留痕断言；needs_attention 用例移到 qa+test 路径 |
| M1 | `orchestrator/v1/tests/test_done_stage_352.py` | 断言修写：pm+pm-review 零 spawn + manual_sign_required 留痕断言；三段 roles 断言改为 dev/test |

## 验收

- E1-1 pm + pm-review：adapter 调用 0；pm_inbox 1 份（654B）；`manual_sign_required` 1 条（reason=pm_sign_not_automatable）；无 delivered；无 escalate。
- E1-2 pm + test-review：同 E1-1。
- E1-3 pm + test：正常投递（不误伤 pm 其它阶段）。
- E1-4 qa + test：非 pm 角色不受影响（正常投递）。
- D2 幂等：同 (单号, stage) 重复运行 pm_inbox 仍 1 份、manual_sign_required 仅 1 条。
- D3 qa + pm-review：正常投递（对照人工分支只影响 pm 审阅轮）。
- `pytest tests/test_dev359_fixes.py -v` → 6 passed；`pytest tests/ -q` → 481 passed, 89 subtests passed（基线对照：477 passed / 3 failed）。
- patch 基线 `14b2350` `git apply --check` rc=0；4/4 解出物 MD5=工作区。
- 交付件三校验（sign_gate.validate_deliverable / validate_deliverable_head / validate_evidence_matrix）全部通过。

## 三必答（摘要）

见交付件 §三必答（数据口径声明 / 指标来源声明 / 未成交·未执行记录声明）。

## 边界与自检

- M2–M6 未执行，已移出至 #704（DS-DEV-360）。
- 改动域：仅 4 个文件（wakeup.py + 3 测试），不含 scripts/，不触任何库。
