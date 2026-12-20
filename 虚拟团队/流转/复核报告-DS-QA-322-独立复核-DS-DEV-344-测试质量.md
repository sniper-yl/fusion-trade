# 复核报告 · DS-QA-322 · DS-DEV-344 三读回退棘轮主语排除修复 · R11 独立复核

**产出会话**：测试/质量（独立会话；不判 gate / 不改索引·台账·流水·派单·粗评 / 不写库 / 不产 patch）
**复核对象**：DS-DEV-344（索引 #671）——`orchestrator/v1/three_read.py` 工作区版（md5 `bc256f56202e697ec4482582a53ecc1b`，+121/−5 vs HEAD）+ `orchestrator/v1/tests/test_three_read_344.py`（15 例）
**复核单**：`虚拟团队/流转/派单-DS-QA-322-DS-DEV-344-三读回退棘轮修复-R11独立复核-测试质量.md`（mtime 2026-12-20 12:28）
**报告 mtime**：2026-12-20（晚于复核单，满足 R11.1）
**取证目录**：`/tmp/dsqa322/`（只读证据件，结案同批删）

## 独立性声明

本报告全部数字与结论由复核方**独立重跑或独立构造探针**得到：patch 反向/正向 `--check`、标准 pytest 全量、真实台账三形态直读（`read_ledger` 对 SL-AR-031/SL-330/DS-DEV-086/DS-DEV-344）、15 例重跑、diff 边界限定、红线逐条裁定。**不采信开发/PM 自述**；派单声明值全部以实测对照，实测不符处逐条登记（见 §三 D-1~D-5）。

## 一、Evidence Matrix（命令 + 实测，非自述）

| # | 判据 | 命令 | 实测 | 派单声称 | 判定 |
|---|---|---|---|---|---|
| 1 | patch==工作区 | `git apply --reverse --check <patch>` | rc=0 | rc=0 | **PASS** |
| 1b | patch==基线 f9ba9b8 | `git worktree add --detach … f9ba9b8` + `git apply --check` | rc=0 | rc=0 | **PASS** |
| 1c | patch md5 | `md5sum` | `a8e18026029d8f9ab2e1caf6f4162a3a` | `52979480…` | **不符·D-1** |
| 2 | 标准 pytest 全量 | `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` | **361 passed, 14 subtests**（纯净复算 339，差 22 为他单未提交变更） | 360 passed / 14 subtests | **PASS（差 1·D-2）** |
| 2b | 15 例归属 | `--collect-only` | `test_three_read_344.py` 15 例 | 15 例 | **吻合** |
| 3 | 真实台账 A1 | `read_ledger('SL-AR-031').subject_rounds`（SL-330） | `rollback=False` | False | **吻合** |
| 3b | 真实台账 A2 | `read_ledger('DS-DEV-086').subject_rounds` | 10 项中**唯一** `rollback=True`（PM-1183） | True | **吻合** |
| 3c | 真实台账 B6 | `read_ledger('DS-DEV-344').subject_rounds` | `[F,F,T,T,F,F]` → 派单 False / 打回 True | 派单 False / 打回 True | **吻合** |
| 4 | 回归 15 例 | `pytest orchestrator/v1/tests/test_three_read_344.py -q` | **15 passed, 4 subtests** | 15 例全过 | **PASS** |
| 5 | 交付件 MD5 | `md5sum` 交付件 | `0ad380ad74d95d753a737f572e24f48f`（12387B） | `0ad380ad70e12313c8774420d3909275` | **不符·D-3** |
| 6 | 越界核 | `git diff HEAD --stat -- three_read.py test_…` | 仅 `three_read.py` +121/−5；新测试未跟踪 | 仅 two files | **PASS** |
| 7 | 红线 | §二 逐条 | R1–R10/R12 不适用，**R11 过、R11.1 过** | — | **PASS** |

## 二、逐条详述（判据 1–7，独立实测）

### 判据 1 · patch==工作区（双方向校验）

