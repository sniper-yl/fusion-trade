# 交付：DS-DEV-715 · T16 route 感知幂等收口（工作区未归属改动） · 开发 · 第 1 次

> **单号** DS-DEV-715｜**索引** #718｜**票** `_queue/claimed/dev/DS-DEV-715.1.md`（attempt=1，stage=check）
> **承接角色** 开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **基线** `HEAD=ad1e2c2`（714 已入库，D-5 已在 HEAD）
> **派单** `虚拟团队/流转/派单-DS-DEV-715-T16-route感知幂等收口-开发.md` §二 T16-1..T16-5 / §五
> **零写库**：本单全程未碰运行库与分钟线库；所有真跑均在 `/tmp` 队列根

---

## §一 三必答

1. **数据口径声明**：本单不改任何复权/口径逻辑，不读不写任何行情库；无第三套复权口径引入。改动只涉及自流转队列的幂等判断（`attempt` 感知），与行情数据无关。
2. **指标来源声明**：无指标计算改动；判据证据全部来自沙箱真跑的测试输出、目录状态与双树 pytest，见 §六 Evidence Matrix。
3. **未成交·未执行记录声明**：无交易执行；沙箱不起真实会话（mock `check_delivery`），不涉及真实 claimant 进程。

## §二 结论

工作区 `scripts/queue_monitor.py` 里 18:43 同批编辑留下的 **T16 段（attempt 感知幂等）经正式归属、评审通过，保留**，未与 `route_round` 语义冲突：

- 新增 `_routed_attempt(summary)`：读 `pm_inbox/<tid>.md` 摘要里的 `attempt=<n>`；文件不存在/读不到/无字段 → `None`（视为未路由）。正则 `attempt\s*=\s*(\d+)`。
- `route_round()` 幂等判断由「`pm_inbox/<tid>.md` 存在即跳过」改为「同一 attempt 已路由 → 跳过；**更新的 attempt 必须重新路由**」：`prev_att = _routed_attempt(...)`；`prev_att is not None and prev_att >= attempt` 才 `continue`。
- 修复的缺陷：旧口径只按 tid 判摘要存在 → 返工 attempt 2 被整单跳过，摘要永久停在旧 attempt、claimed 槽不释放。新口径下 attempt 递增会重新路由并生成新摘要（含 attempt=2）。
- patch 只含 T16 增量（`_routed_attempt` + `route_round` 幂等判断 + `import re`），**不含** D-5（`_attempt_sealed`/`release_sealed_claimant` 0 新增）、不含 713 的 D-1~D-4 hunk。
- C8 双树（`ad1e2c2` vs `ad1e2c2`+patch）`^FAILED` diff 为空，0 新增失败。

## §三 改动清单（patch 仅含 T16 增量）

| 文件 | 增 | 删 | 内容 |
|---|---|---|---|
| `scripts/queue_monitor.py` | 19 | 2 | `import re`；新增 `_routed_attempt()`（562–571）；`route_round()` 幂等判断改 attempt 感知（588–595） |
| `orchestrator/v1/tests/test_dev715_t16_route_idempotency.py` | 129 | 0 | 新增 T16 定向测试（6 用例） |

- `git apply --numstat`：`19 2 scripts/queue_monitor.py` + `129 0 orchestrator/v1/tests/test_dev715_t16_route_idempotency.py`。
- D-5 符号校验：patch 内 `^\+.*(_attempt_sealed|release_sealed_claimant)` **0 命中**（`_attempt_sealed` 仅作上下文行出现，属 714 已入库内容）。
- 干净树 `git apply --check` rc=0（`/tmp/c8a_*`，见 E1）。

## §四 测试设计

新增 `orchestrator/v1/tests/test_dev715_t16_route_idempotency.py`（6 用例，全过）：

