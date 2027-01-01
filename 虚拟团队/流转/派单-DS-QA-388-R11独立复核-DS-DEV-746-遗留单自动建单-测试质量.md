```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-746.1", ".worktrees/DS-DEV-746-R11", "虚拟团队/流转/"]
  parallel_ok: true
```

# 派单：DS-QA-388 · R11 独立复核 DS-DEV-746（#784）遗留单自动建单机制 · 测试质量

> **单号** DS-QA-388｜**索引** #785｜**派单回合** PM-1813（2027-01-01）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-746（#784，系统线）· attempt 1 交付（outbox `DS-DEV-746.1`；PM 受理+粗评 PASS PM-1813，`粗评-DS-DEV-746-遗留单自动建单-PM.md`）
> **来源**：派单 `派单-DS-DEV-746-遗留单自动建单-开发.md` §三 六条阻塞判据（A1–A3 + R1–R3）与 §一 接口契约
> **复核基线**：`master@6d25d1de` + patch `patch-DS-DEV-746-legacy-auto-issue.patch`；独立 worktree `.worktrees/DS-DEV-746-R11`（已应用 patch）

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #784 + board | 受理通过 + 粗评 PASS（PM-1813）→ r11 派发 → test（等 QA 报告） | PM 2027-01-01 |
| 独立 worktree | `git -C .worktrees/DS-DEV-746-R11 status --short` | patch 已应用（`scripts/legacy_auto_issue.py`、`tests/test_legacy_auto_issue.py` 两新增文件） | PM 2027-01-01 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | PM 2027-01-01 |

## §一 复核范围

对 outbox `DS-DEV-746.1`（交付件/patch/DONE/7 证据件）与 worktree `.worktrees/DS-DEV-746-R11`（基线 `6d25d1de` + patch）**独立重跑**，不采信开发/PM 自述；审查接口契约、幂等、报警、生产零写入、回归与证据一致性。

**必核判据**：

| 编号 | 判据 | 复核要求 |
|---|---|---|
| C1 | 取件指纹与改动面 | 交付件 `f42e5a46…`/7,271 B、patch `e850c348…`/15,555 B、7 证据件与 `.accepted_manifest.json` 逐件复算一致；patch 仅 `scripts/legacy_auto_issue.py` + `tests/test_legacy_auto_issue.py`（两新增）；worktree 文件 MD5 `6d524793…`/`94415936…`；基线干净树正打 `git apply --check` rc=0 |
| C2 | 接口契约 | `scripts/legacy_auto_issue.py --once --legacy-dir --queue-root --alerts-file` 四类参数与默认值（默认登记目录 `orchestrator/v1/state/legacy`、默认队列 `虚拟团队/流转/_queue`、默认报警 `orchestrator/v1/state/legacy_alerts.jsonl`）与派单 §一 一致；`--once` 单次扫描后退出 |
| C3 | A1 正向：全字段样本 → 1 票 | 隔离沙箱（含七字段样本）扫描 rc=0，stdout 含 `ISSUED <遗留单号>` 与 `SUMMARY scanned=1 issued=1 skipped=0 alerts=0`；`inbox/` 恰好 1 个 `.1.md`；票面 front-matter（tid/role/stage/priority/attempt/created_at）与正文七要素齐全，标题含「遗留」；`role` 映射正确（开发→dev） |
| C4 | A2 幂等 | 同沙箱重复扫描 rc=0，stdout `SKIP_DUPLICATE`、`issued=0 skipped=1`；`inbox/` 票数仍 1；`_state/legacy_issued.jsonl` 含该遗留单号且可解析 |
| C5 | A3 生产空目录安全 + 回归 | 主仓默认 `orchestrator/v1/state/legacy/`（仅 `.gitkeep`）扫描：零建票、零报错、rc=0、`issued=0`；`.venv/bin/python -m pytest tests/test_legacy_auto_issue.py -q` 全过；既有 `legacy_overdue` 行为无回归（`queue_monitor.py` 未改或最小 diff 不改变既有输出契约） |
| C6 | R1 缺验收命令 | 沙箱坏件扫描 rc=0；`ALERT` 且 `missing=验收命令`；不建票；`<alerts-file>` JSONL 追加含 `验收命令`；不静默 |
| C7 | R2 缺必填字段（承接角色/期限） | 同上：rc=0、`ALERT missing=承接角色`（或非法期限）、0 票、报警落盘 |
| C8 | R3 混扫隔离 | 好件 + 坏件同目录扫描：好件恰好 1 票、坏件 0 票 + ALERT、互不影响；生产 `_queue/inbox` 与生产 `state/` 文件清单/票数前后不变；零写生产库；除新增两文件外工作区无改动 |
| C9 | 形式与证据 | 交付件 `## Evidence Matrix` 含 `解释器` 行 3.14.10；E0–E6 与 outbox 逐项 size/MD5/输出一致；三必答字面在位；`form_precheck` 5/5、`evidence_precheck` rc=0 |
| C10 | 独立性与结论 | 报告首屏「产出会话：测试/质量」+ 复核对象 + 对应复核单；mtime 晚于派单；结论 PASS / PASS_WITH_CAVEAT / FAIL 可识别；无阻断则 PASS/PASS_WITH_CAVEAT |

