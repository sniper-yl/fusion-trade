# 复核报告｜DS-QA-318（独立复核 DS-DEV-341）· 测试/质量

> **复核人角色**：测试/质量 · **产出会话**：QA 独立会话（session/send 自动投递）
> **单号**：DS-QA-318（R11 预取）· **被复核单**：DS-DEV-341（wakeup QA 阶段投递指针按 stage 选择，索引 #667）
> **派单人**：PM · **台账**：PM-1442 受理粗评 · **上游**：dev 阶段 14:10:20 自动投递 → 14:22 DONE 自动落盘 → 14:25 advance 自动收取
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。
> **基线**：`cb58091` · **patch**：`虚拟团队/流转/patch-DS-DEV-341-QA阶段投递指针按stage选择-开发.patch`
> **亲跑证据**：独立 worktree `/tmp/qa318-wt`（detached @cb58091，patch applied，未 commit）

---

## 结论：PASS

E1–E6 六项判据全部亲自取证通过，PM 证据矩阵与 QA 独立实测一致。

---

## 判据逐条取证（E1–E6）

### E1 patch 完整性 ✅

| 项 | 派单声明 | QA 实测 | 判定 |
|---|---|---|---|
| MD5 | `2f21340e5156f884ac7a72f1463de6b9` | `2f21340e5156f884ac7a72f1463de6b9` | ✅ |
| SHA256 | `ac45675c…`（16 字首） | `ac45675cbce74635…d0a0b0` | ✅ |
| `git apply --check` | rc=0 | rc=0（干净 cb58091 worktree） | ✅ |
| 改动面 | wakeup.py + 新测试文件 | `grep "^diff --git"` 恰 2 文件：`orchestrator/v1/wakeup.py`（11+/3−）+ `orchestrator/v1/tests/test_wakeup_pointer_stage.py`（新增） | ✅ |

### E2 pointer_for 行为亲跑 ✅

在 worktree 流转目录放入真实两件派单文件后亲跑：

```
1) pointer_for("DS-DEV-341", stage="test")
   → 虚拟团队/流转/派单-DS-DEV-341-R11-独立复核-测试质量.md ✅（命中 R11 件）
2) pointer_for("DS-DEV-341")（stage=None）
   → 虚拟团队/流转/派单-DS-DEV-341-R11-独立复核-测试质量.md（与基线 stash 实测输出逐字一致，非回归）✅
3) pointer_for("DS-DEV-341", stage="dev")
   → 同上（非 test 阶段行为不变）✅
4) 无 R11 件时（临时改名移走）stage="test"
   → 虚拟团队/流转/派单-DS-DEV-341-QA阶段投递指针按stage选择-开发.md ✅（回退通用 glob）
5) pointer_for("DS-XXX-999", stage="test")
   → 虚拟团队/流转/派单-DS-XXX-999-*.md ✅（无命中给模式串，不拼绝对路径）
```

注：2)/3) 返回 R11 件是通用 glob 排序末项所致——基线同文件双跑输出一致，证明非 341 改动引入。

### E3 红→绿有效 ✅

- **红**：`git stash` 后基线跑 `tests/test_wakeup_pointer_stage.py` → 5 failed（`TypeError: pointer_for() takes 1 positional argument but 2 were given`，test_wakeup_pointer_stage.py:84）
- **绿**：stash pop 后同文件 → `test_wakeup_pointer_stage.py 6 passed`；加跑 `test_wakeup.py` 合计 **27 passed**（与 PM 粗评一致）

### E4 全量回归零新增红 ✅

| 环境 | 结果 |
|---|---|
| patched @cb58091+341 | `5 failed, 257 passed`（20.37s） |
| 基线 @cb58091（stash 同环境） | `test_zcode_adapters.py` 同 5 红同列表 |

5 例 ambient 红全部落在 `test_zcode_adapters.py::TestZcodeApp`（`test_e5_deliver_accepted` / `test_e6_approval_signal` / `test_e6_session_not_found_permanent` / `test_hold_after_delivery_max_is_bounded` / `test_hold_after_delivery_waits_for_idle`），根因 `常驻宿主不可用（FT_ZCODE_MODE=host）`——静态 worktree 无真实宿主，pre-341 同现，零新增红。（交付件所述 m6 cron 竞态 2 例在本次静态 worktree 未现，属时序性 ambient，与 341 无关。）

### E5 边界未越 ✅

`git diff | grep "STATE_ROLE|HOLD_TYPES|PUSH_TYPES|backoff|BACKOFF|resolve_role"` → 零命中。改动仅 `pointer_for()` 签名/函数体与调用点传 `stage`，全部禁区（STATE_ROLE / resolve_role / HOLD_TYPES / PUSH_TYPES / 退避参数）未碰。

### E6 证据矩阵核磁盘 ✅

- 交付件 `## 三、Evidence Matrix` 五行七列齐全（E 项/命令/输出摘要/产物路径/mtime/size/MD5），「指标来源声明」「未成交记录：无」在位。
- 实测主仓 `orchestrator/v1/wakeup.py` MD5 = `135be44ab9ff310635896e35849130e9`，与矩阵 E1 行声明逐字一致。
- `test_wakeup_pointer_stage.py` MD5 = `cbe9d73002a6bcb9b707b3e024a78d5b`。
- worktree 版 wakeup.py 与主仓差 20 行，逐行 diff 核验全部为 DS-DEV-340 的 `resolve_role` 改动（340 与 341 在 dev 工作树叠加、341 patch 只含自身改动），零 341 内容缺失、零意外混入。

---

## 非阻断注记

1. worktree 复跑 E2 时需自行放入两件派单文件（流转目录未跟踪文件不随 git worktree 检出）——不影响结论，仅提示复现步骤。
2. E4 的 5 例 ambient 红为环境依赖（FT_ZCODE_MODE=host），在含真实宿主的环境应转绿；不属本单范围。
3. pointer_for 的 R11 优先分支只在 `stage == "test"` 生效，其余 stage 一律走通用 glob——语义正确（test-review 阶段 role=pm，派单件名无 R11 约定，回退通用 glob 是合理行为）。

---

## 约束声明

- 本报告由 QA 会话亲自落盘，PM 未代写（派单 §四硬约束）。
- 只读操作，未碰生产库；临时 worktree `/tmp/qa318-wt` 结案前清理。
- 不判 gate、不结案、不改索引状态（QA 只复核，结案归 PM）。

*测试/质量（本会话） · 2026-12-17 · QA-318 · DS-QA-318 R11 独立复核 DS-DEV-341：PASS（pointer_for stage 路由六判据亲证，27 passed / 5 ambient 红同基线，边界未越，证据矩阵与磁盘一致）。*