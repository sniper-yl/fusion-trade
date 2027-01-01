```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-747.4", ".worktrees/DS-DEV-747-R11", "虚拟团队/流转/"]
  parallel_ok: true
```

# 派单：DS-QA-390 · R11 独立复核 DS-DEV-747（#787）常驻投递可行动性 attempt 4（返工） · 测试质量

> **单号** DS-QA-390｜**索引** #788｜**派单回合** PM-1822（2027-01-01）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-747（#787，系统线）· attempt 4 交付（outbox `DS-DEV-747.4`；PM 受理+粗评 PASS PM-1822，`粗评-DS-DEV-747-常驻投递可行动性-PM.md` §八）
> **返工依据**：PM-1818 粗评 FAIL（attempt 3）→ PM-1819 §十三 判据更正 → PM-1820 粗评 FAIL（attempt 3 未落实 §十三）→ 返工 attempt 4
> **来源**：派单 `派单-DS-DEV-747-常驻投递可行动性-开发.md` §一 接口契约、§三 验收门槛（A1–A6 + R1–R3）、§十一 测试函数固定命名、§十三 判据更正、§十四 返工指令、§十五 A6 断言口径更正
>
> **提示词（五要素）**：你是谁=FusionTrader 测试质量（R11 独立复核，只读）；做什么=对 DS-DEV-747 attempt 4 做独立复核，逐条复跑 A1–A7 与 R1–R3 验收命令并出 PASS/PASS_WITH_CAVEAT/FAIL 结论；验收=§三 交付口径 + 证据可复算；边界=只读，不改现役源码/交付件/生产 `_queue` 与 `orchestrator/v1/state`；期限=本回合内交付。
> **派单状态**：DS-QA-390 ｜ 承接：测试质量 ｜ 提示词已附

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #787 + board | 受理通过 + 粗评 PASS（PM-1822）→ r11 派发 → test（等 QA 报告） | PM 2027-01-01 |
| 独立 worktree | `git -C .worktrees/DS-DEV-747-R11 status --short` | patch 已应用（`scripts/queue_monitor.py` M、`orchestrator/v1/tests/test_resident_actionable_delivery.py` 新增） | PM 2027-01-01 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | PM 2027-01-01 |
| 白名单 | `grep DS-DEV-747 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-01 |
| G-4 取件指纹 | `fingerprint_check.py verify-dispatch --tid DS-QA-390` | 见 §二（实算，5 行） | PM 2027-01-01 |

## §一 复核范围

对 outbox `DS-DEV-747.4`（交付件/patch/DONE/13 证据件）与 worktree `.worktrees/DS-DEV-747-R11`（基线 `18533f9a` + attempt 4 patch）**独立重跑**，不采信开发/PM 自述：

- **C1** 取件指纹一致（交付件 / patch / DONE / worktree 两文件 MD5 与 §二 实算一致）。
- **C2** patch 仅 2 文件（`scripts/queue_monitor.py`、`orchestrator/v1/tests/test_resident_actionable_delivery.py`），在干净基线 `18533f9a` 上 `git apply --check` rc=0。
- **C3** `_card_exclusion` 实现与 §十三 判据逐字一致：① `user_pause` hold 任意卡排除；② `test-review` 且（`pm_step=close` 或 history 末事件 `pm_close_gate_manual`）排除；其余含 `pm-review` accept/review/r11 + `await_sign` 计入。
- **C4** A1/A2 语义为 §十三 新口径（非旧「任意 hold 即排除」）：`pm-review` + `await_sign` 必须计入；`test-review` close 排除；`pm_inbox` 摘要计入。
- **C5** A3/A4：busy（`ok=True` + `skipped_duplicate=True`）不写 poll 冷却 ledger，事件 `resident_wake_busy` 落盘。
- **C6** §十一 固定测试名合计 10 个在位（9 名 + `test_t_a7_hold_scope`），逐个 `-k` rc=0；全文件 `pytest -q` 通过。
- **C7** A5 四文件回归：失败集与基线 `18533f9a` 相同（既有 3 例），无新增失败。
- **C8** A6 按 §十五 更正后口径：`pm-review` 卡与摘要计入、`test-review` close 卡排除；`dry_run=True` 下 `orchestrator/v1/state/` 与 `_queue/` 文件指纹零变化。
- **C9** R1–R3 反例：R1 `user_pause` 排除（非 `user_pause` hold 不单独排除）；R2 tid 精确匹配；R3 `state/hold` 缺失/空目录行为等价无 hold。
- **C10** 证据一致性与独立性：交付件 `## Evidence Matrix` 各项与磁盘实物复算一致；解释器行 3.14.10；三必答在位；结论可识别 PASS/FAIL/BLOCK。

