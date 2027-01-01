# 交付：DS-DEV-747 · 常驻投递可行动性（attempt 4 返工：§十三 判据更正 + 固定测试名）

> 单号 DS-DEV-747（系统线）｜承接角色：开发（dev）｜attempt 4（PM-1820 粗评 FAIL 返工）
> 派单件：`虚拟团队/流转/派单-DS-DEV-747-常驻投递可行动性-开发.md`（§十一 / §十二 / §十三 / §十四）
> 解释器：`.venv/bin/python` Python 3.14.10
> patch：`patch-DS-DEV-747-actionable-delivery.patch`（改动仅 2 文件：`scripts/queue_monitor.py`、`orchestrator/v1/tests/test_resident_actionable_delivery.py`）
> 基线：`18533f9a`

## 一、返工修复对照（PM-1820 §十四 逐条）

| §十四 条目 | attempt 4 处置 | 证据 |
|---|---|---|
| 1. 先重读 §十三，attempt 3 仍按「任意 hold 即排除」 | 排除判据整体替换：删除 `_has_hold`（任意 type 即排除），新增 `_card_exclusion(repo_root, stage, card)`，只按 §十三 两条排除：① hold 类型 `user_pause`（任意卡）；② `test-review` 且处 close 阶段（`pm_step=close` 或 history 末事件 `pm_close_gate_manual`）。`pm-review` 的 accept/review/r11 卡即使带 `await_sign` 也纳入；`pm_inbox` 顶层摘要恒纳入 | E5、E6b |
| 2. A6 判据与 §十三 冲突不得改反 | 不把 §十三 写反迁就旧 A6 断言；A6 的真实意图（只读、零副作用）另立检查 E6b。旧的「零卡可投」字面断言保留为 E6（rc=1），冲突与待裁见 §三 | E6、E6b |
| 3. 同步改写 A1/A2/R1 断言为新语义 | A1 断言三态（close 阶段 test-review 排除 / pm-review accept 与非 close test-review 纳入 / pm_inbox 摘要纳入）；新增 `test_t_a7_hold_scope` 四组范围断言；`test_r1_user_pause_excluded` 参数化（`await_done`、`drift` 仍纳入，`user_pause` 排除） | E1、E5、E6 |
| 4. 固定测试名齐备（§十一 + §十三 追加，共 10） | 逐条 `-k` 定位并全部 rc=0；文件总行数 256（新增文件），用例 11 条 | E1–E6、E7 |
| 5. 不夹带越界改动 | patch 只含 2 文件（`256 0` + `84 5`），`git apply --check` rc=0 | E12 |

## 二、实现要点

### 1. `scripts/queue_monitor.py`（+84 / −5）

- 新增 `_HOLD_DIR_REL = Path("orchestrator/v1/state/hold")`、`_card_meta()`（json 读，坏文件返回 `{}`）、`_card_tid()`（`task_id`/`tid`/stem）、`_hold_kind()`（正则 `类型\s*[:：]\s*([A-Za-z_]+)`；文件存在但无类型返回 `unknown`）。
- 新增 `_card_exclusion(repo_root, stage, card) -> str | None`：返回 `"user_pause"` / `"close_review"` / `None`，是唯一排除判据入口。
- `_resident_todo_items(role, q, repo_root, *, dry_run=False) -> list[Path]`：扫描顺序 `pm_inbox/*.md` → `pm-review/*.json` → `test-review/*.json` → `inbox/<role>/*.md`；被排除的计入 `held` 并（非 dry_run）写 `resident_wake_gate`（带 `stage`、`drop_reason`）；全部被排除时写 `resident_wake_nothing`。
- `run_round` poll 分支：`skipped_duplicate`（同票单例在跑）时只写 `poll_claimed_busy`，**不写** `poll|<tid>` ledger、**不写** wake gate；下一轮仍可继续尝试投递。

### 2. `orchestrator/v1/tests/test_resident_actionable_delivery.py`（新增 256 行，11 用例）

