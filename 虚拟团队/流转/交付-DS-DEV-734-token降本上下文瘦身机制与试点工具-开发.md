# 交付：DS-DEV-734 token 降本（一）上下文瘦身机制与试点工具

任务对应：DS-DEV-734
线别：系统线
施工基线：master@17173240（worktree `.worktrees/DS-DEV-734`，G-4 基线指纹 3/3 PASS）
改了什么：新增 `scripts/form_precheck.py`、`scripts/context_budget_check.py`、`scripts/token_usage_report.py` + 3 个测试文件；`虚拟团队/agents/tester.md` 由 7,421B/107 行瘦身至 2,021B/29 行（≤1/3）。
怎么验收：
1. `.venv/bin/python scripts/form_precheck.py --delivery <交付件> --patch <patch>` → 五项全过 rc=0
2. `.venv/bin/python scripts/context_budget_check.py --dispatch <派单>` / `--lines` / `--ratio 0.33 --baseline 7421`
3. `.venv/bin/python scripts/token_usage_report.py --compare <before.json> <after.json> --gate 0.30`
4. `.venv/bin/python -m pytest orchestrator/v1/tests/test_form_precheck.py orchestrator/v1/tests/test_context_budget_check.py orchestrator/v1/tests/test_token_usage_report.py`
自查结果：C1–C6 全过 + R1–R5 全拒（见 Evidence Matrix E1–E5）；3 测试 28 passed。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c "import sys;print(sys.version)"` | `3.14.10`（7 个新脚本/测试同一解释器） | `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/evidence/E5_pytest.txt` | 1798588317 | 411 | 8462c4ab6abdb8d714d2509a08e17a20 |
| E1 | `.venv/bin/python scripts/form_precheck.py --delivery <5 组 fixture> --patch <2 组 patch>` | 正向 5/5 PASS rc=0；缺标题/缺三必答/版本≠3.14.10/patch 无新增/路径越界各 rc=1；R1(###/括号)、R2(仅改存量)、R3(绝对/上级路径段) 各 rc=1 | `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/evidence/E1_form_precheck.txt` | 1798588290 | 5184 | 98479c25ff79c08ed628ae9a914ac84d |
| E2 | `.venv/bin/python scripts/context_budget_check.py --dispatch/--lines/--ratio/--fingerprint-tid` | model_tier 缺失/非法/无节各 rc=1；合法派单 rc=0；--lines 列 7 份；瘦身后 2021B≤2448B PASS、瘦身前 7421B FAIL；指纹核调 fingerprint_check.py rc=0 | `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/evidence/E2_context_budget.txt` | 1798588297 | 1600 | 063cb46e1481b96120a38eeb168a7985 |
| E3 | `.venv/bin/python scripts/token_usage_report.py --oneshot-dir/--compare/--gate` | 解析 DS-QA-341 13,933,374 in、DS-QA-343 2,956,007 in；gate 0.30 降幅 0.30 PASS、0.29 FAIL；R4 角色/阶段/单号混算与缺 usage 各 rc=2 | `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/evidence/E3_token_usage.txt` | 1798588303 | 1423 | 01c093f68a574aefc4cf9860805c67c3 |
| E4 | `wc -c/-l + grep 红线/四段/指针` | 2021B≤2473 PASS、29 行≤35 PASS；身份/职责/硬规矩/每回合产出四段在；R1–R12+R11.1 字面全在；必读指针含 `纲领/` 3 处 | `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/evidence/E4_tester_slim.txt` | 1798588307 | 1254 | 7dfe0d65f5b023970002ac73eadece14 |
| E5 | `.venv/bin/python -m pytest test_form_precheck.py test_context_budget_check.py test_token_usage_report.py -q` | 28 passed；三脚本 --help 均 rc=0 | `虚拟团队/流转/_queue/outbox/DS-DEV-734.2/evidence/E5_pytest.txt` | 1798588317 | 411 | 8462c4ab6abdb8d714d2509a08e17a20 |

## C1–C6 / R1–R5 逐项对照

- **C1 form_precheck 五检齐备**：精确标题 / 解释器行（复用 `scripts/interpreter_version_check.py`，版本精确 3.14.10）/ 三必答三字段 / patch 含新增文件 / 路径不越仓库根，各缺项 rc=1、全过 rc=0。见 E1。
- **C2 context_budget_check**：`model_tier` 缺失或非法 → rc≠0；无「执行所需上下文」节 → rc≠0；`--lines` 列 7 份；`--ratio 0.33 --baseline 7421` 瘦身后 PASS、瘦身前 FAIL。见 E2。
- **C3 token_usage_report**：解析既有 oneshot 日志（DS-QA-341 / DS-QA-343 实值）输出表；`--gate 0.30` 0.30 PASS / 0.29 FAIL；无 usage 打印「无 usage 记录」不按 0。见 E3。
- **C4 tester.md 瘦身达标**：2,021B≤2,473B、29 行≤35；四段职责结构在；R1–R12+R11.1 字面全在；必读指针指向 `纲领/` 具体文件。见 E4。
- **C5 复用不重复建设**：form_precheck 调 `interpreter_version_check.check_deliverable_text`；context_budget_check 调 `fingerprint_check.py verify-dispatch`；三脚本 `--help` 均 rc=0、零新增第三方依赖。见 E2/E5。
- **C6 自测与形式件**：3 测试文件 28 passed；本交付件含精确 `## Evidence Matrix` 七列 + `解释器` 行 `3.14.10` + 三必答。见 E5。

