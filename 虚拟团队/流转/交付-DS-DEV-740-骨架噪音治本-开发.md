# 交付：DS-DEV-740 · 骨架噪音治本（三读读③命名兼容 + 待转发清单 action_for）· 开发

> **单号** DS-DEV-740（#769，系统线）｜**基线** `master@953a4c45`（G-4 三件取件指纹实核一致）｜**施工 worktree** `.worktrees/DS-DEV-740`（detached@953a4c45，隔离施工，未提交 git、未写台账/索引/流水）
> **产出会话声明**：本交付由开发角色按 `虚拟团队/流转/派单-DS-DEV-740-骨架噪音治本-开发.md` 独立施工；全部结论基于本 worktree 实跑与机出指纹，未代写 PM / R11 产出。
> **三必答**：
> - **数据口径声明**：本单为纯骨架代码整改，不写库、不碰 `data/`、不改票格式、不改 `纲领/`；两个目标文件（`orchestrator/v1/three_read.py`、`scripts/_pending_digest.py`）及新增单测全部在 `.worktrees/DS-DEV-740` 沙箱内改动与验证；`_pending_digest.py` 对 `state_map` 仅新增只读导入（运行时动态加 `sys.path`），无写库、无状态改写。
> - **指标来源声明**：无回测、无因子、无信号、无成交、无下单；指标仅为新增单测 16 passed、相关回归 84 passed / 4 subtests、真实 `advance --only SL-AR-041` 复现、真实 `_pending_digest --dry-run` 复现、G-4 3/3 实核、patch 对 clean HEAD `git apply --check` rc=0 与 5 交付文件实算 MD5。
> - **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。
> **结论**：C1–C4 PASS；C5 部分达成——「无报告」drift 已消除，但暴露**既有的** R11.1 亚秒时序倒挂（非本单引入，属证据判据/名单范畴），如实留待 PM 裁定，详见 §四。

## 一、改动清单（仅派单 §四 授权的两文件 + 新增单测）

| 文件 | 改动性质 | 要点 |
|---|---|---|
| `orchestrator/v1/three_read.py` | 读③ 产物采集 | 抽出 `_qa_order_of_report` / `_qa_order_of_dispatch` / `_report_entry` 三个纯函数；`read_artifacts` 在「按被审单号直接匹配」之外，新增「`派单-<QA号>-*<被审单号>*` 反解 QA 号补入 reports」路径（去重、仅收同含两号的复核派单），修复策略线 R11 报告按 QA 单号命名导致读③误判「无 复核报告」drift。原「直接匹配」路径与 R11 时序/污染字段口径保持不变。 |
| `scripts/_pending_digest.py` | 待转发清单动作判定 | `action_for` 新增：C2 按单号段 role 映射会话名（`ROLE_BY_SEGMENT`/`SESSION_LABEL`，无硬编码）；C3 查 `_queue/claimed/<role>/<tid>.*.md`，check/dev 已认领改出「等 DONE」；C4 inbox 分支用 `state_map` 兼容词表判兼容，兼容则不列「注册推进」。新增 `role_of`/`session_label`/`claimed_file`/`index_word`/`inbox_compatible` 五个只读 helper。 |
| `orchestrator/v1/tests/test_dev740_skeleton_noise.py` | 新增单测 | 覆盖 C1–C5 / R1–R4 共 16 例（见 §三 命令）。 |

## 二、逐项验收（派单 §三）

| 项 | 结果 | 证据 |
|---|---|---|
| C1 读③兼容 QA 单号命名 | PASS | `read_artifacts("SL-AR-041")` 真实 flow 返回 `reports` 1 条、`qa_order=SL-QA-147`；单测 `test_qa_named_report_reverse_lookup` 过。 |
| C2 action_for role 映射 | PASS | 单测 4 例：dev→开发会话 / qa→测试·质量会话 / ar→架构会话 / 无 PENDING 亦映射；`test_check_de_session_unchanged` 证 de→数据工程会话不变。 |
| C3 已认领检测 | PASS | 单测 `test_check_claimed_goes_wait_done`/`test_dev_claimed_goes_wait_done`：有 `claimed/dev/<tid>.1.md` → 「等 DONE」，非「转发 PENDING」。 |
| C4 inbox 兼容 | PASS | 单测 `test_inbox_compatible_silent`（SL-DEV-065 索引「暂缓」→ 动作「—」）；真实 `--dry-run` 复现中 SL-DEV-065 未再列「注册推进」。 |
| C5 零回归 / SL-AR-041 不再判 drift | **部分达成** | 相关回归 84 passed / 4 subtests；真实 `advance --only SL-AR-041` 的 drift 原因已由「读③ 无 复核报告」变为「R11.1 时序倒挂」——前者（本单目标）消除，后者为既有数据/名单问题（见 §四），未在本单授权内擅自改动。 |

## 三、复现命令（交付方实跑）