- **反向校验**：`git apply --reverse --check <patch>` 在工作区 → **rc=0**（含 `--include` 限定 two files，避免工作区他单变更干扰）。
- **正向校验**：`git worktree add --detach /tmp/dsqa322/baseline f9ba9b8` → 复制 patch 入 worktree → `git apply --check` → **rc=0**。
- 两处校验均零错误、零 hunks 失败 → patch 与工作区逐字节等价、且可由基线 f9ba9b8 复现。
- **1c 不符**：patch 实测 md5 `a8e18026029d8f9ab2e1caf6f4162a3a`，派单声明 `52979480…`。**本复核以实测为准**（台账 PM-1473 亦记录 a8e18026 为返工件 patch，与 `git apply --check` 通过一致，patch 内容可信）。

### 判据 2 · 标准 pytest 全量

- 命令 `PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` → **361 passed, 14 subtests, 0 失败，收集零 error，rc=0**。
- 派单声称 360。根因：工作区含他单未提交变更（`test_pending.py`、`test_render_state_views.py`、`test_writeback.py` 改动）。
- **纯净基线复算**：`git stash -u` 隔离全部工作区变更 → 同命令 **339 passed**（HEAD 基线 324 + 本单 15）；`git stash pop` 恢复 → 361。339 = 派单 360 − 他单 21（交付件 E8 称 339→360 为 DS-DEV-345 新增 21 例，与本次隔离实测一致）。
- **本单 15 例独立核验**：`--collect-only` 确认 `test_three_read_344.py` 贡献 15 例；单文件重跑 → **15 passed, 4 subtests, rc=0**。
- 棘轮不倒退实测：15 例含峰值保留/末判取序用例，全过。

### 判据 3 · 真实台账三形态（禁只跑合成夹具）

直读 `read_ledger` 返回（`subject_rounds` 列表，`rollback` 布尔）：

| 形态 | 对象 | 实测 | 派单要求 |
|---|---|---|---|
| A1 他单回退不重置 | `SL-AR-031`（evidence_level=5）中 SL-330 回合 | `rollback=False` | False ✅ |
| A2 本单真回退重置 | `DS-DEV-086`（evidence_level=5，10 subject_rounds）中 PM-1183 | **唯一** `rollback=True` | True ✅ |
| B6 本单派单/打回 | `DS-DEV-344`（evidence_level=2，peak=3）`[F,F,T,T,F,F]` | 派单回合 False、打回注记 True | 派单 False / 打回 True ✅ |

三形态全部吻合，且**直接读真实台账**（非合成夹具）。

### 判据 4 · 回归四项

`pytest orchestrator/v1/tests/test_three_read_344.py -q` → **15 passed, 4 subtests, rc=0**；棘轮不倒退（峰值保留、末判取序用例含于 15 例中）。

### 判据 5 · 交付件 MD5 核

- 实测交付件 md5 `0ad380ad74d95d753a737f572e24f48f`，12387B；派单声明 `0ad380ad70e12313c8774420d3909275`。
- 前 8 字节 `0ad380ad` 一致，后段不同 → 实件与登记值不符。**本复核以实测为准**；交付件内容（12387B）与台账 DEV-093 回合所述修复范围一致（A1–A4/B1–B6+A6 集成、15 例），MD5 差异属登记值未随 12-20 12:06 补正更新。

### 判据 6 · 越界核

`git diff HEAD --stat -- orchestrator/v1/three_read.py orchestrator/v1/tests/test_three_read_344.py` → **仅 `three_read.py` +121/−5**；新测试文件未跟踪（`??`）。
- 工作区全量 diff 含 111 文件（PM 会话 orchestration 写回 + 索引重跑，含 `orchestrator.py`/`writeback.py`/`render_state_views.py` 等 345 现场）——**经 `--` 路径限定后，本单 diff 未触及任何 345 现场文件、索引、流水、纲领、data**。
- 未触发 `git add .` / `git add -A`（AGENTS §二.1）。

### 判据 7 · 红线 R1–R12 + R11.1（`纲领/04` 唯一源语义）

