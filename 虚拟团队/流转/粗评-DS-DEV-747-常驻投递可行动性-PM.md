# 粗评：DS-DEV-747 · 常驻投递可行动性 · attempt 2

> **单号** DS-DEV-747（#787，系统线）｜**粗评回合** PM-1818（2027-01-01）｜**角色** PM（系统线）
> **复核对象**：outbox `DS-DEV-747.2`（交付件 6,968 B / MD5 `f2ae5acc1edfa4fea3969e61aacdd608`；patch `patch-DS-DEV-747-resident-actionable-delivery.patch` 12,541 B / `3e7b9fba51440e95861da2aa63553997`；DONE；证据件 E0/E4/E5/E6/E_t_a1…；2027-01-01T18:45 accepted）
> **粗评结论**：**打回（FAIL · 阻塞 A1/A2/A4 验收命令不可执行 + A2/A4/R1–R3 覆盖缺口）**

## 一、受理检查（形式件已过，`sign accept`）

交付件首行/三必答在位；`form_precheck.py --delivery --patch` 5/5 PASS；`interpreter_version_check.py` PASS（3.14.10）；`evidence_precheck.py --delivery --outbox-dir …DS-DEV-747.2 --tid DS-DEV-747 --role dev` rc=0（1 条引用路径提示，不阻断）。patch 反打基线 `7fd81606` 干净树正打 rc=0（隔离 worktree `.worktrees/DS-DEV-747-PM`），改动范围 `scripts/queue_monitor.py`（73+/9−）+ 新增 `orchestrator/v1/tests/test_resident_actionable_delivery.py`（169 行）。形式代改登记：**无**（未代改任何交付内容）。

## 二、PM 亲跑复核（不采信自述，验收命令逐条照抄派单 §三-A/§十一）

证据目录：`虚拟团队/流转/_evidence/PM-1818-DS-DEV-747-attempt2-亲跑/`

