# 交付：DS-DEV-746 · 遗留单自动建单（attempt 2 返工：期限校验 + stdout 字面契约）

> 单号 DS-DEV-746（系统线 #784）｜承接角色：开发（dev）｜attempt 2（R11 DS-QA-388 FAIL 返工）
> 派单件：`虚拟团队/流转/派单-DS-DEV-746-遗留单自动建单-开发.md`
> 解释器：`.venv/bin/python` Python 3.14.10
> 返工依据：`虚拟团队/流转/复核报告-DS-QA-388-R11独立复核-DS-DEV-746-遗留单自动建单-测试质量.md`

## 一、返工修复对照（R11 FAIL → 已修）

| 阻塞判据 | attempt 1 问题 | attempt 2 修复 | 证据 |
|---|---|---|---|
| R2 期限校验 | `期限` 字段无格式校验，`下周五`/`2027/01/08` 等非法值仍建票 | 新增 `_valid_due()`：严格 `^\d{4}-\d{2}-\d{2}$` 且 `date.fromisoformat` 合法日历日；非法 → 不建票 + `ALERT <文件名>: missing=期限` + 报警落盘，其余文件继续 | E8 / E9 / E4 |
| stdout 字面契约 | `ISSUED <票路径> legacy=<单号>`、`SKIP_DUPLICATE <文件路径> ticket=…` 与契约不符 | 改为逐字契约：`ISSUED <遗留单号> -> <票路径>`、`SKIP_DUPLICATE <遗留单号>` | E1（含 rerun）/ E9 |
| ALERT 文件名口径 | 输出绝对路径而非文件名 | 改为 `ALERT <文件名>: missing=<字段>`（`legacy_path.name`），报警落盘保留原 `file` 全路径 | E7 / E8 / E9 |
| 既有 legacy_overdue 不回归 | 未单测 | 新增无回归用例：过期 1 / 未来 1 → `overdue=1 total=2`；pytest 全绿 | E2 / E4 |

## 二、实现要点（沿用 attempt 1 + 返工）

- `scripts/legacy_auto_issue.py`：CLI 与派单 §一 接口契约一致（`--once` 必选、`--legacy-dir` 默认 `orchestrator/v1/state/legacy`、`--queue-root` 默认 `虚拟团队/流转/_queue`、`--alerts-file` 默认 `orchestrator/v1/state/legacy_alerts.jsonl`）。
- 七要素解析（`- 字段：值`，中英文冒号）、标题须含「遗留」与遗留单号；合格且未建过票 → `inbox/<遗留单号>.1.md`（不覆盖），front-matter 复用 `queue_ticket.make_ticket_fm`，正文含七要素。
- 幂等台账 `<queue-root>/_state/legacy_issued.jsonl` 追加 `{legacy_id, ticket, at}`；命中 → `SKIP_DUPLICATE <遗留单号>`。
- 缺任一必填字段 / 验收命令为空 / 期限非合法 `YYYY-MM-DD` → `ALERT <文件名>: missing=<字段>` + 报警 JSON 行 `{at,file,legacy_id,missing}`，不建票，其余文件继续；收尾 `SUMMARY scanned=N issued=N skipped=N alerts=N`，正常 rc=0，参数/目录错 rc=2。

## 三、验收结果

| 项 | 结果 | 证据 |
|---|---|---|
| A1 齐全正向 | ✅ `ISSUED LEG-746-001 -> …/inbox/LEG-746-001.1.md`；SUMMARY 1/1/0/0 rc=0；票面七要素齐、标题含「遗留」、台账 1 行；再跑 `SKIP_DUPLICATE LEG-746-001`、SUMMARY 1/0/1/0、票仍 1 张 | E1 |
| A2 超期扫描不回归 | ✅ `legacy_overdue` 实跑 `overdue=1 total=2` rc=0 | E2 |
| A3 默认路径空跑 | ✅ 生产遗留目录空 → SUMMARY 0/0/0/0 rc=0；生产 inbox 0、沙箱 inbox 0 | E3 |
| R1 缺验收命令 | ✅ `ALERT LEG-746-R1.md: missing=验收命令`，alerts=1，inbox 空，rc=0 | E7 |
| R2 期限非法 | ✅ 期限=`下周五` → `ALERT LEG-746-R2.md: missing=期限`，无票，alerts=1，rc=0（另 `2027/01/08`、`2027-02-30`、`20270201` 参数化用例均过） | E8 / E4 |
| R3 混扫隔离 | ✅ 2 齐 1 非法期限 → 出票 R3a/R3b 两张，`ALERT C.md: missing=期限`，SUMMARY 3/2/0/1 rc=0 | E9 |
| 单测 | ✅ 11 passed | E4 |
| patch 可应用 | ✅ 基线 6d25d1de 干净树 `git apply --check` rc=0；numstat 248+/0−、210+/0− | E6 |

## 四、三必答