固定名 10 条（§十一 + §十三）：`test_t_a1_hold_cards_excluded`、`test_t_a2_mixed_scan_only_actionable`、`test_t_a2_empty_scan_no_wake`、`test_t_a3_busy_no_ledger`、`test_t_a4_busy_events`、`test_t_a5_regression_all_green`（meta 守卫）、`test_t_a7_hold_scope`、`test_r1_user_pause_excluded`、`test_r2_tid_exact_match`、`test_r3_no_hold_dir_ok`；另有 1 条辅助参数化计实用例，合计 11 passed。

## 三、A6 判据冲突说明（需 PM/复核裁定）

派单 §三-A 的 A6 原文断言为「`pm_items == []` 或全部不含 `DS-DE-300` / `DS-QA-38` 子串」，其本意是「A6 场景下应无可投递卡＝扫描不产生副作用」。在 §十三 更正后的判据下该断言不可能成立，且第二条子串条件本身有误：

1. 生产实测（E6）：`pm_items = ['DS-QA-389.json', 'SL-DEV-070.json']`。`DS-QA-389` 是 `pm-review` 的 R11 复核卡（本单自身的独立复核卡），按 §十三 必须纳入；`SL-DEV-070` 是 `test-review` 卡且未处 close 阶段，同样应纳入。
2. 子串 `"DS-QA-38"` 会误命中 `DS-QA-389` 这一**应当纳入**的卡，即该断言把 §十三 判据写反（正是 §十四-1 禁止的写法）。

处置（按 §十四-3「§十三 为准」）：不修改 §十三 实现去迁就旧断言；A6 的真实意图改为「只读、零副作用」验证——E6b 在同一生产仓库、`dry_run=True` 下断言 `DS-QA-389.json` 在列且 ledger 前后字节完全一致（rc=0）。E6 保留 rc=1 原样输出以留痕，不删证。

**待裁**：A6 断言文本是否由 PM 在派单 §三-A 同步更正为 §十三 口径（建议改为「pm_items 恰为 §十三 应纳入集合」+「ledger/唤醒状态零变化」）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | Python 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E0_interpreter.txt | 1798802500 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
| E1 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k t_a1_hold_cards_excluded` | 1 passed；rc=0（close 阶段 test-review 排除、pm-review accept 纳入、pm_inbox 摘要纳入） | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E_t_a1_hold_cards_excluded.txt | 1798802501 | 118 | ce855cc21648525788785f9c24b86201 |
| E2 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k "t_a2_mixed or t_a2_empty"` | 2 passed；rc=0（混合样本仅投摘要；空扫无唤醒、写 resident_wake_nothing） | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E_t_a2_mixed_or_t_a2_empty.txt | 1798802502 | 117 | 36b650891a8d6f6b45f550ae453deef6 |
| E3 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k t_a3_busy_no_ledger` | 1 passed；rc=0（busy 轮不写 poll ledger，下一轮仍投递） | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E_t_a3_busy_no_ledger.txt | 1798802502 | 118 | 9c358d3c19ca3577504dbc54bfb3e741 |
| E4 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k t_a4_busy_events` | 1 passed；rc=0（busy 写 poll_claimed_busy/resident_wake_busy，不建唤醒闸门） | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E_t_a4_busy_events.txt | 1798802503 | 118 | 651c078666070fe954ac2056b52bb86a |
| E5 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k t_a7_hold_scope` | 1 passed；rc=0（pm-review accept/r11 带 await_sign 仍纳入；test-review close 排除；test-review 非 close 纳入；user_pause 排除） | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E_t_a7_hold_scope.txt | 1798802504 | 118 | fe13139bedcffb83ccf27a8bf4cc2d39 |
| E6 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q -k "test_r1_user_pause_excluded or test_r2_tid_exact_match or test_r3_no_hold_dir_ok"` | 4 passed；rc=0（await_done/drift 不排除；hold 按 task_id 精确匹配；无 hold 目录全开） | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E_test_r1_user_pause_excluded_or_test_r2_tid_exact_match_or_test_r3_no_hold_dir_ok.txt | 1798802505 | 117 | 29550c71183c761f6e6b0d96a5c8bb39 |
| E7 | `.venv/bin/python -m pytest orchestrator/v1/tests/test_resident_actionable_delivery.py -q` | 11 passed；rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E5_pytest.txt | 1798802506 | 104 | e8d9f71c154d8705696cc440b1c0917b |
| E8 | `.venv/bin/python -c`（A6 字面断言，生产仓库 dry_run=True） | pm_items= ['DS-QA-389.json', 'SL-DEV-070.json']；AssertionError（旧 A6 判据与 §十三 冲突，见 §三）；rc=1 | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E6_A6_prod.txt | 1798802801 | 971 | 5ab0ea5153c3d1988a24d4411d566083 |
| E9 | `.venv/bin/python -c`（§十三 口径 + 零写入，生产仓库 dry_run=True） | pm_items= ['DS-QA-389.json', 'SL-DEV-070.json']；assert_pm_review_accept_included=ok；assert_dry_run_zero_ledger_write=ok；rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E6b_A6_scope_prod.txt | 1798802804 | 216 | 8e400d37c37c669f1c5a31d3fe999a9e |
| E10 | `.venv/bin/python -m pytest orchestrator/v1/tests -q` | 3 failed, 67 passed；rc=1（失败 3 条与基线逐一复现一致，见 E11） | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E7_regression.txt | 1798802509 | 2788 | 4b8c9da450c38dda71c4a92c59c0a782 |
| E11 | `.venv/bin/python -m pytest`（基线 18533f9a 归档目录，3 条失败用例） | 3 failed, 23 deselected；rc=1（test_config_defaults_from_repo_yaml、test_run_round_parallel_two_spawned、test_c3_live_claim_blocks_second_wakeup 基线同样失败＝预存，非本单引入） | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E9_baseline_preexisting.txt | 1798802778 | 648 | 5d124094b0dd1ae23ce2432934636a77 |
| E12 | `git apply --check`（clean archive 18533f9a + patch） | apply_check_rc=0；256 0 orchestrator/v1/tests/test_resident_actionable_delivery.py；84 5 scripts/queue_monitor.py；rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-747.4/_evidence/E8_patch_apply_check.txt | 1798802518 | 117 | 4566f9059bbffd3e06bc7991a7582ef2 |

