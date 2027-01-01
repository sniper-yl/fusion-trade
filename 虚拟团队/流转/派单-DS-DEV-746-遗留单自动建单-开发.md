```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/legacy_auto_issue.py", "tests/test_legacy_auto_issue.py", "虚拟团队/流转/_queue/"]
  parallel_ok: true
```

# 派单：DS-DEV-746 · 遗留单自动建单机制（state/legacy/*.md 登记 → 自动出可执行 inbox 票，幂等 + 缺字段报警） · 开发

> **单号** DS-DEV-746｜**索引** #784｜**派单回合** PM-1812（2027-01-01）｜**承接角色** 开发｜**优先级** P1｜**model_tier** `standard`
> **来源**：顾问 PM 指针（`orchestrator/v1/state/role_inbox/pm/_done/派下一张系统线-遗留单自动建单-20270101.md`，2027-01-01）；纲领 `05-公共条款.md` §十五.8（遗留单登记格式）；`scripts/queue_monitor.py: legacy_overdue`（现仅有超期扫描）
> **R11**：**适用**（新机制 + 脚本 + 测试，独立复核；复核单号于派复核时按实测最大号取）

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-746 虚拟团队/白名单.md` | 否（非白名单） | PM 2027-01-01 |
| 读索引实行 | `grep -n "DS-DEV-746\|遗留单自动建单" 虚拟团队/流转/00-任务闭环索引.md` | 无同主题在办单；系统线最大号 DS-DEV-745、最大行 #783 | PM 2027-01-01 |
| 读台账最新回合 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | PM-1811（三卡 test-review 等用户签字） | PM 2027-01-01 |
| 遗留目录现状 | `ls orchestrator/v1/state/legacy/` | 仅 `.gitkeep`（无遗留登记件） | PM 2027-01-01 |
| pre_dispatch_check | `./scripts/pre_dispatch_check.sh DS-DEV-746` | 通过（三源一致确认） | PM 2027-01-01 |

## §零 前置状态核实确认（派单前必填）

- 本单为**机制建设**（建「遗留登记 → 自动建票」的自动化），**不是**处理某张具体遗留单。
- 生产 `orchestrator/v1/state/legacy/` 当前为空，机制上线后对空目录安全（不得空跑报错或建票）。
- 三卡 `DS-DE-300` / `DS-QA-386` / `DS-QA-387` 停 `test-review` 等用户结案签字，与本单无关，禁动。

## §一 任务目标

把 `纲领/05 §十五.8` 的遗留单登记从「人工读登记再手工建票」升级为**自动建单机制**：

> 扫描 `orchestrator/v1/state/legacy/*.md` 遗留登记（字段：遗留单号 / 来源单 / 遗留项 / 验收命令 / 关闭条件 / 期限 / 承接角色）→ 字段齐全且未建过票的登记，自动在待办盘 `inbox/` 生成恰好 1 张可执行票（票面含上述七要素、标题标「遗留」）；重复扫描幂等不重复建票（幂等键落盘可查）；缺验收命令或任一必填字段的登记**不建票**并产生**明确报警记录**（stdout + 报警落盘，不静默）。超期扫描 `legacy_overdue` 保持不回归。

**接口契约（PM 锁定，供验收命令直调）**：

- 新增入口 `scripts/legacy_auto_issue.py`，CLI：
  `--once`（必选，单次扫描后退出）｜`--legacy-dir PATH`（默认 `orchestrator/v1/state/legacy`）｜`--queue-root PATH`（默认 `虚拟团队/流转/_queue`）｜`--alerts-file PATH`（默认 `orchestrator/v1/state/legacy_alerts.jsonl`）
- 解析：读 `<legacy-dir>/*.md`，按行解析 7 个必填字段（`- 字段：值` 形式，中英文冒号均容）；`遗留单号` 亦须出现在文件标题（`# …遗留…`）。
- 建票：对合格且未建过票的登记，在 `<queue-root>/inbox/` 生成票文件 `<遗留单号>.1.md`（**不覆盖**已存在票；命名/必填 front-matter 沿用 `scripts/queue_ticket.py` 待办盘票格式，含 `tid`/`role`/`stage`/`priority`/`attempt`/`created_at`，`role` 由「承接角色」映射：开发→dev、测试质量→qa、数据工程→de、架构→ar）；票体标题含「遗留」，正文含 来源单/遗留项/验收命令/关闭条件/期限/承接角色 6 字段。成功 stdout 一行 `ISSUED <遗留单号> -> <票路径>`。
- 幂等：幂等键**落盘可查**，落 `<queue-root>/_state/legacy_issued.jsonl`（每行 JSON 含 `legacy_id`/`ticket`/`at`）；命中已建键 → 不建票，stdout 一行 `SKIP_DUPLICATE <遗留单号>`。
- 报警：缺任一必填字段或 `验收命令` 为空 → 不建票，stdout 一行 `ALERT <文件名>: missing=<逗号分隔字段>`，并向 `<alerts-file>` 追加一行 JSON（含 `at`/`file`/`missing`）；扫描继续处理其余文件。
- 退出码：扫描正常完成（含存在 ALERT）**rc=0**；仅参数错误/IO 失败 rc≠0。扫描结束打印 `SUMMARY scanned=N issued=N skipped=N alerts=N` 一行。
- 安全：默认运行不得写生产库、不改登记件内容（只读登记）；生产 `legacy/` 为空时零建票、零报错。

## §二 范围与实现边界

- **交付文件（2 路径，锁边界）**：新增 `scripts/legacy_auto_issue.py`、新增 `tests/test_legacy_auto_issue.py`（测试用 `tmp_path` 沙箱，绝不触碰生产 `_queue/` 与生产 `state/`）。
- 如需在 `scripts/queue_monitor.py` 注册一键调用/看板告警，仅允许最小 diff（≤10 行，且不改变 `legacy_overdue` 既有行为与输出契约）；若不需要则零改动该文件。
- 不把 `legacy_auto_issue.py` 接入常驻 cron/timer（本单只做可 `--once` 调用的机制；调度接入另单，不扩 scope）。

## §三 验收门槛

### §三-A 正向门槛

- **A1（阻塞）**：字段齐全的遗留登记（隔离沙箱样本）扫描后自动生成**恰好 1 张** inbox 票；票面含 来源单/遗留项/验收命令/关闭条件/期限/承接角色，标题标「遗留」。
- **A2（阻塞）**：重复扫描幂等：同一登记再扫不重复建票；幂等键落盘可查（`<queue-root>/_state/legacy_issued.jsonl` 含该遗留单号）。
- **A3（阻塞）**：生产空登记目录安全干跑（`orchestrator/v1/state/legacy/` 当前仅 `.gitkeep`）→ 零建票、零报错、rc=0；且新增测试 `tests/test_legacy_auto_issue.py` 全过（覆盖 A1/A2/R1–R3 场景），既有 `legacy_overdue` 扫描行为不回归。

### §三-B 反例门槛（必填，≥3 条）

- **R1（阻塞，反例）**：缺 `验收命令` 的登记 → **不建票**，stdout 有 `ALERT` 且报警记录落盘（`<alerts-file>` JSON 行含 `验收命令` 缺失），不静默。
- **R2（阻塞，反例）**：缺任一必填字段（抽样：缺 `承接角色` 或缺 `期限` 或期限非法非 `YYYY-MM-DD`）→ **不建票**，stdout `ALERT` + 报警落盘。
- **R3（阻塞，反例）**：同目录好件 + 坏件混扫 → 好件恰好建 1 票、坏件 0 票并 ALERT（互不影响、不因坏件中断整批）；且沙箱扫描零接触生产 `_queue/` 与生产 `state/`（生产目录文件清单/票数前后不变）。

### §三-C 判据上限、验收命令清单、预算与澄清（05 §十五）

**判据上限**：阻塞判据 **6 条**（A1–A3 + R1–R3，反例计入阻塞数，=6 上限，未超限；单功能、不拆单）。

**判据分级与验收命令清单（逐条可执行原文，PM 亲跑用）**：

先建沙箱（PM/A1–R3 共用前置）：
```bash
T=$(mktemp -d); mkdir -p "$T/l" "$T/q"; printf '%s\n' '# 遗留：DS-DEV-999 示例' '- 遗留单号：DS-DEV-999' '- 来源单：DS-DEV-100（PM-0000）' '- 遗留项：示例证据行文更正' '- 验收命令：echo ok' '- 关闭条件：rc=0 且输出 ok' '- 期限：2027-01-08' '- 承接角色：开发' > "$T/l/legacy-dsdev999.md"
```

| 判据 | 级别 | 验收命令（可执行原文） | 期望 rc/输出 |
|---|---|---|---|
| A1 | 阻塞 | `.venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir "$T/l" --queue-root "$T/q" --alerts-file "$T/a.jsonl"; echo rc=$?; ls "$T/q/inbox/" 2>/dev/null \| wc -l; for k in 遗留 来源单 遗留项 验收命令 关闭条件 期限 承接角色; do grep -q "$k" "$T/q/inbox/DS-DEV-999.1.md" \|\| echo "MISS:$k"; done` | rc=0；stdout 含 `ISSUED DS-DEV-999` 与 `SUMMARY scanned=1 issued=1 skipped=0 alerts=0`；inbox 计数 `1`；无 `MISS:` 输出 |
| A2 | 阻塞 | 同一条目再扫一次：`.venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir "$T/l" --queue-root "$T/q" --alerts-file "$T/a.jsonl"; echo rc=$?; ls "$T/q/inbox/" \| wc -l; grep -c "DS-DEV-999" "$T/q/_state/legacy_issued.jsonl"` | rc=0；stdout 含 `SKIP_DUPLICATE DS-DEV-999`、`issued=0 skipped=1`；inbox 计数仍 `1`；幂等键文件命中计数 ≥1 |
| A3 | 阻塞 | `.venv/bin/python scripts/legacy_auto_issue.py --once --queue-root "$T/q3" --alerts-file "$T/a3.jsonl"; echo rc=$?; ls "$T/q3/inbox/" 2>/dev/null \| wc -l` 与 `.venv/bin/python -m pytest tests/test_legacy_auto_issue.py -q` | 干跑 rc=0、`issued=0`、inbox 计数 0；pytest rc=0（N passed，N≥4） |
| R1 | 阻塞 | `U=$(mktemp -d); mkdir -p "$U/l" "$U/q"; printf '%s\n' '# 遗留：DS-DEV-998 缺命令' '- 遗留单号：DS-DEV-998' '- 来源单：DS-DEV-100' '- 遗留项：缺验收命令' '- 关闭条件：rc=0' '- 期限：2027-01-08' '- 承接角色：开发' > "$U/l/bad.md"; .venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir "$U/l" --queue-root "$U/q" --alerts-file "$U/a.jsonl"; echo rc=$?; ls "$U/q/inbox/" 2>/dev/null \| wc -l; grep -c "验收命令" "$U/a.jsonl"` | rc=0；stdout 含 `ALERT` 且 `missing=` 含 `验收命令`；inbox 计数 `0`；alerts 文件命中计数 ≥1 |
| R2 | 阻塞 | `V=$(mktemp -d); mkdir -p "$V/l" "$V/q"; printf '%s\n' '# 遗留：DS-DEV-997 缺承接' '- 遗留单号：DS-DEV-997' '- 来源单：DS-DEV-100' '- 遗留项：缺承接角色' '- 验收命令：echo ok' '- 关闭条件：rc=0' '- 期限：2027-01-08' > "$V/l/bad2.md"; .venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir "$V/l" --queue-root "$V/q" --alerts-file "$V/a.jsonl"; echo rc=$?; ls "$V/q/inbox/" 2>/dev/null \| wc -l; grep -c "承接角色" "$V/a.jsonl"` | rc=0；stdout `ALERT` 且 `missing=` 含 `承接角色`；inbox 计数 `0`；alerts 命中计数 ≥1 |
| R3 | 阻塞 | `W=$(mktemp -d); mkdir -p "$W/l" "$W/q"; cp "$T/l/legacy-dsdev999.md" "$W/l/good.md"; printf '%s\n' '# 遗留：DS-DEV-996 缺命令' '- 遗留单号：DS-DEV-996' '- 来源单：DS-DEV-100' '- 遗留项：缺验收命令' '- 关闭条件：rc=0' '- 期限：2027-01-08' '- 承接角色：开发' > "$W/l/bad.md"; B=$(ls 虚拟团队/流转/_queue/inbox 2>/dev/null \| wc -l); .venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir "$W/l" --queue-root "$W/q" --alerts-file "$W/a.jsonl"; echo rc=$?; ls "$W/q/inbox/" \| wc -l; A=$(ls 虚拟团队/流转/_queue/inbox 2>/dev/null \| wc -l); echo prod_inbox=$B/$A` | rc=0；stdout `issued=1 skipped=0 alerts=1`；沙箱 inbox 计数 `1`（仅 DS-DEV-999）；`prod_inbox` 前后相等 |

> 注：R3 中 `cp` 命令以实际脚本为准，PM 亲跑时可拆成独立两步（先在同沙箱放入好/坏两件再扫）；核心期望 = 好件 1 票、坏件 0 票 + ALERT、生产 inbox 计数前后一致。

**预算字段（必填）**：

| 项 | 上限 | 超限处置 |
|---|---|---|
| token 预算 | 150 万 | 预计超限停报派单人：拆单/续预算/升级（05 §十五.6） |
| 时长预算（墙钟） | 2 小时 | 同上；长单改走 §十六 分段 |
| 失败升级 | 同单实质打回 2 次 | 停单报 PM 升级（05 §十五.5） |

**澄清通道**：判据字面不明或实现取舍存疑，先在交付件「澄清记录」写清按哪条口径实现并等 PM 粗评裁定；不得自行改判据级别或删判据。

## §四 结论分档

PASS（阻塞判据 A1–A3 / R1–R3 全过）/ PASS_WITH_CAVEAT / FAIL（阻塞不达 = 打回）。

## §五 执行约束

- 🐍 一切 Python 用 `.venv/bin/python`（禁裸 `python`/`python3`）；禁改系统 Python。
- 禁 `git add .`/`-A`；开发只交付不自行结案提交（patch 由 PM 结案入库）。
- 证据 `## Evidence Matrix`（七列，含 `解释器` 行 3.14.10，命令 `.venv/bin/python -V`）；三必答三字段字面在位（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`）。
- 禁写生产库 `data/fusiontrader.db`；禁改 `data/`、策略线文件；禁动三张 `test-review` 卡。
- 回退/删旧路径：本机制上线后，遗留单登记不再依赖人工抄写建票（旧手工流程在 `纲领/05 §十五.8` 措辞未变，本单不修改纲领；在交付件写明「机制入口 = `scripts/legacy_auto_issue.py --once`」）。

## §六 交付物与取证

- 交付件 `虚拟团队/流转/交付-DS-DEV-746-遗留单自动建单-开发.md`（含 `## Evidence Matrix`、三必答、亲跑命令+输出+rc）。
- `patch-DS-DEV-746-*.patch`（仅 `scripts/legacy_auto_issue.py`、`tests/test_legacy_auto_issue.py`，如改 queue_monitor 则含最小 diff）。
- 证据件 evidence/ 含各判据输出（A1–A3、R1–R3、pytest、`git diff --stat`、生产目录未变核验）。
- DONE 回执由 `queue_ticket.py seal` 生成（**禁预写 DONE**）；交付走 `outbox/DS-DEV-746.1/`。

## §七 零越权边界

只改本单 2 路径（+可选 queue_monitor 最小 diff）；不碰生产库/`data/`/策略线/他单在办目录；不接 cron；不改纲领/角色定义/索引任务表（索引由 PM 维护）。

## §八 依据

- `虚拟团队/纲领/05-公共条款.md` §十五.8（遗留单登记格式与机制）、§十五.3/§十五.4（判据分级/拆小单）；
- `虚拟团队/纲领/05-公共条款.md` §十二（形式件受理补齐）、§四/§五（红线）；
- `scripts/queue_monitor.py: legacy_overdue`（现有超期扫描）；`scripts/queue_ticket.py`（票格式与 `issue` 契约）；
- `scripts/dispatch_template.md` §三-A/B/C、§十。

## §十 Git 结案提交锁定

- **归属线**：系统线（结案人=PM；结案回合以结案时水位为准，预取 PM-1813 区间）。
- **预取编号**：本线当前最大 PM-1811；本单派单回合 PM-1812；结案回合计入结案时回合。
- **结案判据**：§三 六条阻塞判据全过（PM 亲跑）+ R11 独立复核通过。
- **交付物边界**：`scripts/legacy_auto_issue.py`（新增）、`tests/test_legacy_auto_issue.py`（新增），及本单流转件（交付件/派单/粗评/复核报告/patch/证据）；如需 `scripts/queue_monitor.py` 最小 diff 须在交付件列明并纳入。
- 开发只交付，不自行提交业务代码；PM 按双线结案流程逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2027-01-01 · PM-1812 · DS-DEV-746*
---

## §十一 返工指令（R11 DS-QA-388 结论 FAIL · attempt 2 · PM-1814）

> 触发：R11 DS-QA-388（#785）FAIL——阻塞 **R2**（期限非法未校验）+ 字面契约不符（C3/C4 stdout 格式）；其余 A1/A2/C5/C6/C8/C9/C10 已 PASS，**不动**。
> 最小范围：仅改 `scripts/legacy_auto_issue.py` 与 `tests/test_legacy_auto_issue.py`（两路径锁不变）；不改接口参数、不改票面七要素、不改幂等键路径/逻辑；返工 `outbox/DS-DEV-746.2/`（attempt=2，票 `DS-DEV-746.2`）重新 seal。

### 更正对照表（3 条）

| # | 原实现/交付 | 应改为 | 依据 |
|---|---|---|---|
| 1 | `期限` 任意字符串接受并建票（如「下周五」→ `ISSUED`） | **严格校验 `YYYY-MM-DD` 且为真实日历日期**（不接受 `下周五`/`2027-2-3`/`2027-13-40`）；非法 → **不建票**，stdout `ALERT <文件名>: missing=期限`（或 `invalid=期限`，按派单 §五 原 ALERT 约定即可，须含 `期限` 且 `missing=` 字段列出现 `期限`；PM 验收命令按 `missing=期限` 断言），并追加报警 JSONL（含 `期限`） | 派单 §三-B R2「缺任一必填字段（抽样：缺 `承接角色` 或缺 `期限` 或期限非法非 `YYYY-MM-DD`）→ 不建票，stdout `ALERT` + 报警落盘」 |
| 2 | stdout `ISSUED <票路径> legacy=<id>` | stdout **`ISSUED <遗留单号> -> <票路径>`**（严格字面，可后续附加其他字段） | 派单 §一 接口契约「成功 stdout 一行 `ISSUED <遗留单号> -> <票路径>`」 |
| 3 | stdout `SKIP_DUPLICATE <登记路径> ticket=<票>` | stdout **`SKIP_DUPLICATE <遗留单号>`**（严格字面，可后续附加其他字段） | 派单 §一 接口契约「命中已建键 → stdout 一行 `SKIP_DUPLICATE <遗留单号>`」 |

### 返工验收命令补充（R2b，与 §三-C R2 同判据）

```bash
U2=$(mktemp -d); mkdir -p "$U2/l" "$U2/q"; printf '%s\n' '# 遗留：DS-DEV-996 期限非法' '- 遗留单号：DS-DEV-996' '- 来源单：DS-DEV-100' '- 遗留项：期限非法' '- 验收命令：echo ok' '- 关闭条件：rc=0' '- 期限：下周五' '- 承接角色：开发' > "$U2/l/bad_date.md"; .venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir "$U2/l" --queue-root "$U2/q" --alerts-file "$U2/a.jsonl"; echo rc=$?; ls "$U2/q/inbox/" 2>/dev/null | wc -l; grep -c "期限" "$U2/a.jsonl"
```

**期望**：rc=0；stdout 含 `ALERT` 且 `missing=` 含 `期限`；inbox 计数 `0`；alerts 命中 `期限` ≥1。
同时复跑 §三-C 全表（A1 断言 stdout 含 `ISSUED DS-DEV-999 -> `、A2 断言 `SKIP_DUPLICATE DS-DEV-999`；R1/R2/R3 期望不变），`pytest tests/test_legacy_auto_issue.py -q` 需新增/更新用例覆盖上述 3 条且全过；`form_precheck` 5/5 + `evidence_precheck` rc=0。

*PM 返工指令 · 2027-01-01 · PM-1814 · DS-DEV-746 attempt 2*