- **数据口径声明**：本单只读遗留登记 Markdown 与待办盘文本，不读生产库、不写库、不跑 SQL、无全表扫；所有写入均在 `/tmp` 沙箱 `--queue-root`，生产 `inbox/claimed/outbox/pm_inbox` 零写入。
- **指标来源声明**：本单不含行情/因子指标计算，无 IC/RankIC/收益口径；判据全部来自脚本 stdout、票文本、报警文件与 pytest 输出。
- **未成交·未执行记录声明**：本单不涉交易执行，无成交/委托记录；未执行任何 screen / 回测 / 入库任务。

## 五、遗留 / 风险

- 遗留单号若不符合 `<线>-<角色>-<号>` 三段约定（如 `LEG-746-001`），`queue_ticket.issue` 的 `role_from_tid` 不适用；票面 role 由七要素映射写入，`claim --role dev` 按 front-matter role 认领（用例已覆盖）。属机制边界，未改既有 issue 逻辑。
- 期限按公历 `YYYY-MM-DD` 严格校验；若上游登记写「YYYY/MM/DD」或自然语言将直接报警不建票（符合 R2 预期）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | Python 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E0_interpreter.txt | 1798796164 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
| E1 | `.venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir /tmp/dsdev746b2/a1/legacy --queue-root /tmp/dsdev746b2/a1/qroot --alerts-file /tmp/dsdev746b2/a1/alerts.jsonl` | `ISSUED LEG-746-001 -> …/inbox/LEG-746-001.1.md`，SUMMARY scanned=1 issued=1 skipped=0 alerts=0，rc=0；再跑 `SKIP_DUPLICATE LEG-746-001`，SUMMARY 1/0/1/0，rerun_rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E1_a1_issue.txt | 1798796155 | 836 | 98dcf928c4bbb4aaf2422ec3743aaf24 |
| E2 | `.venv/bin/python -c "…legacy_overdue(Queue(...), now=...)"` | overdue=1 total=2，rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E2_overdue_regression.txt | 1798796168 | 23 | ac615cb8007c7d0192fc5a6d01f634c0 |
| E3 | `.venv/bin/python scripts/legacy_auto_issue.py --once --queue-root /tmp/dsdev746b2/a3/qroot --alerts-file /tmp/dsdev746b2/a3/alerts.jsonl` | SUMMARY scanned=0 issued=0 skipped=0 alerts=0，rc=0；生产 inbox 0、沙箱 inbox 0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E3_default_dir.txt | 1798796161 | 102 | 2b760710e970727687e92ba6745028ef |
| E4 | `.venv/bin/python -m pytest tests/test_legacy_auto_issue.py -q` | 11 passed，rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E4_pytest.txt | 1798796164 | 104 | f66f56946c24b7a298cee8e8bd56b60d |
| E5 | `git status --short -- scripts/legacy_auto_issue.py tests/test_legacy_auto_issue.py` | 两文件 `??`（仅本单新增），rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E5_git_status.txt | 1798796164 | 72 | 3b891a616da639736cb9b946d5805aa8 |
| E6 | `git apply --check …patch-DS-DEV-746-legacy-auto-issue.patch`（基线 6d25d1de 干净树） | apply_check_rc=0；numstat 248+/0−、210+/0−，rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E6_patch_apply_check.txt | 1798796175 | 95 | cea565ccf3c412444241836d4038d59b |
| E7 | `.venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir /tmp/dsdev746b2/r1/legacy --queue-root /tmp/dsdev746b2/r1/qroot --alerts-file /tmp/dsdev746b2/r1/alerts.jsonl` | `ALERT LEG-746-R1.md: missing=验收命令`，SUMMARY 1/0/0/1，inbox 空，报警 JSON missing=["验收命令"]，rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E_r1.txt | 1798796155 | 265 | 07916a5fd6414c2cec1f993dea19f162 |
| E8 | `.venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir /tmp/dsdev746b2/r2/legacy --queue-root /tmp/dsdev746b2/r2/qroot --alerts-file /tmp/dsdev746b2/r2/alerts.jsonl` | 期限=下周五：`ALERT LEG-746-R2.md: missing=期限`，SUMMARY 1/0/0/1，inbox 空，报警 JSON missing=["期限"]，rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E_r2.txt | 1798796155 | 253 | 3bb0e75f7def0bb12c0e49c55e9c33cb |
| E9 | `.venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir /tmp/dsdev746b2/r3/legacy --queue-root /tmp/dsdev746b2/r3/qroot --alerts-file /tmp/dsdev746b2/r3/alerts.jsonl` | 混扫 3 件：ISSUED LEG-746-R3a/R3b 两张，`ALERT C.md: missing=期限`，SUMMARY 3/2/0/1，rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-746.2/_evidence/E_r3.txt | 1798796155 | 410 | 33d32b454a87490e6426cca5dab0a364 |

## 六、复现命令

```
.venv/bin/python -m pytest tests/test_legacy_auto_issue.py -q
.venv/bin/python scripts/legacy_auto_issue.py --once --legacy-dir <登记目录> --queue-root <沙箱> --alerts-file <报警文件>
```