## 四、三必答

- **数据口径声明**：本单不读行情/交易数据，无数据口径变更；不涉及复权、因子、分红送转等任何口径。测试与证据均用 `tmp_path` 夹具仓库（`_mk_resident_repo`），生产仓库调用只走 `dry_run=True`，不写 ledger / 不写 wake gate / 不建票。
- **指标来源声明**：本单无收益/胜率/回撤类指标。所有数字来自本机实测：pytest 结果（E1–E7、E10、E11）、`git apply --check` 输出（E12）、证据文件 `os.stat` 的 mtime/size 与 `hashlib.md5` 摘要。
- **未成交·未执行记录声明**：无「未成交/未执行」概念（非交易单）。未执行项均如实标注：① A6 字面断言未通过（rc=1），原因见 §三，已按 §十三 另立 E6b 验证；② 全量回归 3 条失败为基线预存（E11 复现），本单未修（越界）；③ 未跑 screen/回测/入库，故未用 `task_singleton.py`（无长任务）。

## 五、变更清单与影响面

| 文件 | 变更 | 影响面 |
|---|---|---|
| `scripts/queue_monitor.py` | +84 / −5：hold 判据收敛为 §十三；busy 轮不写 ledger/wake gate；新增 `resident_wake_gate`/`resident_wake_nothing` 事件 | 常驻投递轮（`run_round` → `resident_trigger_round`）；事件名新增，不删旧事件 |
| `orchestrator/v1/tests/test_resident_actionable_delivery.py` | 新增 256 行 / 11 用例（10 固定名 + 参数化） | 仅测试，无生产影响 |

回滚方式：`git checkout -- scripts/queue_monitor.py` 并删除测试文件；patch 可直接 `git apply -R`。

## 六、未决/请求裁定

1. A6 断言文本更正（§三），需 PM 同步派单 §三-A 或确认以 E6b 为准。
2. 基线 3 条预存失败（`test_config_defaults_from_repo_yaml`、`test_run_round_parallel_two_spawned`、`test_c3_live_claim_blocks_second_wakeup`）不在本单范围，建议 PM 另开单。
