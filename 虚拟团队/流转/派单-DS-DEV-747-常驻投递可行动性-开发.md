```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/queue_monitor.py", "orchestrator/v1/tests/test_resident_actionable_delivery.py"]
  parallel_ok: true
```

# 派单：DS-DEV-747 · 常驻投递可行动性（await_sign 卡不进 PM 待办 + busy 不记同票冷却） · 开发

> **单号** DS-DEV-747｜**索引** #787｜**派单回合** PM-1816（2027-01-01）｜**承接角色** 开发｜**优先级** P1｜**model_tier** 按派发时配置
> **来源**：PM 指针 `orchestrator/v1/state/role_inbox/pm/_done/派下一张系统线-常驻投递可行动性-20270101.md`（顾问触发唤醒，2027-01-01 晚实测两缺陷）
> **上线动作**：单功能（投递层可行动性过滤 + busy 不记同票 ledger），独立复核；复核单号于派复核时按实测最大号取

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-747 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-01 |
| 读索引实行 | `grep -n "DS-DEV-747" 虚拟团队/流转/00-任务闭环索引.md` | 新增 #787 行（本派单同拍登记） | PM 2027-01-01 |
| 读写台账最近回合 | `tail -40 虚拟团队/05-台账.md` | PM-1815 为本单前水 | PM 2027-01-01 |
| 冲突检查 | `./scripts/pre_dispatch_check.sh DS-DEV-747` | rc=0 | PM 2027-01-01 |
| 并行性 | 与 DS-DEV-746 / DS-QA-389 无共享文件（本单改 `queue_monitor.py` 投递层；746/389 为 `legacy_auto_issue.py` 交付链） | 可并行；不得改 746/389 在办件 | PM 2027-01-01 |

## §一 接口契约

- 不改 CLI 参数（`scripts/queue_monitor.py` 现有 `--dry-run/--json/--poll-cooldown-s` 保持）。
- 不改票面七要素、不改 `orchestrator/v1/adapters/codebuddy_resident.py`、不改 `queue_ticket.py`。
- 可行动性判定以 `orchestrator/v1/state/hold/<tid>.md` 存在为准（类型含 `await_sign`/`user_pause`/`await_done`/`drift` 均视为**不可行动**）；`pm_inbox` 顶层未受理摘要不受影响。
- 事件名沿用现有：`resident_wake_nothing`（本轮无待办，可新增）、`resident_wake_gate`、`poll_claimed_busy`、`resident_wake_busy`；不得改既有事件字段。

## §二 背景缺陷（今晚实测，必须修）

1. **缺陷 A（空唤醒）**：`_resident_todo_items("pm", q, repo_root)`（`scripts/queue_monitor.py:502`）把 `tasks/pm-review/*.json` 与 `tasks/test-review/*.json` **无条件**全量当待办，不看 `state/hold/`。当前 DS-DE-300/DS-QA-386/387/388 四卡停 `test-review` 等用户签字（hold=`await_sign`），PM 被反复空唤醒（16:44/17:16/17:29…，每指纹冷却 1800s 重复至 `max_wakes=3`），回「无新件」烧 token。
2. **缺陷 B（busy 仍记同票冷却）**：worker poll 侧 `plan_round` 投递结果 `info["ok"]` 且 `skipped_duplicate=True`（`already_running`）时，第 2493 行 `ledger[c["key"]] = qt.now_iso()` 仍写同票 ledger → 下一轮 poll 命中 `poll|…` 冷却 30min，忙时丢唤醒。PM 侧 `_wake_one` 第 585-586 行已有 `not info.get("skipped_duplicate")` 判定，worker 侧漏同一判定。

> **PM 收口头注记**：指针原文建议复用 `_resident_oneshot_reasons` / `once_reason_reasons` 两个字典，实测当前 `scripts/queue_monitor.py` **无此二符号**（全仓 grep 为空）；本派单按「hold 文件存在即不可行动」的可验证口径收紧，不要求实现这两个符号。