**反例门槛（逐条独立复核）**：R1 非 user_pause hold 不得单独排除可行动闸门卡；R2 同前缀不同 tid 不误匹配；R3 无 hold 目录不抛异常、不清空待办。

## §二 取件指纹（G-4，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/_queue/outbox/DS-DEV-747.4/交付-DS-DEV-747-常驻投递可行动性-开发.md` | 11492 | 1798802828 | `93ca499a86b7973302ebc483de679cca` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-747.4/patch-DS-DEV-747-actionable-delivery.patch` | 16404 | 1798802516 | `a288c54abc9a31af7ec9280896d67971` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-747.4/DONE_DS-DEV-747.md` | 251 | — | `5d73be870910195ca28434221982c118` |
| `.worktrees/DS-DEV-747-R11/scripts/queue_monitor.py` | 127798 | 1798804080 | `2ed1cd77e978fe13dcd569fa6e6fe57d` |
| `.worktrees/DS-DEV-747-R11/orchestrator/v1/tests/test_resident_actionable_delivery.py` | 10511 | 1798804080 | `d139ba394272ef8d0d931134c974bc12` |

## §三 交付与结论口径

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md`（首行 `# 复核报告：DS-QA-390`；`## Evidence Matrix` 七列含解释器 3.14.10；三必答；结论段可识别 PASS/FAIL/BLOCK）。
- 结论必须含：C1–C10 逐条结果、R1–R3 反例逐条结果、独立复跑证据（E 项命令 + 真实输出 + rc）、独立性声明；R11 遗留项（如有）逐条列明非阻塞/阻塞。纯只读：不写生产库、不改现役源码/工作区；结论按 `纲领/05 §四` 真实性硬规则。
- **特别复核点**：A6 已由 PM-1822 §十五 改写为 §十三 口径，QA 须按 §十五 命令复跑并报告 rc；另需报告生产实测 `pm_items` 中是否仍有 `SL-DEV-070.json`（策略线卡，非本单实现缺陷，PM 粗评 §八.5 已登记）。

## §四 结论分档

PASS / PASS_WITH_CAVEAT / FAIL；FAIL 触发 01 §三 R11 FAIL 回边（被复核单 `DS-DEV-747` 卡 `test → dev`，出返工票 `.5`）。

## §五 执行约束

- 🐍 一切 Python 用 `.venv/bin/python`（禁裸 `python`/`python3`）；禁改系统 Python。
- 禁 `git add .`/`-A`；QA 只交复核报告 + outbox `DS-QA-390.1`（`queue_ticket.py issue --tid DS-QA-390 --stage test --role qa --attempt 1 --pointer …`）。
- 只读复核：不改被复核源码/交付件/证据；不写生产 `_queue/`、`orchestrator/v1/state/`。
- 预算：150 万 token / 2 小时；超限停报派单人。

## §六 派单提示词（五要素）

1. **你是谁**：FusionTrader 测试质量（R11 独立复核，只读）。
2. **做什么**：独立复核 DS-DEV-747 attempt 4（outbox `DS-DEV-747.4` + `.worktrees/DS-DEV-747-R11`），逐条复跑 C1–C10、R1–R3 与 A1–A7 命令。
3. **验收**：§三 报告口径（结论可识别 + Evidence Matrix 七列 + 三必答 + 证据可复算）。
4. **边界**：只读；不写生产 `_queue`/`orchestrator/v1/state`；不改交付件与现役源码；不代签。
5. **期限**：本回合内交付复核报告与 outbox。

## §十 Git 结案提交锁定四字段

- **单号**：DS-QA-390（#788）
- **角色**：测试质量（QA）
- **交付物**：`复核报告-DS-QA-390-R11独立复核-DS-DEV-747-常驻投递可行动性-返工3-测试质量.md` + `outbox/DS-QA-390.1/`
- **归属**：DS 线 PM 入库；QA 不自行提交。
