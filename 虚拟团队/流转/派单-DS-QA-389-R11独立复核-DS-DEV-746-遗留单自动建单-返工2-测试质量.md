```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["虚拟团队/流转/_queue/outbox/DS-DEV-746.2", ".worktrees/DS-DEV-746-R11b", "虚拟团队/流转/"]
  parallel_ok: true
```

# 派单：DS-QA-389 · R11 独立复核 DS-DEV-746（#784）遗留单自动建单机制 attempt 2（返工） · 测试质量

> **单号** DS-QA-389｜**索引** #786｜**派单回合** PM-1815（2027-01-01）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1｜**model_tier**：`standard`
> **被复核单**：DS-DEV-746（#784，系统线）· attempt 2 交付（outbox `DS-DEV-746.2`；PM 受理+粗评 PASS PM-1815，`粗评-DS-DEV-746-遗留单自动建单-PM.md` §六）
> **返工依据**：R11 DS-QA-388（#785）结论 FAIL（阻塞 R2 期限非法未校验 + stdout 字面契约不符）→ PM-1814 打回；派单 §十一 三条更正对照表
> **来源**：派单 `派单-DS-DEV-746-遗留单自动建单-开发.md` §三 六条阻塞判据（A1–A3 + R1–R3）与 §一 接口契约、§十一 返工指令
> **复核基线**：`master@6d25d1de` + patch `patch-DS-DEV-746-legacy-auto-issue.patch`（attempt 2）；独立 worktree `.worktrees/DS-DEV-746-R11b`（已应用 patch）

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #784 + board | 受理通过 + 粗评 PASS（PM-1815）→ r11 派发 → test（等 QA 报告） | PM 2027-01-01 |
| 独立 worktree | `git -C .worktrees/DS-DEV-746-R11b status --short` | patch 已应用（`scripts/legacy_auto_issue.py`、`tests/test_legacy_auto_issue.py` 两新增文件） | PM 2027-01-01 |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | PM 2027-01-01 |
| 白名单 | `grep DS-DEV-746 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-01 |
| G-4 取件指纹 | `fingerprint_check.py verify-dispatch --tid DS-QA-389` | 见 §二（实算，5 行） | PM 2027-01-01 |

## §一 复核范围

对 outbox `DS-DEV-746.2`（交付件/patch/DONE/10 证据件 E0–E6 + E_r1–E_r3）与 worktree `.worktrees/DS-DEV-746-R11b`（基线 `6d25d1de` + attempt 2 patch）**独立重跑**，不采信开发/PM 自述；审查 §十一 三条更正是否到位、A1–A3 / R1–R3 是否仍全过、有无回归。

**必核判据**：

| 编号 | 判据 | 复核要求 |
|---|---|---|
| C1 | 取件指纹与改动面 | 交付件 `e88cb990…`/8,359 B、patch `123a096b…`/17,584 B、10 证据件与 `.accepted_manifest.json` 逐件复算一致；patch 仅 `scripts/legacy_auto_issue.py` + `tests/test_legacy_auto_issue.py`（两新增）；worktree 文件 MD5 `05e4c430…`/`000c259e…`；基线干净树正打 `git apply --check` rc=0 |
| C2 | 接口契约（§一） | CLI 参数、七要素票面（来源单/遗留项/验收命令/关闭条件/期限/承接角色 + 标题「遗留」）、幂等键 `<queue-root>/_state/legacy_issued.jsonl` 路径与内容未变 |
| C3 | **§十一 更正② stdout 字面契约** | 首扫输出逐字 `ISSUED <遗留单号> -> <票路径>`；重扫输出逐字 `SKIP_DUPLICATE <遗留单号>`（不得带 `legacy=`/`ticket=` 后缀） |
| C4 | **§十一 更正③ ALERT 文件名口径** | 输出 `ALERT <文件名>: missing=<字段>`（仅 basename，非绝对路径） |
| C5 | **§十一 更正① R2 期限校验** | 期限严格 `^\d{4}-\d{2}-\d{2}$` 且 `date.fromisoformat` 真实日期；非法样本（`下周五`、`2027-13-40`、`2027-2-3`）→ 不建票 + `ALERT … missing=期限` + 报警 JSONL 落盘含 `期限` |
| C6 | 幂等 | 重扫不重复建票；`issued=0 skipped=1`；幂等键落盘可查 |
| C7 | 缺字段报警（R1/R2） | 缺 `验收命令` / 缺 `承接角色` / 缺 `期限` → 不建票 + 对应 `missing=<字段>` + 报警落盘 |
| C8 | 混扫隔离与生产零写入（R3） | 好件 + 坏件混扫：好件 1 票、坏件 0 票 + ALERT，互不中断；生产 `_queue/inbox` 与 `orchestrator/v1/state/legacy/` 前后不变 |
| C9 | 测试与回归（A3） | `pytest tests/test_legacy_auto_issue.py -q` 全过（11 passed）；`-k overdue` 无回归；生产空目录干跑 `scanned=0` rc=0 |
| C10 | 证据一致性与独立性 | 交付件 Evidence Matrix 各项与磁盘实物复算一致；`解释器` 行 3.14.10；三必答在位；报告结论可识别 PASS/FAIL/BLOCK |

**反例门槛（逐条独立复核）**：R1 缺验收命令不建票 + 报警；R2 缺必填字段 / 期限非法不建票 + 报警；R3 混扫隔离与生产零写入。

## §二 取件指纹（G-4，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/_queue/outbox/DS-DEV-746.2/交付-DS-DEV-746-遗留单自动建单-开发.md` | 8359 | 1798796194 | `e88cb9904434c7faa73029d318689166` |
| `scripts/legacy_auto_issue.py`（主仓=patch 内容） | 8404 | 1798796090 | `05e4c430537215d01d502aae7bb1f23a` |
| `tests/test_legacy_auto_issue.py`（主仓=patch 内容） | 8312 | 1798796138 | `000c259ed41ed4d949456d656b0c9cf3` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-746.2/patch-DS-DEV-746-legacy-auto-issue.patch` | 17584 | 1798796164 | `123a096b3e99fa941071d898db42a23b` |
| `.worktrees/DS-DEV-746-R11b/scripts/legacy_auto_issue.py` | 8404 | 1798797334 | `05e4c430537215d01d502aae7bb1f23a` |

## §三 交付与结论口径

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-389-R11独立复核-DS-DEV-746-遗留单自动建单-返工2-测试质量.md`（首行 `# 复核报告：DS-QA-389`；`## Evidence Matrix` 七列含解释器 3.14.10；三必答；结论段可识别 PASS/FAIL/BLOCK）。
- 结论必须含：C1–C10 逐条结果、R1–R3 反例逐条结果、独立复跑证据（E 项命令 + 真实输出 + rc）、独立性声明；R11 遗留项（如有）逐条列明非阻塞/阻塞。纯只读：不写生产库、不改现役源码/工作区；结论按 `纲领/05 §四` 真实性硬规则。