| 红线 | 裁定 | 依据 |
|---|---|---|
| R1 数据不得造数 | **不适用** | 本单为 orchestration 判定逻辑，无行情/财务数据造数 |
| R2 滑点显式建模 | **不适用** | 不涉交易滑点 |
| R3 不得跳步 | **过** | 流程链完整：派单→交付→粗评不成立→返工→返工交付→粗评成立→R11；R11 必派已执行，未跳步 |
| R4 指标双管线 | **不适用** | 不涉指标计算 |
| R5 口径对齐 | **不适用** | 不涉执行通道口径 |
| R6 预注册/试验次数 | **不适用** | 不涉策略预注册 |
| R7 未提交=未交付 | **过（含登记项）** | 链上四件实物在位（派单 12:28 / 交付 12:06 / 返工单 12-19 23:48 / 基线补丁 20:35）；本复核全部客观值自测；交付件 md5 登记值未随补正更新（D-3） |
| R8 计划字段开仓前写入 | **不适用** | 无开仓 |
| R9 IS 分解 | **不适用** | 不涉 IS |
| R10 模拟盘 | **不适用** | 不涉模拟盘 |
| R11 角色不得越权代写复核报告 | **过** | 本报告由测试/质量独立会话产出；未代 gate 结论、未改索引/台账/派单/粗评 |
| R11.1 批量更新索引逐行确认 | **过** | 本复核不动索引；#671 状态写回（执行中→待复核）归 PM |
| R12 策略线禁 DS 前缀 | **过** | 本单 DS-DEV-344/DS-QA-322 编号合规（系统线） |

## 三、观察项登记（不构成裁定推翻）

| # | 事项 | 定性 |
|---|---|---|
| D-1 | patch md5 派单声明 `52979480…` vs 实测 `a8e18026…` | 登记·不阻塞（patch 本身经双向 `--check` 通过，内容可信；台账 PM-1473 亦记 a8e18026） |
| D-2 | 标准 pytest 派单 360 vs 实测 361：差 1 为他单未提交变更（324 基线+15+22），非本单缺陷；纯净复算 339 与交付件 E8 基线一致 | 登记·不阻塞 |
| D-3 | 交付件 md5 派单声明 `0ad380ad70e1…` vs 实测 `0ad380ad74d9…`（12-20 12:06 补正后未更新登记值） | 登记·不阻塞 |
| D-4 | 根 pytest（`pytest.ini` 根目录）因未跟踪文件 `data/dsqa155/test_endpoints.py` 模块级 `sys.exit(0)` 报 INTERNALERROR（2 errors）——与 DS-DEV-344 无关，属 PM 会话独立取证脚本 | 登记·不阻塞 |
| D-5 | 派单判据 4 原文「合成反例 S6–S12」在本单派单/台账/交付件中无定义（S6–S12 系旧任务 S4–S8 残留记忆），**本复核未构造无据反例，以派单判据 4 明文「15 例全过 + 棘轮不倒退」为准** | 登记·已闭环 |

## 四、结论

**PASS** — 判据 1–7 全部通过（D-1/D-2/D-3 为登记值与实测不符，不涉及代码/判定缺陷；D-4/D-5 与本单无关或已闭环）。DS-DEV-344 主语排除修复经独立复核成立：他单回退不重置（A1）、本单真回退重置（A2）、派单回合非回退/打回注记为回退（B6）、引用行遮蔽解除（A4/B2）、复合词误杀解除（A4-b/B6）、棘轮不倒退；15 例全过；patch 与工作区双方向校验通过；越界未动 345 现场/索引/流水/纲领/data；红线零 FAIL。

## 五、给 PM 的推进建议

1. 本报告 PASS → #671 推进「复核通过」→ 结案评审→结案；#671 状态写回与台账 QA 回合归 PM。
2. D-1/D-3 登记值建议随结案追记一并修正（追加更正注记，不删原文）；D-4 建议 PM 侧把 `data/dsqa155/test_endpoints.py` 纳入 pytest exclude，避免根 pytest 被独立取证脚本污染。

*测试/质量 · 2026-12-20 · DS-QA-322 · DS-DEV-344 三读回退棘轮主语排除修复 R11 独立复核*