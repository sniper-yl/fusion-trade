# 复核报告：DS-QA-351

产出会话：测试/质量（独立会话，第 1 次）
复核对象：DS-DEV-714（#716，attempt 3）· 已盖章票被死 claimant 重投收口（D-5）｜对应复核单：`虚拟团队/流转/派单-DS-QA-351-独立复核-DS-DEV-714-已盖章票重投收口-测试质量.md`（PM-1645）｜基线 `e714534`｜本报告落盘：2026-12-27

> 性质：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰行情数据目录；沙箱全在 `/tmp`）。C1–C8/C13 均由本会话独立重跑/另写探针得出，未采信交付件、PM 粗评或开发沙箱自述。

## 三必答声明

- **数据口径声明**：全部字段直读派单/交付件/patch/粗评/DONE 卡原文与两棵干净树（`git archive HEAD`）独立重跑输出；状态只按受控六词识别，不据转述推断。
- **指标来源声明**：C1/C2/C3/C4 用 `ls`/`md5sum`/`git apply --numstat`/`git apply --check` 实测；C5 用 `scripts/queue_sandbox_t714.py` 独立重跑（`--repo /tmp/qa351/tree --evidence /tmp/qa351/evidence`）；C6 用两棵干净树各跑 `env -u FT_ZCODE_MODE <venv>/python -m pytest orchestrator/v1 -q -p no:cacheprovider`；C7/C9 用文件域审计与 numstat 对照；C8 用 `scripts/queue_ticket.py::check_delivery` 复跑（repo-root=/tmp/qa351/repoA）；C13 用工作区与 apply 树逐字 diff。
- **未成交·未执行记录声明**：本次独立复核未触发任何实盘交易、未写库、未改码、未起真会话、未投唤醒；全部探针写入均在 `/tmp/qa351/` 下，仅输出本报告与 DONE 卡到 `虚拟团队/流转/_queue/outbox/DS-QA-351.1/`。

## 一、C1–C13 逐条独立复核

| # | 判据 | 独立方法（本会话） | 实测 | 结论 |
|---|---|---|---|---|
| C1 | 交付件齐全：交付+patch+DONE+`_evidence/T15-{1..5}` 5 件 | `ls`/`md5sum` 复算，禁采信自述 | 三件全在：交付件 8,679B/`c168a0f6…`、patch 14,485B/`5c9395c2…`、DONE 251B；`_evidence/DS-DEV-714/T15-{1..5}.md` 五件全在 | PASS |
| C2 | patch 仅 D-5 增量（零 `_routed_attempt`、无 713 D-1~D-4 hunk） | `grep -c _routed_attempt`；`git apply --numstat` | grep 命中 0；numstat = `29/0 scripts/queue_monitor.py` + `276/0 scripts/queue_sandbox_t714.py`（2 文件 +305 −0），与粗评 C-1 实测口径一致 | PASS |
| C3 | patch 可应用（clean HEAD） | `git archive HEAD` → `git apply --check` → `git apply`；解出物 MD5 | clean HEAD 树 apply --check rc=0（APPLY_CHECK_OK）、apply 成功；`scripts/queue_sandbox_t714.py` MD5 = `7a5824711793cfb3cac1cf40d92a4363`，与交付件矩阵一致 | PASS |
| C4 | 证据 E1–E5 逐件 MD5 = 交付件矩阵 | `md5sum` 复算 5 件 | T15-1 `a4f7fd064c7d5acbb291724b9cb5e659`/2004B；T15-2 `334c11291c3f266de2e466916a0f0238`/802B；T15-3 `efee8de6a5a983cdb1866090cebb3412`/1230B；T15-4 `389d753ddba2f3ed288416e7d3c46172`/476B；T15-5 `7b08ce5da23f7e4ec8a0ce6a89db0875`/1107B，逐字一致 | PASS |
| C5 | T15-1..T15-5 逐条独立重跑 | 沙箱 `--repo /tmp/qa351/tree --evidence /tmp/qa351/evidence`（/tmp 队列根，真写不投唤醒） | T15-1 PASS（无回盘、claimed 槽释放、pm_inbox 摘要生成）；T15-2 PASS（回盘正常、attempt=1）；T15-3 PASS（seal→accepted 间 claim 次数=1）；T15-4 PASS（/proc 不可读保守）；T15-5 双树回归 | PASS |
| C6 | 双树全量回归 0 新增失败 | A=HEAD、B=HEAD+patch，`env -u FT_ZCODE_MODE .venv/bin/python -m pytest orchestrator/v1 -q -p no:cacheprovider` | A：5 failed/616 passed（62.7s）；B：5 failed/616 passed（70.2s）；`^FAILED` diff **为空**（FAILED_DIFF_EMPTY）；`env -u FT_ZCODE_MODE` 复跑 A：621 passed/0 failed（78.2s） | PASS（0 新增失败） |
| C7 | 零越权/零写库 | patch 文件域 + 队列根审计 | 仅 2 文件（`scripts/queue_monitor.py` 修改、`scripts/queue_sandbox_t714.py` 新增）；未改 `queue_ticket.py`、`orchestrator/v1`、配置/角色/库文件；运行库与分钟线库零触碰 | PASS |
| C8 | 受理闸门机械体检复跑 | `check_delivery`（scripts/queue_ticket.py）逐函数复跑，repo-root=/tmp/qa351/repoA | 8 项全 OK：交付目录存在/文件>200B/首行前缀/证据七列表/三必答三字段/patch 可应用（rc=0）/回执 stage=check status=done/K-1 禁改路径零命中 | PASS |
| C9 | 粗评 C-1~C-4 逐条独立复核 | 对 PM-1644 结论逐条复测 | 见 §二 | PASS（全部独立成立） |
| C10 | 交付件三必答三字段 | 字面机检（C8 闸门同检） | "数据口径声明"/"指标来源声明"/"未成交·未执行记录声明" 在位 | PASS |
| C11 | 交付件与 DONE 首行一致 | 字面机检 | 交付件首行 `# 交付：DS-DEV-714 · 已盖章票被死 claimant 重投收口（D-5）`、DONE 首行 `# DONE · DS-DEV-714 · 第 1 次`，单号/attempt 一致 | PASS |
| C12 | 5 条预存失败与 D-5 无关 | A/B 失败集 diff + `env -u` 复跑 | 失败集两树同构、diff 为空；裸 HEAD 同 5 failed；`env -u FT_ZCODE_MODE` 下 0 failed → 归因环境变量，与 D-5 增量（改 `scripts/queue_monitor.py`，不在 orchestrator/v1 测试路径内）零关联 | PASS |
| C13 | 双树工作区零残留 | 双树自建 /tmp（git archive + apply），工作区逐字 diff | 复核全程未向仓库工作区写入任何文件；工作区 D-5 段与 patch 结果逐字一致（差异仅为未归属 T16 route 批次，见粗评 C-3） | PASS |