## §三 验收门槛

### §三-A 正向门槛（6 条阻塞，每条带可执行验收命令）

- **A1（阻塞）**：`_resident_todo_items("pm", q, repo_root)` 跳过有 hold 文件的卡——`state/hold/<tid>.md` 存在时，`pm-review`/`test-review` 下该 `tid.json` 不计入；`pm_inbox` 顶层摘要与无 hold 的 review 卡仍计入。
  - 命令：`.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k t_a1_hold_cards_excluded`
- **A2（阻塞）**：同拍混合样本（2 个等签字卡 + 1 个 `pm_inbox` 未受理摘要）→ 扫描集合仅含摘要；纯等签字样本 → 空集合且 `resident_trigger_round(dry_run=True)` 不产生任何 `resident_wake_sent`，可行动性为空时记 `resident_wake_nothing`。
  - 命令：`.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k "t_a2_mixed or t_a2_empty"`
- **A3（阻塞）**：worker poll 侧 busy 不记同票冷却——`plan_round` 收到 `ok=True` + `skipped_duplicate=True` 时不写 `ledger["poll|<role>|<tid>"]`；同一沙箱下一轮（无在飞）同票仍可投递。
  - 命令：`.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k t_a3_busy_no_ledger`
- **A4（阻塞）**：busy 事件留痕保留——`poll_claimed_busy` / `resident_wake_busy` 仍写；且 busy 不 `record_wake_gate`（不消耗 max_wakes）。
  - 命令：`.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k t_a4_busy_events`
- **A5（阻塞）**：新增测试 `orchestrator/v1/tests/test_resident_actionable_delivery.py` 全过，既有常驻/并行/唤醒单测不回归。
  - 命令：`.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py orchestrator/v1/tests/test_resident_dispatch.py orchestrator/v1/tests/test_sys11_parallel_dispatch.py orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py -q`
- **A6（阻塞）**：生产零写入——沙箱测试全程临时目录；真实仓 dry-run 后生产 `虚拟团队/流转/_queue/` 与 `orchestrator/v1/state/hold/` 文件数/mtime 不变。
  - 命令：`.venv/bin/python - <<'PY'
import sys; sys.path.insert(0, "scripts")
from pathlib import Path
import queue_monitor as qm
q = qm.qt.Queue(qm.qt.DEFAULT_QUEUE_ROOT)
r = qm.resident_trigger_round(q, Path("."), dry_run=True)
pm_items = [x["items"] for x in r if x["role"] == "pm"]
print("pm_items=", pm_items)
assert pm_items == [] or all(not any("DS-DE-300" in i or "DS-QA-38" in i for i in it) for it in pm_items)
PY`

### §三-B 反例门槛（并入上述 6 条，不另计上限）

- R1：hold 文件为 `user_pause`（如 DS-DEV-736/742/743 暂缓卡）→ 同样不计入待办（不得只判 `await_sign`）。
- R2：hold 文件与卡文件 `tid` 必须按卡内 `task_id`/文件名精确对应，不得前缀误伤同族单（如 `DS-QA-38` 不得因 `DS-QA-388` 被误排）。
- R3：`state/hold` 目录不存在 / 空目录时行为等价于无 hold（不得抛异常、不得清空全部待办）。

### §三-C 判据上限、验收命令清单、预算与澄清（05 §十五）

**判据上限**：阻塞判据 6 条（A1–A6）。

**预算**：token 150 万；墙钟 2 小时；同单实质打回 2 次 → 停单报 PM。

**澄清通道**：判据字面不明先写交付件「澄清记录」并等 PM 裁定，不得自行改判据级别或删判据。

## §四 结论分档

PASS（A1–A6 全过）/ PASS_WITH_CAVEAT / FAIL（阻塞不达 = 打回）。

## §五 执行约束