**R1–R5 反例实跑（逐条拒）**：
- R1 `### Evidence Matrix` / `## Evidence Matrix（七列）` → 1/5 精确标题 FAIL rc=1。见 E1。
- R2 仅改存量文件的 patch → 4/5 patch 新增文件 FAIL rc=1。见 E1。
- R3 交付路径写主仓绝对路径（以 `/home/` 开头）或上级目录路径段（点号点号斜杠）→ 5/5 路径范围 FAIL rc=1。见 E1。
- R4 角色/阶段/单号混算、缺 usage 按 0 → 报「混算」/「无 usage 记录」rc=2，不给降幅数。见 E3。
- R5 删红线编号 / 删必读顺序整段 → E4 检查红线字面与必读指针，缺失即判不达标（本瘦身件全在，PASS）。

## 试点记录表模板（PM 派试点单后填）

| 试点单号 | 角色 | 阶段 | 改前 inputTokens | 改后 inputTokens | 降幅 | `--gate 0.30` 判定 | 采集命令 |
|---|---|---|---|---|---|---|---|
| <单号> | <角色> | <阶段> | <before.inputTokens> | <after.inputTokens> | <1-after/before> | <PASS/FAIL> | `.venv/bin/python scripts/token_usage_report.py --compare <before.json> <after.json> --gate 0.30` |

采集步骤：改前 `--extract <改前 log> --out before.json`；改后 `--extract <改后 log> --out after.json`；再 `--compare`。

## 三必答声明

数据口径声明：本单未动数据清洗/填充逻辑；仅新增机检脚本与测试、瘦身角色启动词，未写库、未改数据表。
指标来源声明：本单未动指标计算，盘后与实时指标来源不受影响（无 R4 触碰）。
未成交·未执行记录声明：本单不涉及回测或信号，无信号触发未成交/未执行情形。

## 遗留/风险

- 派单 §六写 `outbox/DS-DEV-734.1/`，本票为第 2 次领取（attempt=2），交付目录按 `queue_ticket.py` seal 口径落 `DS-DEV-734.2/`。
- `tester.md` 瘦身后 `injectAgentsMd` 等 front-matter 保留；其余 6 份启动词未动（试点只改测试质量角色，待 PM 验收后另立推广单）。
- 未改 `scripts/dispatch_template.md`、`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`config/`、`data/`（派单 §二 明令本单不得改）。