| 判据 | 命令（原文） | rc | 输出摘录（关键行） | 达标/不达标 |
|---|---|---|---|---|
| A1 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k t_a1_hold_cards_excluded` | **5** | `6 deselected in 0.05s`（0 用例收集，无 `t_a1_hold_cards_excluded`） | **不达标** |
| A2 | 同上 `-k "t_a2_mixed or t_a2_empty"` | **5** | `6 deselected in 0.07s`（无对应函数） | **不达标** |
| A3 | 同上 `-k t_a3_busy_no_ledger` | 0 | `1 passed, 5 deselected in 0.13s` | 达标 |
| A4 | 同上 `-k t_a4_busy_events` | **5** | `6 deselected in 0.05s`（无对应函数） | **不达标** |
| A5 | 同命令：新测试 + `test_resident_dispatch.py` + `test_sys11_parallel_dispatch.py` + `test_codebuddy_wakeup_hardening.py` `-q` | 1 | 新测试单跑 `6 passed`；合计 `3 failed, 62 passed`（失败三项与基线同） | 达标（带保留） |
| A6 | 交付件 §附 dry-run 脚本（`resident_trigger_round(q, Path("."), dry_run=True)` 取 pm items） | 0 | `pm_items= []`，生产零写入 | 达标 |

- **A5 保留**：3 项失败为 `test_sys11_parallel_dispatch.py::test_config_defaults_from_repo_yaml` / `::test_run_round_parallel_two_spawned` / `test_codebuddy_wakeup_hardening.py::C3SingleFlight::test_c3_live_claim_blocks_second_wakeup`。在**未打 patch 的基线 worktree** `.worktrees/DS-DEV-747-base`（`7fd81606`）复跑同三文件为 `3 failed, 56 passed`，失败集完全相同 → 属既有基线失败，非本 patch 引入（E2/E4）。但 A5 字面「全过」未达，需在返工单说明基线失败口径，不得以「全过」计。
- **§十一 固定命名比对（E0）**：派单 §十一 固定 9 个函数名；交付测试 6 个函数中仅 `test_t_a3_busy_no_ledger` 1 个一致。缺 `test_t_a1_hold_cards_excluded`、`test_t_a2_mixed_scan_only_actionable`、`test_t_a2_empty_scan_no_wake`、`test_t_a4_busy_events`、`test_t_a5_regression_all_green`、`test_r1_user_pause_excluded`、`test_r2_tid_exact_match`、`test_r3_no_hold_dir_ok`；交付另自拟 `test_t_a1_hold_filters_card_nonempty` / `test_t_a2_hold_filters_all_empty` / `test_t_a4_allow_writes_ledger` / `test_t_a5_content_readiness_tail` / `test_t_a6_hold_does_not_filter_pm_inbox`。三条阻塞验收命令因函数名不匹配机械失败（rc=5），按派单 §四「阻塞不达 = 打回」。

## 三、实质覆盖缺口（不采信交付件自述映射）

1. **A2 未证**：交付 `test_t_a2_hold_filters_all_empty` 仅覆盖「2 张纯 hold 卡 → items 空 + held=2 + 无 resident_wake_sent」，未覆盖派单 A2 要求的「2 等签字卡 + 1 `pm_inbox` 摘要混合样本 → 仅摘要」；也未调用 `resident_trigger_round(dry_run=True)` 断言不产生唤醒、未断言 `resident_wake_nothing` 落账。
2. **A4 未证**：交付测试全文无 `poll_claimed_busy` / `resident_wake_busy` / `record_wake_gate` 断言（仅测 allow 路径写 ledger + busy 不写 `poll|` ledger），未证「busy 事件留痕保留」与「busy 不 record_wake_gate（不消耗 max_wakes）」。
3. **R1–R3 三反例无测试**：交付测试仅用 `await_sign` 一种 hold 类型（`_mk_hold(kind="await_sign")`），无 `user_pause`（R1）、无 `task_id`/文件名精确匹配反例（R2，如 `DS-QA-38` vs `DS-QA-388`）、无 `state/hold` 缺失/空目录行为（R3）用例。
4. **超派单范围观测（返工同步澄清）**：`_resident_todo_items` 返回值由 `list[Path]` 改为 3 元组 `(items, held_sign, skipped_pm_inbox)`（派单未约定该签名，交付件未写「澄清记录」）；`_resident_todo_content` 新增「待办事件：受理」尾行（非派单 A1–A6 要求）。返工时须在交付件澄清记录给出依据或回退/去掉，不得以未裁定扩展混入。

## 四、证据与产物

- 亲跑证据：`_evidence/PM-1818-DS-DEV-747-attempt2-亲跑/`（E0-testnames、E1-A1-A4-commands、E2-A5-delivered、E3-A6-dryrun、E4-A5-baseline、E5-approved-mechanical）。
- 隔离 worktree：`.worktrees/DS-DEV-747-PM`（`7fd81606` + patch，apply rc=0）；对照 `.worktrees/DS-DEV-747-base`（`7fd81606` 未打 patch）。

## 五、裁定

**FAIL（打回开发重做，返工 attempt 3）**。返工项：① 按派单 §十一 9 个固定函数名重排/补齐测试使 A1/A2/A4 验收命令 rc=0；② 补 A2 混合样本 + `resident_trigger_round(dry_run=True)` + `resident_wake_nothing` 断言；③ 补 A4 busy 事件留痕 + busy 不 `record_wake_gate` 断言；④ 补 R1/R2/R3 三反例测试（`user_pause`、精确 tid、无 hold 目录）；⑤ 交付件「澄清记录」说明函数签名变更与「待办事件：受理」尾行依据或回退；⑥ A5 中对既有 3 项基线失败给出口径说明。

## 六、判据更正登记（PM-1819 · 来源指针 `role_inbox/pm/747判据纠正-hold非不可行动-20270101.md`）

- **更正（阻塞级）**：原 A1/R1「hold 文件存在即不可行动」口径作废——实证 `DS-DEV-747` 在 `pm-review`（pm_step=accept）时 advance 生成 `await_sign` hold，被 `ticket_held_await_sign` 排除；新交付卡会被过滤（空唤醒变漏唤醒）。新判据：仅 `user_pause` hold 与 `test-review` 结案评审阶段（`pm_step=close` 或 history 末 `pm_close_gate_manual`）排除；`pm-review` accept/review/r11 的卡即使有 `await_sign` hold 也必须进待办。
- **落盘**：派单件追加 `§十三 判据更正`；新增阻塞判据 **A7** 命令 `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k test_t_a7_hold_scope`；§十一 固定函数名追加 `test_t_a7_hold_scope`（合计 10 名）。返工 attempt 3 须一并满足 A7；原 FAIL 结论不因更正改变（反而更严）。
## 七、attempt 3 复评（PM-1820 · 2027-01-01）→ **FAIL（打回 attempt 4）**

> **复核对象**：outbox `DS-DEV-747.3`（交付件 8,431 B / MD5 `427ca49584f8488ad19dcaad83425ea6`；patch `patch-DS-DEV-747-actionable-delivery.patch` 11,892 B / `65529c0d9ee7a5fdd6cee235003c2404`；DONE；证据 E0/E4/E5/E6/E7/E8/E9/E_A6/E_t_a1…/E_r1…；2027-01-01T19:09 accepted）
> **证据目录**：`虚拟团队/流转/_evidence/PM-1820-DS-DEV-747-attempt3-亲跑/`（E1-A1-A7-commands、E2-A5-A6、E3-prechecks）
> **隔离 worktree**：`.worktrees/DS-DEV-747-PM3`（基线 `434c6912` + patch，`git apply` rc=0）

### 7.1 受理检查（已过，`sign accept`）

`form_precheck.py` 5/5 PASS；`interpreter_version_check.py` PASS（3.14.10）；`evidence_precheck.py` rc=0（E7/E8 提示 rc=1：回归套件 3 例失败与干净 HEAD 基线一致，受理人核为既有基线失败不阻断）。

### 7.2 PM 亲跑表（照抄派单 §三-A + §十三）

| 判据 | 命令 | rc | 输出摘录 | 达标/不达标 |
|---|---|---|---|---|
| A1 | `-k t_a1_hold_cards_excluded` | 0 | `1 passed, 10 deselected` | 命令达标（语义按旧口径，见 7.3） |
| A2 | `-k "t_a2_mixed or t_a2_empty"` | 0 | `2 passed, 9 deselected` | 命令达标（语义按旧口径） |
| A3 | `-k t_a3_busy_no_ledger` | 0 | `1 passed, 10 deselected` | 达标 |
| A4 | `-k t_a4_busy_events` | 0 | `1 passed, 10 deselected` | 达标 |
| A7（§十三阻塞） | `-k test_t_a7_hold_scope` | **5** | `11 deselected in 0.04s`（0 用例收集） | **不达标** |
| 全文件 | `test_resident_actionable_delivery.py -q` | 0 | `11 passed` | 达标（缺 A7 用例） |
| A5 | 四文件回归 `-q` | 1 | `3 failed, 67 passed`（同基线 3 例既有失败） | 带保留 |
| A6 | dry-run 脚本 | 0 | `pm_items= []` | 达标 |

- **A7 阻塞不达**：交付测试仅 9 个函数名（§十一 9 名齐全），**缺 §十三 追加的 `test_t_a7_hold_scope`**（§十一 合计 10 名）。
- **A5 保留**：3 失败（`test_config_defaults_from_repo_yaml`、`test_run_round_parallel_two_spawned`、`test_c3_live_claim_blocks_second_wakeup`）与干净 HEAD 基线一致，非本 patch 引入；交付件已给口径说明。

### 7.3 实质判据违反 §十三（判据更正未落实）

- 交付 `scripts/queue_monitor.py` 的 `_has_hold` / `_resident_todo_items` 仍是**旧口径**：「hold 文件存在（任何 type）即不可行动」——`_resident_todo_items` docstring 明写「任何 type 即不可行动，pm-review/test-review 卡不进待办集」。
- 交付测试把旧口径写死：`test_t_a1_hold_cards_excluded` 断言 `pm-review` + `await_sign` hold 卡被排除；`test_t_a2_mixed_scan_only_actionable` 把 `await_sign` 卡当「挂起卡」排除；`test_r1_user_pause_excluded` 参数化断言 `user_pause/await_done/drift` 全排除。均与 §十三 新判据相反（`pm-review` accept/review/r11 的卡即使有 `await_sign` hold 也必须进待办；仅 `user_pause` hold 与 `test-review` 结案评审阶段 `pm_step=close`/history 末 `pm_close_gate_manual` 排除）。
- 生产后果：本单自身在 `pm-review`（accept）时 advance 生成的 `await_sign` hold 会被该实现过滤 → PM 永远收不到待办（空唤醒变漏唤醒），正是指针纠正要修的缺陷。
- **时序说明**：§十三（PM-1819）落盘于 19:05，attempt 3 交付于 19:08，交付件引用仅「§十一/§十二」——判断开发读取派单早于 §十三 追加；attempt 4 开工须重读派单 §十三 全文后再实现。

### 7.4 裁定

**FAIL（打回开发重做，返工 attempt 4）**。返工项：
1. 按 §十三 改写 `_resident_todo_items` 可行动性判据：仅 `user_pause` hold 与 `test-review` 结案评审阶段（`pm_step=close` 或 history 末 `pm_close_gate_manual`）排除；`pm-review` accept/review/r11 卡即使有 `await_sign` hold 也必须计入待办。
2. 新增固定函数 `test_t_a7_hold_scope`（§十一 合计 10 名），使 A7 命令 rc=0：覆盖 `pm-review` + `await_sign` hold 进待办、`test-review` + close 阶段排除、`user_pause` 排除。
3. 同步改写 A1/A2/R1 测试为 §十三 新语义（A1 只验 test-review 结案评审等签字卡排除 + 无 hold pm-review 卡/pm_inbox 摘要计入；R1 仅 `user_pause` 排除，非 user_pause hold 不得单独排除可行动闸门卡）。
4. 保持 attempt 3 已修好的部分（9 固定名、A2/A4/R1–R3 实质断言、签名恢复 list、A5 基线口径说明）。

---

## 八、attempt 4 复评（PM-1822 · 2027-01-01）→ **PASS（派 R11）**

> 复评对象：`outbox/DS-DEV-747.4`（19:28 accepted）｜交付件 `交付-DS-DEV-747-常驻投递可行动性-开发.md` 11,492 B / `93ca499a86b7973302ebc483de679cca`；patch `patch-DS-DEV-747-actionable-delivery.patch` 16,404 B / `a288c54abc9a31af7ec9280896d67971`；解释器 3.14.10。
> PM 自建隔离 worktree（`18533f9a` + attempt4 patch）亲跑，不采信开发自述。

### 1. 受理（通过）

- `form_precheck.py` 5/5 PASS；`interpreter_version_check.py` PASS（3.14.10）；`evidence_precheck.py` rc=0（3 条 rc≠0 提示：E6 A6 字面命令、E7 回归、E9 基线，均已核口径，见下）。
- patch 仅 2 文件 `scripts/queue_monitor.py`（+84/−5）、`orchestrator/v1/tests/test_resident_actionable_delivery.py`（新增 256 行），与 §一 接口契约一致；`git apply --check` 于 `18533f9a` rc=0，正打后两文件与交付 MD5 一致。

### 2. PM 亲跑（§十四 四条逐项）

| 项 | 命令 | rc | 结果 | 判定 |
|---|---|---|---|---|
| A1 | `-k test_t_a1_hold_cards_excluded` | 0 | `1 passed` | 达标（§十三 新语义） |
| A2 | `-k test_t_a2_mixed_scan_only_actionable` | 0 | `1 passed` | 达标（§十三 新语义） |
| A2' | `-k test_t_a2_empty_scan_no_wake` | 0 | `1 passed` | 达标 |
| A3 | `-k test_t_a3_busy_no_ledger` | 0 | `1 passed` | 达标 |
| A4 | `-k test_t_a4_busy_events` | 0 | `1 passed` | 达标 |
| A7 | `-k test_t_a7_hold_scope` | **0** | `1 passed` | **达标**（attempt 3 为 rc=5 缺用例） |
| R1 | `-k test_r1_user_pause_excluded` | 0 | `1 passed` | 达标 |
| R2 | `-k test_r2_tid_exact_match` | 0 | `1 passed` | 达标 |
| R3 | `-k test_r3_no_hold_dir_ok` | 0 | `1 passed` | 达标 |
| 全文件 | `test_resident_actionable_delivery.py -q` | 0 | `11 passed` | 达标（固定名 10 个，R1 参数化 2 例） |
| A5 | 四文件回归 `-q` | 1 | `3 failed, 67 passed` | 与基线 `18533f9a` 同 3 例既有失败（基线 `3 failed, 49 passed`）→ 非本单引入，带保留 |
| A6 | 字面断言脚本 | **1** | 见下 §3 判据裁定 | 断言口径过时，非实现缺陷 |

### 3. 实现核对（读 patch 源码）

- `_card_exclusion(repo_root, stage, card)` 与 §十三 逐字一致：① `user_pause` hold 任意卡排除；② `test-review` 且（`pm_step=close` 或 history 末事件 `pm_close_gate_manual`）排除；其余（含 `pm-review` accept/review/r11 + `await_sign`）计入。
- 新增 `test_t_a7_hold_scope` 覆盖四条：pm-review+await_sign 保留、test-review close 排除、test-review 非 close 保留、user_pause 排除；A1/A2/R1 测试已改写为 §十三 新语义（非旧「任意 hold 即排除」）。

### 4. A6 判据冲突裁定（→ 派单 §十五）

- E6 字面命令 rc=1 系断言文本仍写旧口径（「不得含 DS-DE-300 / DS-QA-38」），与 §十三「以本条为准」冲突；且该输出取自 19:21（当时 DS-QA-389 尚在 pm-review，按新口径本应计入）。**裁定：A6 的断言文本更正为 §十三 口径，零写入意图保留**（已登记派单 §十五）。生产实测（PM 只读复跑，`dry_run=True`）：`pm_items = ['DS-DEV-747.json', 'SL-DEV-070.json']`；DS-QA-389 / DS-QA-388 / DS-DEV-746 三卡因 `pm_close_gate_manual` 已正确排除；扫描前后 `orchestrator/v1/state` 与 `_queue` 文件指纹零变化。

### 5. 非阻塞观察（不阻断，转跨线跟进）

1. **SL-DEV-070 仍会被计入 PM 待办**：该卡在 `test-review` 且 hold=`await_sign`（守门人线 SL-499 置待签），但卡片 `pm_step=None`、history 末事件为 `sync_from_index[复核通过]`（非 `pm_close_gate_manual`），故不命中 §十三 排除判据。属守门人线卡面标记与 §十三 判据的错位，非本单实现缺陷 → 记跨线提报，建议守门人线补 close 标记或由后续小单补判据。
2. A5 回归 3 例既有失败（`test_sys11_parallel_dispatch` 2 例、`test_codebuddy_wakeup_hardening` 1 例）在基线 `18533f9a` 同样失败，与本单无关。

### 6. 结论

**PASS（阻塞 0）**：§十四 四条返工全部落实，A1–A5、A7、R1–R3 亲跑达标，A6 按 §十五 裁定口径；非阻塞观察 2 条已登记。→ 派 R11 独立复核（DS-QA-390 / #788）。