- 🐍 一切 Python 用 `.venv/bin/python`（禁裸 `python`/`python3`）；禁改系统 Python。
- 禁 `git add .`/`-A`；开发只交付不自行结案提交（patch 由 PM 结案入库）。
- 证据 `## Evidence Matrix`（七列，含 `解释器` 行 3.14.10，命令 `.venv/bin/python -V`）；三必答三字段字面在位（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`）。
- 禁写生产库 `data/`；禁改 `虚拟团队/流转/_queue/` 生产票盘与 `orchestrator/v1/state/`；测试一律临时目录 + mock CLI。
- 不得改 DS-DEV-746 / DS-QA-389 在办交付与证据。

## §六 交付物与取证

- 交付件 `虚拟团队/流转/交付-DS-DEV-747-常驻投递可行动性-开发.md`（含 `## Evidence Matrix`、三必答、亲跑命令+输出+rc）。
- `patch-DS-DEV-747-actionable-delivery.patch`（仅 `scripts/queue_monitor.py` + 新增测试文件两路径）。
- `outbox/DS-DEV-747.1/`（`queue_ticket.py seal` 盖章；不得预写 DONE）。

## §十 Git 结案提交锁定四字段

- 归属线：系统线（DS-*）
- 提交人：PM
- 提交范围：`scripts/queue_monitor.py`、`orchestrator/v1/tests/test_resident_actionable_delivery.py`、交付件/派单/复核/证据
- 禁带：`git add .`/`-A`；不得夹带其他单文件

## §十一 测试函数固定命名（供验收命令机械定位）

`orchestrator/v1/tests/test_resident_actionable_delivery.py` 必须包含以下函数名（pytest 收集）：

- `test_t_a1_hold_cards_excluded`
- `test_t_a2_mixed_scan_only_actionable`
- `test_t_a2_empty_scan_no_wake`
- `test_t_a3_busy_no_ledger`
- `test_t_a4_busy_events`
- `test_t_a5_regression_all_green`（可仅作为元断言占位，pytest 全过即可）
- `test_r1_user_pause_excluded` / `test_r2_tid_exact_match` / `test_r3_no_hold_dir_ok`

*PM 派单 · PM-1816 · 2027-01-01*

## §十二 返工指令（PM-1818 粗评 FAIL · attempt 3）

> 粗评件 `虚拟团队/流转/粗评-DS-DEV-747-常驻投递可行动性-PM.md`（结论 FAIL）；证据 `虚拟团队/流转/_evidence/PM-1818-DS-DEV-747-attempt2-亲跑/`；返工交付 `outbox/DS-DEV-747.3`（attempt=3，P0）。

1. **阻塞 A1/A2/A4 验收命令 rc=5**（`6 deselected, 0 collected`）：派单 §十一 固定 9 个函数名仅 `test_t_a3_busy_no_ledger` 一致（交付自拟 `test_t_a1_hold_filters_card_nonempty` 等 5 个名）。须按 §十一 9 个固定函数名重排/补齐测试，使 §三-A 的 A1/A2/A3/A4 命令逐条 rc=0。
2. **补 A2 实质断言**：混合样本「2 张 await_sign 等签字卡 + 1 条 `pm_inbox` 未受理摘要」→ 扫描仅含摘要；纯等签字样本 → 空集合并以 `resident_trigger_round(dry_run=True)` 断言不产生 `resident_wake_sent`、`resident_wake_nothing` 落账。
3. **补 A4 实质断言**：busy 路径（`ok=True` + `skipped_duplicate=True`）仍写 `poll_claimed_busy` / `resident_wake_busy` 留痕，且不 `record_wake_gate`（不消耗 max_wakes）。
4. **补 R1/R2/R3 反例测试**：R1 `user_pause`（及 `await_done`/`drift`）hold 同样排除；R2 `task_id`/文件名精确匹配（`DS-QA-38` 不得因 `DS-QA-388` 被误排）；R3 `state/hold` 目录不存在/空目录行为等价无 hold、不抛异常、不清空待办。
5. **澄清记录**：`_resident_todo_items` 返回值由 `list` 改 3 元组、`_resident_todo_content` 新增「待办事件：受理」尾行均超出派单 A1–A6 范围 → 在交付件「澄清记录」给出依据或回退/删除（不得以未裁定扩展混入）。
6. **A5 口径**：新测试单跑 6 passed 已达；四文件回归命令 `3 failed, 62 passed`，未打 patch 基线同为 `3 failed, 56 passed`（同三项既有基线失败，非本 patch 引入）。返工交付件须写明该 3 项基线失败口径，其余既有常驻/并行/唤醒单测不得新增失败。