| 用例 | 覆盖判据 | 断言 |
|---|---|---|
| `test_routed_attempt_parses_attempt_value` | T16-2 解析 | 摘要含 `attempt=3` → 返回 3 |
| `test_routed_attempt_missing_file_returns_none` | T16-2 容错 | 文件不存在 → None |
| `test_routed_attempt_no_attempt_field_returns_none` | T16-2 容错 | 无 attempt 字段 → None |
| `test_same_attempt_already_routed_skips` | **T16-2 轮①** | 同 attempt 已路由 → 跳过，摘要逐字不变 |
| `test_newer_attempt_reroutes_and_rewrites_summary` | **T16-2 轮②** | attempt 递增 → 重新路由，新摘要含 attempt=2、不含旧摘要 |
| `test_routing_releases_claimed_slot` | T16-3 回归 | 路由成功后 claimed 槽释放 |

- 沙箱用 `tempfile.mkdtemp`（`/tmp`），真实 `tasks/`、`虚拟团队/流转/`、`data/` 零写入。
- `qt.check_delivery` 为 713/714 已验证组件、非本单改动点，沙箱内 mock 为全 ok，使 `route_round` 全链路（幂等判断 → 摘要写入 → claimed 释放）真实执行。

## §五 C8 双树

- 口径（派单 T16-4）：`git archive ad1e2c2` 两棵（A=基线、B=A+patch），`env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q`，对比 `^FAILED` 集合。
- 结果：**A 树 621 passed / 91 subtests passed；B 树 627 passed / 91 subtests passed；`^FAILED` 集合 diff 为空 → 0 新增失败**。
- B 树 627 = A 树 621 + 本单新增 6 个测试，无回归。

## §六 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git apply --numstat <patch>`；`grep -nE '^\+.*(_attempt_sealed\|release_sealed_claimant)'` | numstat=`19 2 queue_monitor.py` + `129 0 test_dev715...py`；D-5 新增 0 命中；`_routed_attempt` 新增在案 | `_evidence/DS-DEV-715/T16-1.md` | 2026-12-27T00:41:56 | 1928 | 0e3f3c22f4564ffc795c06468162e102 |
| E2 | `pytest tests/test_dev715_t16_route_idempotency.py -v` | 6 passed；轮①同 attempt 跳过、轮②attempt 递增重路由 | `_evidence/DS-DEV-715/T16-2.md` | 2026-12-27T00:42:20 | 1187 | 49f92bb0f8b6ee2982150d89845a67b1 |
| E3 | `pytest tests/test_dev360_fixes.py -q`（含 C-15 route_round） | 30 passed | `_evidence/DS-DEV-715/T16-3.md` | 2026-12-27T00:42:26 | 493 | f5b40e46d0ef968901c35d53e69519fc |
| E4 | `env -u FT_ZCODE_MODE pytest orchestrator/v1 -q`（A/B 双树） | A=621 passed/91 subtests；B=627 passed/91 subtests；`^FAILED` diff 空（0 新增失败） | `_evidence/DS-DEV-715/T16-4.md` | 2026-12-27T00:43:16 | 528 | 83af64a8ad8648dd3309182f3f627a2e |
| E5 | `git status --short`；`git rev-parse --short HEAD`；`git status --short data/` | 仅 queue_monitor.py + 新测试 + 交付件；HEAD=ad1e2c2 未 commit；data/ 无改动 | `_evidence/DS-DEV-715/T16-5.md` | 2026-12-27T00:41:59 | 354 | 916e217f05f725b9684de99024472c79 |

## §七 遗留与风险

- 无新增遗留。`_routed_attempt` 依赖摘要里的 `attempt=<n>` 字段，该字段由 `_summary_fields` 生成（既有格式，未改）；若未来摘要格式变更需同步正则。
- 本单不 commit（派单 §二 T16-5），入库由 PM 按归属规则执行。

## §八 回退方案

不适用（判定保留，未走「回退」分支）。若需回退：删除 `scripts/queue_monitor.py` 的 `_routed_attempt` 段与 `route_round` 幂等判断改动、删新增测试文件即可，回退后双树应 0 新增失败。

## §九 歧义与裁决

无歧义。T16 段与 `route_round` 语义一致：旧口径「摘要存在即跳过」正是返工 attempt 被跳过的缺陷，attempt 感知是正确修复方向。未触发 §五「判据不可达或与 713/714 冲突」停手条件。

*开发 · 2026-12-27 · DS-DEV-715 · 第 1 次*
