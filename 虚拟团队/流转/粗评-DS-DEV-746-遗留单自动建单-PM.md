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

---

## 六、返工 `.2` 复评（PM-1815 · 2027-01-01）→ **粗评 PASS**（supersede §一–§五 attempt 1 记录保留为历史事实）

> **复核对象**：outbox `DS-DEV-746.2`（交付件 8,359 B / MD5 `e88cb9904434c7faa73029d318689166`；patch 17,584 B / `123a096b3e99fa941071d898db42a23b`；DONE；10 证据件 E0–E6 + E_r1–E_r3；17:37 accepted）
> **返工依据**：R11 DS-QA-388 FAIL（阻塞 R2 期限非法未校验 + stdout 字面契约不符），派单 §十一 三条更正对照表
> **复评结论**：**PASS（转 R11 二次复核）**

### 6.1 受理检查（已过，`sign accept`）

- `form_precheck.py --delivery … --patch …` 5/5 PASS（精确标题 `## Evidence Matrix`、解释器行 3.14.10、三必答三字段、patch 含新增文件、路径范围未越界）；`interpreter_version_check.py` PASS；`evidence_precheck.py --outbox-dir …DS-DEV-746.2 --tid DS-DEV-746 --role dev` rc=0。
- patch 边界：仅 `scripts/legacy_auto_issue.py` + `tests/test_legacy_auto_issue.py` 两新增文件（`diff --git` 两段，无第三路径、无删改既有文件），符合 §十一「两路径锁不变」。
- patch 正打基线 `master@6d25d1de` 干净树 rc=0（PM 自建隔离 worktree `.worktrees/DS-DEV-746-PM` 实测）；打后两件 8,404 B / 8,312 B、MD5 `05e4c430537215d01d502aae7bb1f23a` / `000c259ed41ed4d949456d656b0c9cf3`，与主仓 untracked 两件 MD5 完全一致；attempt 1 旧版（`6d524793…`）已被覆盖。
- 证据矩阵 E0–E6 + E_r1–E_r3 逐项 size/mtime/MD5 与磁盘实测一致（10/10）。

### 6.2 PM 亲跑（不采信自述；隔离 worktree `.worktrees/DS-DEV-746-PM` = `6d25d1de` + attempt2 patch；证据 `虚拟团队/流转/_evidence/PM-1815-DS-DEV-746-attempt2-亲跑/`）

| 判据 | 亲跑结果 | 关键输出 |
|---|---|---|
| R2b（§十一 更正①：期限「下周五」） | ✅ | `ALERT r2c.md: missing=期限`；`issued=0`；报警 JSONL 含 `期限`；沙箱 inbox 0 |
| R2c（期限 `2027-13-40`） | ✅ | `ALERT r2d.md: missing=期限`，0 票 |
| R2d（期限 `2027-2-3` 非补零） | ✅ | `ALERT r2e.md: missing=期限`，0 票 |
| R2（缺 `承接角色` / 缺 `期限`） | ✅ | `ALERT r2a.md: missing=承接角色` / `ALERT r2b.md: missing=期限`，0 票 |
| R1（缺 `验收命令`） | ✅ | `ALERT r1.md: missing=验收命令`，0 票 |
| R3（好件 + 6 坏件混扫） | ✅ | `ISSUED DS-DEV-997 -> …/inbox/DS-DEV-997.1.md`；`SUMMARY scanned=7 issued=1 skipped=0 alerts=6`；inbox 1；坏件不中断整批 |
| A1（全字段 → 恰好 1 票） | ✅ | `ISSUED DS-DEV-999 -> …/inbox/DS-DEV-999.1.md`；`SUMMARY scanned=1 issued=1 skipped=0 alerts=0`；票面七要素齐全 + 标题「遗留」 |
| A2（幂等） | ✅ | 重扫 `SKIP_DUPLICATE DS-DEV-999`；`issued=0 skipped=1`；inbox 仍 1；`_state/legacy_issued.jsonl` 含 `DS-DEV-999` |
| A3（生产空目录干跑 + 测试） | ✅ | `SUMMARY scanned=0 issued=0 skipped=0 alerts=0` rc=0；`pytest tests/test_legacy_auto_issue.py -q` → **11 passed**；`-k overdue` → 1 passed（`legacy_overdue` 无回归） |
| 生产零写入 | ✅ | 生产 `_queue/inbox` 前后 0/0；`orchestrator/v1/state/legacy/` 仍仅 `.gitkeep`；无 `legacy_alerts.jsonl` 落盘 |

补充核查：
- stdout 字面契约逐字比对：`ISSUED <遗留单号> -> <票路径>`（`ISSUED DS-DEV-999 -> /tmp/…/q/inbox/DS-DEV-999.1.md`）、`SKIP_DUPLICATE <遗留单号>`（`SKIP_DUPLICATE DS-DEV-999`），与 §一 接口契约一致。
- ALERT 输出为**文件名口径**（`ALERT r1.md: missing=验收命令`），与 §十一 更正③ 一致。
- 新增/改动未触碰接口参数、票面七要素、幂等键路径；`queue_monitor.py` 未改（`legacy_overdue` 行为未动）；未写生产库、未动 `data/`/策略线/四张 test-review 卡。

### 6.3 非阻塞观察

- 观察（非阻塞）：期限校验采用「非法即按 `missing=期限` 报」的统一口径，报警字段语义上把「非法」与「缺失」合并为同一 `missing` 键；与 §十一 更正①「`missing=` 字段列出现 `期限`」一致，不返工。
- 观察（非阻塞，沿 attempt 1）：`orchestrator/v1/state/legacy/` 目录缺失时脚本 rc=2 fail-closed，不建票；上线说明需注明目录存在。

### 6.4 结论

§十一 三条更正全部核实到位（R2b 期限非法三类样本 + 缺期限/缺角色 + stdout 两处字面契约 + ALERT 文件名口径），A1–A3 / R1–R3 六条阻塞判据 PM 亲跑全过，pytest 11 passed、`legacy_overdue` 无回归、生产零写入 → **粗评 PASS，转 R11 二次独立复核**。

*PM 粗评 · PM-1815 · 2027-01-01*
