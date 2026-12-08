# 粗评 DS-DEV-078 · 最高级取回合主语归属修复（PM 受理检查 + 粗评）

> 受理检查见台账回合 PM-1138（索引 #594）；本粗评 = PM-1139 · 2026-12-08
> 交付件：`交付-DS-DEV-078-最高级取回合主语归属修复-开发.md`（首行 `# 交付：DS-DEV-078`）
> R11 另派：**DS-QA-240**，委托 `orchestrator/v1/state/todo/R11_DS-DEV-078.md`

## 一、受理检查（PM-1138 已过，此处复述结论）

| 项 | 结果 |
|---|---|
| 流程合规 | ✅ 派单 PM-1129（#594，P0）；台账 PM-1138 执行中推进；真独立开发会话（`sessions/dev/DONE_DS-DEV-078.md` 自落盘，v1bridge 校验通过） |
| 交付件齐全 | ✅ `sign_gate.validate_deliverable` = `(True, [])`；三必答（改了什么/怎么验收/未成交）+ 数据口径声明 + 指标来源声明齐全 |
| 执行方自证 | ✅ front-matter `task_id: DS-DEV-078 / stage: dev / role: dev` 与目录一致 |

## 二、粗评（PM 独立复验，不采信交付自述）

### §三-A 五项 —— PM 本机重跑，逐项复现

| 验收项 | 期望 | PM 实测 | 结论 |
|---|---|---|---|
| DS-DE-270 | evidence=4 / QA-202 | `evidence_level=4`，末判回合 QA-202；`peak_level` 仍 5（全量审计可见，不参与判定） | ✅ |
| DS-DE-271 | evidence=4 / QA-203 | `evidence_level=4`，末判回合 QA-203 | ✅ |
| DS-AR-070 | 仍 5 | `evidence_level=5`，末判回合 PM-1101（结案主语 = 070 本单） | ✅ 未回退 |
| 五张免 R11 单 | ok=true | `r11_exempt` 五单全 True（278 #575 / 059 #561 / 060 #562 / 267 #552 / 269 #554），evidence 均 5 | ✅ |
| DS-DEV-077 不回归 | 15/15 | `tests.test_three_read_078`(16) + `tests.test_three_read_077`(15) = **Ran 31, OK** | ✅ |

### §三-B 反例 —— 独立确认

| 反例 | PM 确认 |
|---|---|
| R1 取样不得落到 PM-998 | 实盘 `subject_rounds` 无 PM-998；`peak_level=5` 与 `evidence_level=4` 分离，语义正确（「他单结论不抬高本单」） |
| R2 271 不得凭空给 5 | `peak_level=4`，无 5 级主语 |
| R3 不凑绿灯 | 270/271 在索引未回退前仍 `ok=False`（索引 5 ≠ 证据 4）→ HOLD 保留，**代码未为通过而放宽规则** |
| R4 只改授权面 | 本单面 = `three_read.py`（+153/−11）+ `tests/test_three_read_078.py` + `tests/fixtures/dsdev078/`；台账/索引/`justified_exceptions.json`/`state_map.py` 无开发写入（台账的 M 为 PM 自身回合） |

### 判据实现核查（读码，非读自述）

- `subject_level(line, tid, round_id)` 为确定性文本函数：括号剥离 → 子句切分（`_split_clauses`，括号内分隔符不切）→ 逐子句主语集合 → 逐子句按 `LEVEL_PATTERNS` 取级；无正则外的语义推理、无外部服务，符合 R2。
- 与 DS-DEV-077 ② 的关系自洽：077 ② 解决「后续单顺带提及把最高级**拉低**」，本单解决「他单结论把本单**抬高**」，两者叠加后 `peak_level`（全量审计）与 `evidence_level`（判定用）分离 —— 该分离是本单最关键的正确性设计，PM 认可。
- 回合号归属（`_round_id`：`QA-202` ↔ `DS-QA-202`）保留「复核报告把结论写给复核对象」的既有写法覆盖，未破坏 077 行为（31 测全过佐证）。

## 三、粗评结论

**PASS**（§三-A 五项 + §三-B 四反例全部独立复现，判据实现合规，授权面零越界）。**粗评为 PM 自查，不采信为独立结论** —— 本单改判定层算法且影响全表 HOLD 判定，**R11 必派 DS-QA-240**（独立复核为结案前置）。

CAVEAT 2 项（不阻断，登记留痕）：
1. **270/271 仍 HOLD 属预期**：本单刻意不凑绿（R3），两单的 `index_regress` 须待 PM 执行三项收口 ②（索引 #555/#556 结案→复核通过）后消除，非缺陷。
2. **同工作区并行改动需归单核对**：`git diff` 中另有 `sign_gate.py`(+31)、`test_state_map.py`(+14)、`test_done_guard.py`(99 行改动)、`tests/test_accept_routing_079.py`、`tests/test_080_isolation_guard.py` —— 分属 **DS-DEV-079（Path A 受理类型分流）** 与 **DS-DEV-080（单测状态目录隔离）**，两单尚未交付 DONE 回执，与本单边界不重叠；R11 复核请按各自派单面分别核，勿混判。

*PM · 2026-12-08 · PM-1139 · 粗评 DS-DEV-078（R11 DS-QA-240 派单）*
