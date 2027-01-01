# 粗评：DS-QA-390 · R11 独立复核 DS-DEV-747（#787）常驻投递可行动性 attempt 4 · PM

> 粗评回合：PM-1825（2027-01-01 21:1x CST）｜粗评人：PM（系统线）｜被粗评：DS-QA-390（索引 #788，R11 复核报告）
> 被复核单：DS-DEV-747（#787）attempt 4（交付 `93ca499a…`/11,492 B、patch `a288c54a…`/16,404 B、卡 `test`）
> 报告：`虚拟团队/流转/_queue/outbox/DS-QA-390.1/复核报告-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md`（17,716 B / mtime 1798808240 / MD5 `e1bea5ff022a42c17a5729fb028ed708`；流转根副本同 MD5）
> **结论：PASS_WITH_CAVEAT**（阻塞项 0；实质功能/口径/数字全部亲核通过；形式/描述类 caveat 2 条按 05 §十五.2/§十五.3 就地登记，不返工）

## 一、五步位置

| 步骤 | 状态 | 依据 |
|---|---|---|
| ① 受理 | 已做（本回合 sign accept） | 报告取件齐全：ticket `outbox/DS-QA-390.1` 20:58 accepted（manifest 1 件报告 size/MD5 复算一致）；报告首行/角色/单号/索引/派单回合/正式 Evidence Matrix（7 列）/三必答字面在位 |
| ② 粗评 | 本文件 | 双视角（流程/交付面 + 产品面）亲跑，见 §三/§四 |
| ③ 派复核 | 已完成 | 本单即 R11：DS-QA-390 由 QA 独立复核 DS-DEV-747 attempt 4，报告结论 PASS（C1–C10、R1–R3 全过） |
| ④ 打回 | 未触发 | R11 PASS；无阻塞判据失败 |
| ⑤ 结案评审 | 待做（本回合 sign r11 + sign close） | 结论放行后按 05 §十五.10 由系统线 PM 签字结案 |

## 二、取件与形式

- 票盘：`queue_ticket.py status` 显示 `outbox/DS-QA-390.1` 已 seal（DONE_DS-QA-390.md 251 B / `5d73be87…`）；`claimed/qa` 已清空（21:00）。
- 报告与流转根副本 MD5 一致；报告 `## Evidence Matrix` 7 行（解释器 + E1–E7）列数 7，解释器 `3.14.10`；报告 §四 独立性与只读声明、三必答三字段字面齐全。
- 被复核交付件：`outbox/DS-DEV-747.4` delivery/patch/DONE + `.accepted_manifest.json`；patch 仅 `scripts/queue_monitor.py` + 新增 `orchestrator/v1/tests/test_resident_actionable_delivery.py`。

## 三、PM 亲跑证据（不采信报告自述；全部为本会话实跑，证据目录 `虚拟团队/流转/_evidence/PM-1825-DS-QA-390-粗评亲跑/`）

- **E1 `E1_fingerprints_scope.txt`**：交付 11,492 B/1798802828/`93ca499a…`；patch 16,404 B/1798802516/`a288c54a…`；DONE 251 B/`5d73be87…`；报告 17,716 B/1798808240/`e1bea5ff…`；worktree 两文件 127,798 B/`2ed1cd77…`、10,511 B/`d139ba39…`；`grep '^diff --git'` 仅 2 文件。全部与派单 §二、交付件、报告一致。
- **E2 `E2_apply_check.txt`**：`git archive 18533f9a` 全新基线 `git apply --check` rc=0、apply rc=0；patch 后两文件 MD5 `2ed1cd77…`/`d139ba39…` 与 worktree/交付登记一致（即「干净基线可打 + 落地哈希一致」双证）。
- **E3 `E3_fixed_tests.txt`**：§十一固定测试名逐个 `-k` 实跑（A1/A2×2/A3/A4/A5/R1/R2/R3，另 A7=hold 口径）rc=0；全文件 `11 passed`、0 failed（0.15s）。
- **E4 `E4_A5_regression.txt`**：A5 四文件回归——patched worktree `3 failed, 67 passed`；基线 `18533f9a` `3 failed, 56 passed`；两侧失败 ID 完全相同（`test_sys11_parallel_dispatch.py::test_config_defaults_from_repo_yaml`、`test_run_round_parallel_two_spawned`、`test_codebuddy_wakeup_hardening.py::C3SingleFlight::test_c3_live_claim_blocks_second_wakeup`），无新增失败。
- **E5 `E5_A6_section15.txt`**：按 §十五 改写后的 A6 命令，以 **生产 ROOT + patch 后 `queue_monitor.py`**、`dry_run=True` 复跑：`pm_items=['pm-review/DS-QA-390.json']`、`A6_SECTION15_OK`、前后 `orchestrator/v1/state/`+`虚拟团队/流转/_queue/` 3,165 文件指纹（size/mtime/sha256）**零差异**、`ZERO_WRITE_OK`；另在**主仓工作区**（含 747 实现）同样 `pm_items=['pm-review/DS-QA-390.json']`、`A6_MAIN_OK`（见 E7）。
- **E6 `E6_matrix_recompute.txt`**：报告矩阵 8 行（解释器 + E1–E7）逐行 size/mtime/MD5 复算 **8/8 OK**；被复核交付件矩阵 13 行（解释器 + E1–E12）逐行复算 **13/13 OK**。
- **E7 `E7_main_code_verify.txt`**：主仓工作区 `test_resident_actionable_delivery.py` `11 passed`；A6 主仓复跑 `A6_MAIN_OK`（证明落地实现而非仅 patch 文件可用）。

