# 粗评：DS-DEV-746 · 遗留单自动建单机制 · attempt 1

> **单号** DS-DEV-746（#784，系统线）｜**粗评回合** PM-1813（2027-01-01）｜**角色** PM（系统线）
> **复核对象**：outbox `DS-DEV-746.1`（交付件 7,271 B / MD5 `f42e5a46b672670cbb425702b01c2e31`；patch 15,555 B / `e850c34895c56731e59bf7673dde9f35`；DONE；7 证据件；16:56:05 accepted）
> **粗评结论**：**PASS（转 R11）**

## 一、受理检查（已过，`sign accept`）

交付件首行/三必答在位；`form_precheck.py` 5/5 PASS；`interpreter_version_check.py` PASS（3.14.10）；`evidence_precheck.py --outbox-dir …DS-DEV-746.1 --tid DS-DEV-746 --role dev` rc=0。交付件/path 与 patch 均限于 `scripts/legacy_auto_issue.py` + `tests/test_legacy_auto_issue.py` 两路径；patch 反打基线 `45d773d0` 干净树正打 rc=0（E6），主仓两件与 patch 内容 MD5 完全一致（`6d524793…` / `94415936…`）；生产 `orchestrator/v1/state/legacy/` 仅 `.gitkeep`、`_queue/inbox` 前后 0 变化，零生产写入。

## 二、PM 亲跑复核（不采信自述）

隔离 worktree `/tmp/ft746-wt`（`git worktree add --detach … 45d773d0` + patch，验证完已清理）内执行派单 §三-C 六条命令，逐条记录：

| 判据 | 亲跑结果 | 关键输出 |
|---|---|---|
| A1（全字段样本 → 恰好 1 票） | ✅ | `ISSUED …/inbox/DS-DEV-999.1.md`；`SUMMARY scanned=1 issued=1 skipped=0 alerts=0`；inbox 计数 1；票面 `遗留/来源单/遗留项/验收命令/关闭条件/期限/承接角色` 7 关键字全在（无 `MISS:`）；front-matter `tid/role: dev/stage: check/priority: P1/attempt: 1` 齐；标题 `# 待办：DS-DEV-999（遗留 · 开发）` 含「遗留」 |
| A2（重复扫描幂等） | ✅ | `SKIP_DUPLICATE …/legacy-dsdev999.md ticket=inbox/DS-DEV-999.1.md`；`issued=0 skipped=1`；inbox 仍 1；`_state/legacy_issued.jsonl` 命中 `DS-DEV-999` 1 行 |
| A3（生产空目录干跑 + 测试） | ✅ | 主仓默认 `orchestrator/v1/state/legacy`（仅 `.gitkeep`）：`SUMMARY scanned=0 issued=0 skipped=0 alerts=0`，rc=0，沙箱 inbox 0；`.venv/bin/python -m pytest tests/test_legacy_auto_issue.py -q` → **7 passed**，rc=0 |
| R1（缺验收命令） | ✅ | rc=0；`ALERT …/bad.md: missing=验收命令`；`issued=0 … alerts=1`；inbox 0；alerts JSONL 命中 `验收命令` |
| R2（缺承接角色） | ✅ | rc=0；`ALERT …/bad2.md: missing=承接角色`；inbox 0；alerts JSONL 命中 `承接角色` |
| R3（好件+坏件混扫、隔离生产） | ✅ | rc=0；`ALERT`（DS-DEV-996 缺验收命令）+ `ISSUED`（DS-DEV-999 好件）；`issued=1 skipped=0 alerts=1`；沙箱 inbox 1；`prod_inbox=0/0`（生产前后一致） |

补充核查：
- 票面 `pointer` 指向登记件、`created_by: legacy_auto_issue`，票命名沿用待办盘 `<tid>.1.md`，可被既有 queue 流程消费。
- 幂等键 `_state/legacy_issued.jsonl` 追加式落盘，重复扫描不重复建票；重复扫描在坏件目录亦零建票。
- 未接入 cron/timer（符合 §二 范围）；未改 `queue_monitor.py`（`legacy_overdue` 行为未动）；未写生产库、未动 `data/`/策略线/三张 test-review 卡。
- 证据件 E1/E1_sample/E3/E4/E5/E6 与亲跑结果一致；E5 显示两件为 untracked（交付前状态，patch 完整）。

## 三、形式与非阻塞观察

- 形式：无形式代改；证据矩阵 E0–E6 与实际一致；`解释器` 行 3.14.10。
- 观察（非阻塞，登记不返工）：`orchestrator/v1/state/legacy/` 目录仅在主仓存在（`.gitkeep` 为跟踪件，但旧基线 worktree 可能不含）；目录缺失时脚本 rc=2「遗留登记目录不存在」属 fail-closed 明确报错，不建票，符合安全预期；建议上线说明中注明「先确保 legacy 目录存在（或首次运行时创建空目录）」，不阻塞结案。
- 观察（非阻塞）：`pointer` 字段填登记件路径而非派单件路径，属设计取舍；不影响票面七要素与幂等。

## 四、产品视角

机制把 `05 §十五.8` 遗留单登记从人工抄写升级为可执行 ticket，票面自带验收命令与关闭条件，避免「登记了但无法执行」的空转；幂等键与报警文件让重复/坏件可审计，符合「自动出可执行票、不静默」目标；单功能、≤6 判据、无扩 scope。

## 五、结论

A1–A3 / R1–R3 六条阻塞判据 PM 亲跑全过 → **粗评 PASS，转 R11 独立复核**。

*PM 粗评 · PM-1813 · 2027-01-01*