*PM 返工 · PM-1818 · 2027-01-01*

## §十三 判据更正（PM-1819 · 2027-01-01 · 来源指针 `role_inbox/pm/747判据纠正-hold非不可行动-20270101.md`）

> **更正对象：A1 / R1 的「hold 文件存在即不可行动」口径作废**。实证：DS-DEV-747 在 `pm-review`（pm_step=accept）时 advance 生成 `state/hold/DS-DEV-747.md`（await_sign，闸门未签字标记），18:51–18:53 queue_monitor 记为 `drop_reason=ticket_held_await_sign` 被排除——PM 可行动的新交付卡会被过滤，空唤醒变漏唤醒。

- **可行动性新判据（唯一）**：
  - **排除**：① hold 类型 `user_pause`（任何卡均排除）；② `test-review` 且结案评审阶段（`pm_step=close` 或 history 末事件 `pm_close_gate_manual`，等用户签字）的卡（hold=`await_sign`）。
  - **必须计入**：`pm-review` 的 accept/review/r11 子步卡，即使 `state/hold/<tid>.md` 存在（类型 `await_sign`）也必须计入待办；`pm_inbox` 顶层未受理摘要仍计入；`test-review` 非结案评审阶段无排除依据。
- **A1 改写（阻塞，仍用原命令）**：`-k test_t_a1_hold_cards_excluded` 只验「`test-review` 结案评审等签字卡（hold=`await_sign` + history 末 `pm_close_gate_manual`）被排除；无 hold 的 `pm-review` 卡与 `pm_inbox` 摘要仍计入」；**不得**再以「任意 hold 存在即排除」实现。
- **新增阻塞判据 A7（阻塞）**：`pm-review` + hold(`await_sign`, accept/review/r11) 样本必须进待办；`test-review` + close 阶段（history 末 `pm_close_gate_manual`）样本必须排除；`user_pause` hold 仍排除。
  - 命令：`.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k test_t_a7_hold_scope`
- **§十一 固定函数名追加**：`test_t_a7_hold_scope`（与前述 9 名合计 10 名，须全部被 pytest 收集，A1/A2/A3/A4/A7 命令逐条 rc=0）。
- **R1 改写**：`user_pause` hold 仍排除；`await_done` / `drift` 等非 `user_pause` hold 不得单独作为排除 PM 可行动闸门卡的依据（须结合卡状态与结案评审阶段判据）。

*PM 判据更正 · PM-1819 · 2027-01-01*

## §十四 返工指令（PM-1820 粗评 FAIL · attempt 4）

> 粗评件 `虚拟团队/流转/粗评-DS-DEV-747-常驻投递可行动性-PM.md` §七；证据 `_evidence/PM-1820-DS-DEV-747-attempt3-亲跑/`；返工交付 `outbox/DS-DEV-747.4`（attempt=4，P0）。