## 四、逐判据复核（C1–C10 / R1–R3）

| 判据 | 报告结论 | PM 亲核 | 判定 |
|---|---|---|---|
| C1 取件指纹 | PASS | E1 全部复算一致（交付/patch/DONE/报告/两文件/manifest） | PASS |
| C2 patch 仅 2 文件、干净基线可打 | PASS | E1 scope + E2 rc=0 + 落地哈希一致 | PASS |
| C3 §十三 卡排除口径 | PASS | 代码 `_card_exclusion` 两排除与 §十三 一致；E3/A6 实跑覆盖 | PASS |
| C4 dry_run 语义 | PASS | E5/E7 `dry_run=True` 前后指纹零差异 | PASS |
| C5 busy 不写同票 ledger | PASS | E3 `test_t_a3_busy_no_ledger` rc=0；代码 busy 路径无 ledger 写 | PASS |
| C6 固定测试名/全文件 | PASS | E3 固定名逐个 rc=0 + 11 passed | PASS |
| C7 A5 回归无新增失败 | PASS | E4 两侧同 3 既有失败 | PASS |
| C8 A6 §十五 + dry_run | PASS | E5/E7：断言全过、零写入；`pm_items` 时点差异属卡态推进（见 caveat 2） | PASS |
| C9 范围/越权 | PASS | E1 scope；报告声明只读；主仓无 QA 代码改动 | PASS |
| C10 证据一致性与独立性 | PASS（描述计数有误） | E6：实际矩阵复算 13/13 + 8/8 OK；报告所写「15 行（解释器 + E1–E14）」与交付矩阵实际「13 行（解释器 + E1–E12）」不符（见 caveat 1） | PASS_WITH_CAVEAT |
| R1 独立性 | PASS | QA 独立 worktree/沙箱，报告 §四；PM 侧主仓 HEAD 与基线一致 | PASS |
| R2 零写入生产库 | PASS | E5 前后指纹零差异；报告三必答；无 SQL/写库调用 | PASS |
| R3 结论可追溯 | PASS | E1–E7 证据与矩阵逐行可复算 | PASS |

## 五、产品面粗评

- **功能完整性**：hold 卡（await_sign/user_pause）不再进 PM 待办；poll busy（skipped_duplicate）不写同票 ledger；`_oneshot_inflight_blocks`/`_card_exclusion`/`pm_inbox` 组合口径正确；CLI 参数、票面七要素、`adapters/codebuddy_resident.py`、`queue_ticket.py` 均未改（E1 scope）。
- **易用性/可用性**：PM 不再被已签字/已暂停卡反复空唤醒（背景：16:44/17:16/17:29 每指纹冷却 1800s 重复至 `max_wakes=3`）；事件名沿用，排障口径不变。
- **产品价值**：直接削减常驻 PM 会话 token 空转与重复唤醒噪声，属系统线基础设施可用性修复；A5 无回归、A6 生产路径零写入，可安全上线。
- **回退**：patch 仅 2 文件，回退面明确；无数据结构/协议变更。

## 六、Caveats（非阻塞，按 05 §十五.2/§十五.3 就地登记，不返工）

1. **C10 描述计数错误（描述类，实质无误）**：报告 C10 写「交付件 `## Evidence Matrix` 15 行（解释器 + E1–E14）」，实测被复核交付件矩阵为 **13 行（解释器 + E1–E12）**；PM 对实际 13 行逐行复算 size/mtime/MD5 **13/13 OK**，结论不受影响。按形式件描述错误处理，不改 sealed 报告，结案评述登记本 caveat。
2. **C8 `pm_items=[]` 为 20:42 时点快照（非缺陷）**：QA 复核时 DS-QA-390 卡仍在 `check`，`pm_items=[]`；PM 受理后卡进入 `pm-review`，21:0x 复跑 `pm_items=['pm-review/DS-QA-390.json']`，符合 §十三「pm-review accept/review/r11 计入」的更正口径；A6_SECTION15_OK 与零写入仍成立。
3. 报告 §2.6/§2.8 引用的证据文件名与实际目录文件名存在缩写差异（如 `E5-main-fingerprint-after.txt` vs 实际 `E5_A6_section15.txt`）；证据实体、矩阵产物路径与复算全部一致，属描述文字，不影响结论。

## 七、结案评审结论

**PASS_WITH_CAVEAT**：DS-QA-390 五步齐全（受理/粗评/R11 报告/无打回/结案评审），R11 结论 PASS 成立；DS-DEV-747 attempt 4 功能/测试/证据/回归全部亲核通过，可按 05 §十五.10 由系统线 PM 签结案，同时签 DS-QA-390 结案。Caveat 1–3 已登记，不触发返工。

*PM 粗评 · 2027-01-01 21:1x · PM-1825 · DS-QA-390*