```bash
# 1) 新增单测（worktree 内）
.venv/bin/python -m pytest orchestrator/v1/tests/test_dev740_skeleton_noise.py -q
#   → 16 passed

# 2) 相关回归（three_read 全部 + pending + 新增）
.venv/bin/python -m pytest orchestrator/v1/tests/test_three_read_077.py \
    orchestrator/v1/tests/test_three_read_078.py \
    orchestrator/v1/tests/test_three_read_085_shorthand.py \
    orchestrator/v1/tests/test_three_read_344.py \
    orchestrator/v1/tests/test_pending.py \
    orchestrator/v1/tests/test_dev740_skeleton_noise.py -q
#   → 84 passed, 4 subtests passed

# 3) C1 真实 flow 直测
.venv/bin/python -c "import sys;sys.path.insert(0,'orchestrator/v1');import three_read;print(three_read.read_artifacts('SL-AR-041')['reports'])"
#   → 1 条：复核报告-SL-QA-147-…（qa_order=SL-QA-147）

# 4) C5 真实 advance 复现
.venv/bin/python orchestrator/v1/orchestrator.py advance --only SL-AR-041
#   → 修复前：HOLD 原因「读③ 索引「结案」但无 复核报告-*SL-AR-041*」
#   → 修复后：HOLD 原因转为「R11.1 时序倒挂未在豁免名单」（§四）

# 5) C4 真实待转发清单复现
.venv/bin/python scripts/_pending_digest.py --dry-run
#   → SL-DEV-065（inbox·索引「暂缓」）不再列「注册推进」；清单无硬编码「数据工程会话」
```

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 直读+check | read_artifacts 命中 QA 报告、reports=1 | orchestrator/v1/three_read.py | 1798642880 | 37995 | a22169797e4d91fdc8c23dabac9b9804 |
| E2 | dry-run | inbox 兼容不列注册推进、会话名按 role | scripts/_pending_digest.py | 1798642911 | 13814 | 42625e636b67c878e9a955a8e82aca25 |
| E3 | pytest | 新增单测 16 passed | orchestrator/v1/tests/test_dev740_skeleton_noise.py | 1798642933 | 8040 | 9562ae786482d4074a5c802f38e2846c |
| E4 | pytest | 相关回归 84 passed, 4 subtests | 虚拟团队/流转/_queue/outbox/DS-DEV-740.2/evidence-DS-DEV-740-tests.log | 1798643118 | 194 | 48073d0ed28d9021ef503e5b17cd5d8d |
| E5 | git diff | 三文件 patch，apply 干净基线 rc=0 | 虚拟团队/流转/_queue/outbox/DS-DEV-740.2/patch-DS-DEV-740-20261230.patch | 1798643129 | 17795 | 2ab3b76dfb78c3fda120e03a50af1722 |

> patch 应用状态：对 clean HEAD（`git archive 953a4c45`）`git apply --check` rc=0；反向 `--reverse --check` 对当前工作区 rc=0（patch 与改动一致）。patch 仅含 §一 三文件，不含 advance/dry-run 运行产物。

## 四、残余风险 / 待 PM 裁定（不伪造、不越权）

**R11.1 亚秒时序倒挂（既有，非本单引入）**：修复后 `SL-AR-041` 不再报「无 复核报告」，转而命中 `R11.1 时序倒挂未在豁免名单`。实测两证据件 mtime：

- `复核报告-SL-QA-147-…-测试质量.md` = `1798642785.459779`
- `派单-SL-QA-147-独立复核-SL-AR-041-…-测试质量.md` = `1798642785.885782`

报告比派单**早 0.43 秒**（同一秒、同批落盘），被 `order_timing` 的严格 `>=` 判为 `inverted`；且 `mtime_pollution.polluted=False`（报告 sha 与 git 首提一致、派单在 mtime 时点未跟踪），说明这是**同批重放/复制导致的亚秒级 mtime 假象**，非真实证据倒挂。旧代码因先命中「无报告」drift 而**掩盖**了此条，本单修 C1 后它才浮现。

- 本单**未改** `order_timing` 判据：R11.1 属证据完整性维度，放宽判据须 PM/QA 审慎；派单 C1 亦未授权。请 PM 裁定二选一：
  1. 在 `orchestrator/v1/config/justified_exceptions.json` 登记 SL-QA-147 豁免（数据侧处置）；或
  2. 另立单修 R11.1 时序容差（如按整秒或 ±2s 同批判 ok），本单不动。
- 本单 C1–C4 不受此残余影响；C5 的「无报告 drift 消除」目标已达成，仅 SL-AR-041 的整单 drift 仍因上述既有一条存在。

## 五、零越权边界（派单 §七）

- 未派 QA、未判 gate、未签放行、未执行结案评审。
- 未改 `data/`、`纲领/`、`queue_ticket.py`、`queue_monitor.py`；未碰 SL-454（另单）。
- 未提交业务代码：三个文件仅存在于 worktree 工作区，patch 待 PM 按双线结案逐文件点名提交。