1. **先重读本派单 §十三（判据更正）**：attempt 3 未落实 §十三，仍按旧「任意 hold 即排除」实现（`_has_hold` 任何 type），生产会把 `pm-review` accept/review/r11 的卡（含本单自身）过滤掉。
2. **改写可行动性判据**：仅 ① `user_pause` hold（任何卡）与 ② `test-review` 且结案评审阶段（`pm_step=close` 或 history 末事件 `pm_close_gate_manual`）排除；`pm-review` accept/review/r11 的卡即使存在 `await_sign` hold 也必须进待办；`pm_inbox` 摘要仍计入；非 `user_pause` hold 不得单独排除可行动闸门卡。
3. **新增固定函数 `test_t_a7_hold_scope`**（§十一 合计 10 名，须 pytest 可收集），使 A7 命令 rc=0：
   `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k test_t_a7_hold_scope`
   覆盖：`pm-review` + `await_sign` hold（accept/review/r11）进待办；`test-review` + close 阶段（`pm_close_gate_manual`/`pm_step=close`）排除；`user_pause` hold 排除。
4. **同步改写 A1/A2/R1 测试**为 §十三 新语义（不得再把「任意 hold 即排除」写进断言）。
5. **保留 attempt 3 已达标项**：§十一 9 个固定名、A2 混合样本/无唤醒/`resident_wake_nothing`、A4 busy 留痕/不 `record_wake_gate`、R2 精确 tid、R3 无 hold 目录、签名恢复 `list`、A5 基线 3 例口径说明；A1/A2/A3/A4/A5/A7 验收命令逐条 rc=0（A5 既有 3 例基线失败照实登记）。

*PM 返工 · PM-1820 · 2027-01-01*

## §十五 判据更正（PM-1822 · 2027-01-01 · A6 断言口径）

> 背景：attempt 4 交付 E6 显示 A6 字面命令 rc=1。经核，`§三-A A6` 断言文本写于 §十三 之前（「pm_items 不得含 DS-DE-300 / DS-QA-38」），与 §十三「排除判据唯一，凡与旧口径冲突处以本条为准」冲突。本裁定只改断言口径，**零写入意图不变**。

- **A6（阻塞，改写后）**：`resident_trigger_round(..., dry_run=True)` 后 `pm_items` 必须满足：① `pm-review` accept/review/r11 卡与 `pm_inbox` 顶层摘要**计入**；② `test-review` 且处 close 阶段（`pm_step=close` 或 history 末事件 `pm_close_gate_manual`）的卡与 `user_pause` hold 卡**排除**；③ 扫描前后 `orchestrator/v1/state/` 与 `_queue/` 文件指纹零变化。
- **验收命令（改写后）**：
  ```bash
  .venv/bin/python - <<'PY'
  import sys, pathlib; sys.path.insert(0, "scripts")
  import queue_monitor as qm, queue_ticket as qt
  root = pathlib.Path(".").resolve(); q = qt.Queue(root / "虚拟团队/流转/_queue")
  items = qm._resident_todo_items("pm", q, root, dry_run=True)
  names = sorted(p.name for p in items)
  print("pm_items=", names)
  # PM-1822 订正：原断言「test-review 卡一律须有排除」会误杀非结案评审卡（§十三 仅排除 close 阶段卡）
  for p in items:
      st = qm._card_meta(p).get("state") or p.parent.name
      assert qm._card_exclusion(root, st, p) is None, f"已排除项仍计入: {p.name} / {st}"
      assert qm._hold_kind(root, qm._card_tid(p)) != "user_pause", f"user_pause 未排除: {p.name}"
  for _p in (root / "orchestrator/v1/tasks/pm-review").glob("*.json"):
      if qm._hold_kind(root, qm._card_tid(_p)) == "await_sign":
          assert _p in items, f"pm-review+await_sign 被误排除: {_p.name}"
  for _p in (root / "虚拟团队/流转/_queue/pm_inbox").glob("*.md"):
      assert _p in items, f"pm_inbox 摘要被漏收: {_p.name}"
  print("A6_OK")
  PY
  ```
- **不变项**：§三-A 其余五条（A1–A5）、§十一 十个固定测试名、§十三 判据一字不改；A6 零写入要求照旧阻塞。
- **登记**：粗评件 §八.4；台账回合 PM-1822。