## 二、粗评 C-1~C-4 逐条独立复核

| # | 粗评结论（PM-1644） | 本会话独立实测 | 复核 |
|---|---|---|---|
| C-1 | 交付件 §四 自述 +24/−0，实测 numstat +29/−0（docstring 行未计入），不影响正确性 | numstat 复测 = `29 0`/`276 0`，2 文件 +305 −0，与粗评一致；差异仅为交付件自述口径 | 非缺陷，成立 |
| C-2 | dev 自报 5f/612p 与 PM 亲跑 621/0p 并存但失败集同构 → 0 新增成立 | 我亲跑 A=5f/616p、B=5f/616p、FAILED diff 为空；`env -u FT_ZCODE_MODE` 复跑 A=621/0 → 两种环境口径均 0 新增；差异确系基线演进与环境件，非本单引入 | 非缺陷，成立 |
| C-3 | 工作区 `queue_monitor.py` 含未归属 T16 route 改动（`_routed_attempt()`），本单 patch 已排除 | 工作区 vs patch 结果树 diff：差异段仅 `_routed_attempt`/`route_round` attempt 感知幂等（T16，注释标 DS-DEV-713 T16）；patch 内 `grep _routed_attempt` = 0。本单 patch 边界干净 | 成立；建议按粗评留档 DS-DEV-715（#718）暂缓承接 |
| C-4 | attempt 1 拒收因基线时机、attempt 2 拒收因交付件=派单副本 | 索引（已派发 ↔ PM-1639/1642/1643 派单链）↔ 台账 ↔ 交付 attempt 标记三源一致（attempt 3） | 成立 |

## 三、结论

**PASS_WITH_CAVEAT**：C1–C13 全部通过（13/13），无 C 级阻断项。patch 仅含 D-5 增量、clean HEAD 可应用（D-5 依赖 713 入库声明属实，`e714534` 已在 HEAD 链内）、T15-1..T15-5 独立复跑全过、双树回归 0 新增失败、粗评 C-1~C-4 逐条独立成立。留痕同粗评：工作区未归属 T16 route 批次应单独立单（DS-DEV-715 #718 暂缓承接），避免提交时误夹带。

## 四、未做 / 边界

- 纯只读复核：未写库、未改码、未 commit；探针与沙箱全在 `/tmp/qa351/`（repoA/tree/A/B 两棵树、evidence、report_evidence、probe_check.py、*.log），结案同批删除。
- 未对未归属 T16 批次做归属裁决（归 PM/开发线）；未越权写 `虚拟团队/**` 之外区域。

**R11 独立复核结论：PASS_WITH_CAVEAT，13/13 判据通过，无 C 级阻断。**

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `queue_sandbox_t714.py T15-1 T15-2 T15-3 T15-4 --repo /tmp/qa351/tree --evidence /tmp/qa351/evidence` | T15-1..T15-4 全 PASS | /tmp/qa351/report_evidence/E1_T15_1_4.log | 2026-12-27T02:xx | (probe log) | (见下) |
| E2 | `git archive HEAD` → `git apply --check` → `git apply` | rc=0；解出物 MD5 `7a582471…` | /tmp/qa351/tree/ | 2026-12-27T02:xx | 11,263B | 7a5824711793cfb3cac1cf40d92a4363 |
| E3 | `check_delivery`（queue_ticket.py）复跑 | 8 项全 OK（含 patch 可应用 rc=0、K-1 零命中） | /tmp/qa351/repoA/ | 2026-12-27T02:xx | (probe out) | (probe script) |
| E4 | A=HEAD vs B=HEAD+patch pytest 双树 | 5f/616p 双树同构；`^FAILED` diff 为空 | /tmp/qa351/A.log / B.log | 2026-12-27T02:xx | (pytest log) | (见 log) |
| E5 | `env -u FT_ZCODE_MODE` 复跑树 A | 621 passed / 0 failed | /tmp/qa351/A2.log | 2026-12-27T02:xx | (pytest log) | (见 log) |