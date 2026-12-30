```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["orchestrator/v1/v1bridge.py", "orchestrator/v1/sign_gate.py", "orchestrator/v1/orchestrator.py", "orchestrator/v1/tests/test_receipt_recovery.py", "orchestrator/v1/tests/test_conclusion_line.py", "orchestrator/v1/tests/test_r11_exempt_source.py"]
  parallel_ok: true
```

# 派单：DS-DEV-735 · 骨架三缺陷治本（回执滞留 / 结论行识别 / 免复核来源）· 开发

> **单号** DS-DEV-735｜**索引** #759｜**派单回合** PM-1762（2026-12-30）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用**
> **施工基线** `master@1d812ba0`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-735`
> **model_tier**：`strong`（三处闸门语义改动 + 三组新单测）
> **来源**：PM-1756/1758/1760 三回合实证事故复盘（见 §二），均为**形式层误判**，非实质判据问题。

## §一 任务目标与范围

修掉骨架三处「证据在场但被判不在场 / 判错来源」的机械缺陷，全部改动限 `orchestrator/v1/` 三个文件 + 新增三组单测：

- **D1 回执滞留（C-6 与 seal 不同步）**：`queue_ticket.py seal` 的体检与 `advance` 的落盘闸门 C-6 判据不同步。实证：DS-QA-371 于 11:49:56 盖章落盘 `sessions/qa/DONE_DS-QA-371.md`，7 秒后（03:50:03Z）被 C-6「交付件缺失或 ≤200B」判 `rejected_no_artifact` 并归档到 `tasks/rejected/`；复核报告 11:59 才落流转根目录。此后骨架无恢复路径，PM 只能人工把归档回执 `cp` 回 `sessions/qa/`（PM-1760 就是这么做的）。
- **D2 结论行正则不识别引用块**：`sign_gate` 的结论行正则 `^\s*(?:\*\*)?结论(?:\*\*)?\s*[:：]` 只认行首（允许空白），不认 `> **结论**：PASS` 这类引用块行。实证：DS-QA-370 报告用引用块写结论 → 被判无结论 → `accept` 误判打回 `reject_back_to_dev`，PM 回滚 + 人工补行（PM-1758）。
- **D3 免复核判定扫自由文本**：免复核（`pm_r11_exempt`）判定会扫**索引行历史文本**，行内出现「不派 R11」等字样即误判。实证：DS-DEV-732 索引 #751 历史里有「R11 仍适用（非免复核单）」的表述，卡被误推到免复核分支，PM 做 audit-revert 并改字（PM-1756）。
- **D5（告警级，非阻断）同单多交付件静默取错**：`find_deliverable` 用 `sorted(...)[-1]` 取件，PM 按 05 §十二 出的「补正件」若文件名排序靠前会被静默忽略，导致结案闸读的是无 `## Evidence Matrix` 的原件而必然打回。实证：DS-DEV-732（PM-1761 已用「就地补齐原件」绕开）。

**不在本单范围**：`scripts/queue_ticket.py` 的 `current_attempt()` void 区计数缺陷（D4，与 DS-DEV-733 在途改动同文件，留待 733 结案后另单）；不改任何判据阈值、不改流程顺序、不改 `data/`。

## §二 缺陷证据（三源可核）

| 编号 | 证据 | 位置 |
|---|---|---|
| D1 | `rejected_DS-QA-371.json`：`verdict=rejected_no_artifact`、`at=2026-12-30T03:50:03Z`；`tasks/rejected/DONE_DS-QA-371.md`（md5 `30dcea28…`）；报告 `复核报告-DS-QA-371-R11独立复核-DS-DEV-732-测试质量.md` 2,486 B（11:59 落盘） | `orchestrator/v1/state/`、`orchestrator/v1/tasks/rejected/` |
| D2 | QA-370 报告原文结论行为 `> **结论**：**PASS_WITH_CAVEAT**`；`sign_gate._conclusion_value` 行首正则不匹配 → `accept` 打回 | `orchestrator/v1/sign_gate.py` |
| D3 | 索引 #751 历史文本含「不派 R11」类字样 → 卡误进免复核分支（PM-1756 audit-revert 留痕） | `虚拟团队/流转/00-任务闭环索引.md` |
| D5 | 结案闸取 `sorted(...)[-1]`，`交付-DS-DEV-732-2.md` 排在补正件之后被选中 → 「证据矩阵不全」打回 | `orchestrator/v1/orchestrator.py` |

## §三 要求（C1–C6）