**反例门槛（逐条独立复核）**：R1 缺验收命令不建票 + 报警；R2 缺必填字段不建票 + 报警；R3 混扫隔离与生产零写入。

## §二 取件指纹（G-4，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/交付-DS-DEV-746-遗留单自动建单-开发.md` | 7271 | 1798793724 | `f42e5a46b672670cbb425702b01c2e31` |
| `scripts/legacy_auto_issue.py`（主仓=patch 内容） | 8063 | 1798793642 | `6d524793d4bdf615c892b3eccdd606d0` |
| `tests/test_legacy_auto_issue.py`（主仓=patch 内容） | 6703 | 1798793653 | `9441593609559cdb94f10397a7c56258` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-746.1/patch-DS-DEV-746-legacy-auto-issue.patch` | 15555 | 1798793685 | `e850c34895c56731e59bf7673dde9f35` |
| `.worktrees/DS-DEV-746-R11/scripts/legacy_auto_issue.py` | 8063 | 1798794214 | `6d524793d4bdf615c892b3eccdd606d0` |

## §三 交付与结论口径

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-388-R11独立复核-DS-DEV-746-遗留单自动建单-测试质量.md`（首行 `# 复核报告：DS-QA-388`；`## Evidence Matrix` 七列含解释器 3.14.10；三必答；结论段可识别 PASS/FAIL/BLOCK）。
- 结论必须含：C1–C10 逐条结果、R1–R6 反例逐条结果、独立复跑证据（E 项命令 + 真实输出 + rc）、独立性声明；R11 遗留项（如有）逐条列明非阻塞/阻塞。纯只读：不写生产库、不改现役源码/工作区；结论按 `纲领/05 §四` 真实性硬规则。

## §四 结论分档

PASS / PASS_WITH_CAVEAT / FAIL；FAIL 触发 01 §三 R11 FAIL 回边（打回执行中，退回原交付方）。

## §五 执行约束

- 一切 Python 写 `.venv/bin/python`；只读访问 `data/fusiontrader.db`；沙箱用 `tmp_path`/`/tmp`，禁触碰生产 `_queue/` 与生产 `state/legacy/` 写入。
- 证据文件含实际命令输出 + rc；禁只写结论；`seal` 前自跑 `scripts/evidence_precheck.py --outbox-dir 虚拟团队/流转/_queue/outbox/DS-QA-388.1 --tid DS-QA-388 --role qa` rc=0；DONE 落 `orchestrator/v1/sessions/qa/DONE_DS-QA-388.md`（`stage: check` 按票面实值，禁写 done）；禁预写 DONE。
- 不改策略线任何票/卡/文件。

## §六 零越权边界

- 只读复核；不改被复核代码/交付件/证据；不写生产库；不动系统线 8 张暂缓单、不动策略线。

## §七 后续流程

独立复核 → 报告到账 → PM 复核结果审核（索引 `待复核→复核通过`）→ 结案评审 → 结案/提交（PM 点名 add + `safe_commit.sh --push`）。

## §八 依据

- 派单 `派单-DS-DEV-746-遗留单自动建单-开发.md`（A1–A3 / R1–R3、§一 接口契约、§三-C）
- 粗评 `粗评-DS-DEV-746-遗留单自动建单-PM.md`（§二 亲跑表）
- 纲领 `01-状态与流程定义.md` §三；`05-公共条款.md` §四（R11）、§十五.8

*PM 派单 · 2027-01-01 · DS-QA-388*