## §四 结论分档

PASS / PASS_WITH_CAVEAT / FAIL；FAIL 触发 01 §三 R11 FAIL 回边（被复核单 `DS-DEV-746` 卡 `test → dev`，出返工票 `.3`）。

## §五 执行约束

- 🐍 一切 Python 用 `.venv/bin/python`（禁裸 `python`/`python3`）；禁改系统 Python。
- 禁 `git add .`/`-A`；QA 只交复核报告 + outbox `DS-QA-389.1`（`queue_ticket.py issue --tid DS-QA-389 --stage test --role qa --attempt 1 --pointer …`）。
- 只读复核：不改被复核源码/交付件/证据；不写生产 `_queue/`、`orchestrator/v1/state/`。
- 预算：150 万 token / 2 小时；超限停报派单人。

## §六 派单提示词（五要素）

1. **你是谁**：FusionTrader 测试质量（R11 独立复核），只读。
2. **做什么**：按本派单 §一 C1–C10 + R1–R3 对 DS-DEV-746 attempt 2 独立复核。
3. **依据**：本派单 §一/§二、派单 `派单-DS-DEV-746-遗留单自动建单-开发.md` §三/§十一、`纲领/05 §四` 真实性硬规则。
4. **产出**：`复核报告-DS-QA-389-…md` + outbox `DS-QA-389.1`（含 Evidence Matrix）。
5. **约束**：纯只读、不采信自述、结论 PASS/PASS_WITH_CAVEAT/FAIL。

*PM 派单 · PM-1815 · 2027-01-01*