- **C1（D1 回执恢复）**：`advance` 在 C-6 判 `rejected_no_artifact` 之后，下一次对该单 `advance` 时必须**重新扫描** `state/rejected_<tid>.json` 记录的归档回执：若交付件已就位（按现有 C-6 判据通过）且回执 front-matter 的 `task_id/role/stage` 与本卡一致，则**自动恢复**到 `sessions/<role>/DONE_<tid>.md`、走正常校验与归档，并在输出打印 `♻ 回执恢复（原拒收 at=…，交付件已就位）` 与 history 事件。要求：恢复路径**必须仍过 C-6**（交付件在场），不得因为「恢复」而放宽；不得新写、不得改写回执内容（逐字节移动/复制）。
- **C2（D2 结论行识别）**：结论行识别允许**引用块与列表前缀**（`>`、`-`、`*`、`+` 及其组合）与行首空白，但仍须**行首锚定**（不得全文 `re.search`）。输出侧打印识别到的行号与原文，便于复核。单测至少覆盖：`结论：PASS`、`**结论**：PASS`、`> **结论**：PASS_WITH_CAVEAT`、`- 结论: PASS`、`  > 结论：FAIL`；反例：正文段落中出现「结论」二字（如「本节结论如下」）**不得**被识别为结论行。
- **C3（D3 免复核来源）**：免复核判定只认**本单派单文件的显式声明**（如 front-matter/正文结构化字段 `r11: exempt` 或 `R11 豁免：是`），**不得**再扫描索引行、台账、历史文本、派单正文里的自由叙述。未提供显式声明 → 一律按「R11 适用」处理（fail-closed 到更严）。单测覆盖 732 场景：索引历史含「不派 R11」字样但无显式声明 → 仍走 R11。
- **C4（D5 告警）**：同单命中多个交付件时，`close_release`/结案闸必须打印**全部候选文件名**并按「mtime 最新」取件（或保持 `sorted()[-1]` 但必须在输出里显式列出被忽略的候选）。二选一，选哪个都要有单测。**不得**删除/合并任何交付件。
- **C5（零回归）**：`orchestrator/v1/tests/` 与 `scripts` 下相关既有测试全绿，给出**实测命令 + 通过数**（至少覆盖 `test_dev356_auto_flow.py`、`test_dev360_fixes.py`、`test_dev357_fixes.py`、`test_accept_routing_079.py` 及本次新增三组）。
- **C6（形式件）**：交付件必须含精确 `## Evidence Matrix`（七列：E 项/命令/输出摘要/产物路径/mtime/size/MD5，首行加 `解释器` 行）、三必答声明、数据口径段；`解释器` 行写 `.venv/bin/python` 实测版本（当前 3.14.10）。

## §四 约束（R1–R5 + 禁改）

- **R1**：不得为「让回执收得进来」而放宽 C-6（允许无交付件也收 DONE）。恢复也必须交付件在场。
- **R2**：不得把结论行识别改成全文搜索；必须行首锚定。
- **R3**：不得删除免复核机制本身（保留显式声明路径），也不得把免复核默认值翻成「默认豁免」。
- **R4**：不得让 `advance` 在恢复回执时跳过 front-matter 校验或 mtime 校验。
- **R5**：不得改测试断言、不得 skip/xfail 既有用例来凑绿。
- **禁改**：`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`scripts/model_health.py`（733 在途）；`data/` 全目录；`虚拟团队/纲领/*.md`（本单只改代码，纲领如需变更由 PM 另单）；不改 `dispatch_template.md`。
- **并行**：本单 `parallel_ok: true`（只动 `orchestrator/v1/` 三文件），但与 DS-DEV-733 共享 `master` 工作区，**提交时只点名本单文件**，禁 `git add .` / `git add -A`。

## §五 交付物

1. `orchestrator/v1/v1bridge.py`（D1）
2. `orchestrator/v1/sign_gate.py`（D2）
3. `orchestrator/v1/orchestrator.py`（D3 + D5 + D1 接线）
4. `orchestrator/v1/tests/test_receipt_recovery.py`（C1）
5. `orchestrator/v1/tests/test_conclusion_line.py`（C2）
6. `orchestrator/v1/tests/test_r11_exempt_source.py`（C3）
7. 交付件 `虚拟团队/流转/交付-DS-DEV-735-骨架三缺陷治本-开发.md`（含 §二 四条的证据复现命令与实测输出）
8. 导出 patch `虚拟团队/流转/patch-DS-DEV-735-骨架三缺陷治本.patch`（含全部新增文件）

## §六 验证命令（交付件须逐条给实测输出）

```bash
cd /home/super/workbuddy/fusion-trade
PYTHONPATH=scripts .venv/bin/python -m pytest \
  orchestrator/v1/tests/test_receipt_recovery.py \
  orchestrator/v1/tests/test_conclusion_line.py \
  orchestrator/v1/tests/test_r11_exempt_source.py -q
PYTHONPATH=scripts .venv/bin/python -m pytest orchestrator/v1/tests -q
.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-735
```

## §七 取件指纹（G-4 基线 3/3）

| 文件 | size（B） | MD5 |
|---|---|---|
| `orchestrator/v1/v1bridge.py` | 18374 | `1b0d8f48143e3cb210abaa7e42091b8f` |
| `orchestrator/v1/sign_gate.py` | 15976 | `3ab22dfadf645f29a399d69bb97fa6ab` |
| `orchestrator/v1/orchestrator.py` | 72790 | `12c8040907c891359e154236a955ced1` |

> 指纹以 `master@1d812ba0` 的 HEAD 版本为准（`wc -c` 字节数，非字符数）。若发现工作区版本与指纹不符，先核是否混入了 733 的在途改动，**不得**直接在主仓工作区施工。

## §八 验收与流转

受理 → 粗评（形式件按 `纲领/05-公共条款.md` §十二 由受理人补齐，不退回）→ R11 独立复核（号码顺延 DS-QA-372）→ 结案评审 → 入库。R11 重点：C1 的「恢复仍过 C-6」反例、C2 的行首锚定反例、C3 的显式声明来源、C5 零回归实测数。

## §十 Git 结案四字段

| 字段 | 值 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-735-骨架三缺陷治本-开发.md` + 导出 patch |
| patch | `虚拟团队/流转/patch-DS-DEV-735-骨架三缺陷治本.patch` |
| 基线 | `master@1d812ba0` |
| 提交 | 仅本单文件，逐一点名；提交信息前缀 `PM-1762`；不夹带 733 在途改动 |
