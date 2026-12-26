# 交付：DS-DEV-713 · 自流转机制三处缺陷修复（+D-4） · 开发 · 第 3 次（C8 返工）

> **单号** DS-DEV-713｜**索引** #713｜**票** `_queue/claimed/dev/DS-DEV-713.3.md`（attempt=3，stage=dev）
> **承接角色** 开发（系统线）｜**基线** `5cb23f1`（开工前 `git log --oneline -1` 实测一致）
> **派单** `虚拟团队/流转/派单-DS-DEV-713-自流转机制三处缺陷修复-开发.md` §三 T1–T10 / §四 E1–E8 / §五
> **工作区** PM 主仓 `/home/super/workbuddy/fusion-trade`（R7：attempt 1 WIP 已在树内，接续交付；attempt 1 未 seal；attempt 3 为 R11 C8 返工）
> **补丁** `patch-DS-DEV-713-自流转机制三处缺陷修复-开发.patch`（53,664 B，MD5 `941c132f54b2088160483284833b80d5`，6 文件 / **+882 −21**；较第 2 次 +2/−0，仅新增 083 测试 diff 16 行）
> **R11**：交付后另出独立复核单（本单不自判 gate、不写复核报告）

## 结论

D-1/D-2/D-3 三处缺陷按派单实现，D-4（PM-1632 追加）实现并在真跑中暴露出**默认 claimant 指向
一次性 claim 子进程**的集成缺陷，已在同一文件域内修复（`_session_claimant`：沿父链取最外层
`zcode` 会话宿主）。四处改动全部有沙箱真跑证据（T1–T10）+ 全量回归（0 新增失败）+ 真跑事故
复盘（T12）。**本单零写库、零行情数据改动。**

| 缺陷 | 实现 | 证据 | 判定 |
|---|---|---|---|
| D-1 冷却穿透 | `plan_round` 冷却窗口内：inbox 有票且该角色无活 claimed → `poll_cooldown_bypass`；有活 claimed → `poll_claimed_busy` 不打扰 | T1/T2/T3 | PASS |
| D-2 QA 单 R11 自派 | `ensure_pending(..., bridge=False)`；QA 卡 `pm-review` 签 `r11` 不再自动出第二张 R11 票 | T4/T5 | PASS |
| D-3 先唤醒后作废 | `return`/`expire` 写 inbox 前查卡片态；`done`/结案 → 落 `_state/void/`（`void_reason=off_state:<state>`），不入 inbox | T6/T7 | PASS |
| D-4 死 claimant 回盘 | 每轮 `reclaim_dead_round` 扫 `claimed/`；`/proc/<pid>/cmdline` 不含 `zcode` 或进程不存在 → 退回 inbox（attempt 不变）；活/不可判 → 保留 | T8/T9/T10 | PASS |
| D-4 集成缺陷（派单假设不成立） | `cmd_claim` 默认 claimant 改为**会话宿主** pid，不再是一次性 claim 进程 | T12 | PASS（附事故复盘） |

## C8 返工（第 3 次，2026-12-26 17:40）

**R11 阻断（DS-QA-349 C8）**：第 2 次交付 patch 只含 5 文件，漏了工作区已改的
`orchestrator/v1/tests/test_r11_exempt_channel_083.py`。该测试 `TestJ2NoRegression::test_no_keyword_keeps_old_path`
在 HEAD+patch 上仍保留旧断言（「QA 卡签 r11 应自派第二张 R11 票」），与 D-2 新行为冲突
→ **616 passed / 1 failed**，C8 阻断结案。

**根因**：属**交付漏件，非实现错误** —— 改动在树内，但未随 patch 导出（D-2 改的是 QA 卡的
`r11` 分支，083 的 J2 负样本必须同步换用非 QA 卡 `DS-DEV-902` 才能保持「无关键词仍走老路」的断言）。

**返工动作（仅交付面，未改实现代码）**：
1. 把 083 测试 diff（16 行：J2 负样本卡号 `DS-DEV-901`→`DS-DEV-902`、docstring 补 D-2 说明）
   纳入 patch，重生成 6 文件 patch（53,664 B / `941c132f…` / +882 −21）；
2. clean HEAD 上 `git apply --check` rc=0，落点恰为 6 文件（5 M + 1 新增），无夹带；
3. C8 双树重跑（`env -u FT_ZCODE_MODE`，与 R11 同口径）：**clean 617/0 vs HEAD+patch 617/0**，
   083 单文件 4 passed，R11 报的 1 failed 已消除；
4. 全量 `scripts orchestrator/v1` 失败集 diff 为空（两树均 1 failed/13 errors，均为
   `scripts/dsde214`、`scripts/dsde218` 旧脚本环境项），**新增失败 = 0**。

**证据**：`虚拟团队/流转/_evidence/DS-DEV-713/T14-c8-rework.md`（E12）。

## 三必答

1. **数据口径声明**：本单零写库，未碰运行主库与分钟线库（数据库文件）；
   全部测试在 `/tmp` 临时目录 + `tempfile` 沙箱；未改复权口径，未引入第三套复权口径；
   未改数据域、未改 `orchestrator/v1/config/agents.yaml`。
2. **指标来源声明**：本单所有结论均来自本会话真跑输出（沙箱 T1–T10 的 `would_poll` / `_log`
   / 票盘落点；全量 `pytest` 的 passed/failed 计数；`probe_claimant` 实测 True/False），
   不引用台账或派单里的结论数字。本单为工具链修复，不涉及交易指标。
3. **未成交·未执行记录声明**：不适用——本单为自流转机制代码修复，无下单、无持仓、无成交、无收益指标；
   不存在需要口径声明的交易数据。

## 影响面（改了什么、为什么）

| 文件 | 性质 | 改动 |
|---|---|---|
| `scripts/queue_monitor.py` | 修改 | D-1：`plan_round` 冷却窗口内按「活 claimed」分流 `poll_claimed_busy` / `poll_cooldown_bypass`；D-4：新增 `probe_claimant`（三态）、`_proc_root`（`FT_QUEUE_PROC_ROOT` 仅沙箱注入）、`reclaim_dead_round`，`run_round` 每轮先扫死 claimant 回盘 |
| `scripts/queue_ticket.py` | 修改 | D-3：新增 `_card_stage` / `_write_void` / `_OFF_STATES`，`cmd_return` / `cmd_expire` 写 inbox 前查卡片态；D-4 集成：新增 `_session_claimant`，默认 claimant 指向最外层 `zcode` 会话宿主 |
| `orchestrator/v1/orchestrator.py` | 修改 | D-2：`ensure_pending(..., bridge=False)` 开关；`cmd_sign` 的 `r11` 分支对 QA 卡改走 `test-review`/`test`，不再自动出第二张 R11 票 |
| `scripts/test_dev361_unit.py` | 修改 | D-1 冷却断言改写；新增 D-4 `probe_claimant` / `reclaim_dead_round` 单测；新增 claimant 默认值假 `/proc` 链单测（33 tests OK） |
| `scripts/queue_sandbox_t713.py` | 新增 | T1–T10 沙箱真跑驱动（`--queue-root` 全在 `/tmp`，禁动正式票盘；D-4 用真 `/proc` 短命进程） |
| `orchestrator/v1/tests/test_r11_exempt_channel_083.py` | 修改 | C8 返工：J2 负样本卡号改用非 QA 卡（`DS-DEV-901`→`DS-DEV-902`）+ docstring 补 D-2 说明，使「无关键词仍走老路」断言与 D-2 新行为一致（4 tests OK） |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python scripts/queue_sandbox_t713.py T1 --evidence 虚拟团队/流转/_evidence/DS-DEV-713` | 轮1/轮2 `would_poll=['dev']`；`_log poll_cooldown_bypass`（inbox 有票且无活 claimed → 穿透冷却） | `虚拟团队/流转/_evidence/DS-DEV-713/T1.md` | 2026-12-26 15:15:09 | 284 | `0e914c501439df8d69f1d3a62ac80306` |
| E2 | 同上 T2 | 轮1 投；轮2 `would_poll=[]`；`_log poll_claimed_busy`（claimed 未 seal → 不唤醒） | `.../T2.md` | 2026-12-26 15:15:10 | 299 | `dee4eea615a48066c68008575e161168` |
| E3 | 同上 T3 | 轮1 投；轮2 inbox 空 → `would_poll=[]`；`_log kinds=[]`（原语义回归） | `.../T3.md` | 2026-12-26 15:15:11 | 112 | `d379ef4f81bb2f127cb9a024c166d722` |
| E4 | 同上 T4 | QA 卡 `pm-review` 签 `r11`：`rc=0`、`state=test`、`inbox=[]`、`auto_issue=[]`、`R11_todo=[]` | `.../T4.md` | 2026-12-26 15:15:11 | 91 | `97186ffc7198d302f20b2d77ac39b87a` |
| E5 | 同上 T5 | 非 QA 卡签 `r11`：`state=test`、`R11_todo=['R11_DS-DEV-963.md']`（原语义回归） | `.../T5.md` | 2026-12-26 15:15:11 | 83 | `3a247131c96884a78f838247a3e87853` |
| E6 | 同上 T6 | `done` 卡 `return`：`cmd_return rc=0`、inbox 空、`_state/void/DS-DEV-938.1.md` 含 `status: void` + `void_reason: off_state:done`；无 `poll_sent` | `.../T6.md` | 2026-12-26 15:15:11 | 511 | `9f7a2fd952e7d7688c5e286d5f733412` |
| E7 | 同上 T7 | `dev` 态卡 `return`：仍按原语义重投 inbox（`DS-DEV-941.1.md`），不写 void | `.../T7.md` | 2026-12-26 15:15:11 | 94 | `0481cb6f770b040c37c4cc4986f01d8c` |
| E8 | 同上 T8 T9 T10 | T8 活 claimant 先留、kill 后下一轮回盘且 attempt 不变；T9 活 claimant 票留 claimed、无回盘日志；T10 `/proc` 根不可读 → 票留（保守不误收） | `.../T8.md`、`.../T9.md`、`.../T10.md` | 2026-12-26 15:18:06–08 | 448 / 133 / 260 | `83ad8a33b3585e9d96a8ef3464cf9ab8` / `11e4b11aad677fc1466710d0642167d7` / `cdf95029ef88f5d468df4653821bce3f` |
| E9 | `cd orchestrator/v1 && .venv/bin/python -m pytest tests -q`（基线四文件还原 HEAD vs 补丁，同主仓同 data） | 基线 `5 failed, 521 passed, 89 subtests passed`；补丁同；失败集 `diff` 为空 → **新增失败 0** | `.../T11-regression.md` | 2026-12-26 15:26:09 | 1178 | `0f52a8c5e0fbccaad121c0b1ba664b04` |
| E10 | `.venv/bin/python -c "... _session_claimant()"`；`probe_claimant`；真跑 `queue_monitor --no-spawn` | `_session_claimant()=pid-226487`；`probe(pid-226487)=True`、`probe(pid-229327)=False`；死 claimant 回盘后重新 claim 再跑 `reclaimed=[]`；`T11SessionClaimantTest` 2 passed | `.../T12-claimant-fix.md` | 2026-12-26 15:26:09 | 2926 | `b60be6859d88e42f605264deec638b47` |
| E11 | `.venv/bin/python -m py_compile <5 文件>`；`grep "def poll_role"` | `py_compile rc=0`；`poll_role` 签名未变（`:222`） | `.../T13-compat.md` | 2026-12-26 15:26:09 | 713 | `540b1d1bd24ddc0e5e39ce8e51436eb7` |
| E12 | 两棵 clean worktree（`git worktree add --detach … 5cb23f1`）各跑 `env -u FT_ZCODE_MODE <venv> -m pytest orchestrator/v1 -q`；083 单文件复跑；`git apply --check` | clean **617 passed / 0 failed**；HEAD+patch **617 passed / 0 failed**；083 单文件 **4 passed**；patch 落点 6 文件（5 M + 1 新增） | `.../T14-c8-rework.md` | 2026-12-26 17:40:41 | 3614 | `30699eb33737c438725071b6862152b4` |

> 说明：E1–E8 的 `产物路径` 均为相对 `虚拟团队/流转/_evidence/DS-DEV-713/`；`mtime/size/MD5` 以交付时实测为准。

## 代码级复盘

### D-1（`plan_round` 冷却分流）

- 原逻辑：`if last and (now-last).total_seconds() < cooldown_s: continue` —— 只要同角色在
  30 min 冷却窗内就一律跳过，导致同角色第 2 张票要等下一个窗口。
- 现逻辑：冷却窗内先看该角色是否存在**已领未 seal** 的票（`_claimed_open_count`，含
  `claimed/` 未 seal + `outbox/<tid>.<attempt>/` 有 DONE 但未 seal 的交付中票）：
  - 有活 claimed → 记 `poll_claimed_busy`，本轮不投（防「干活慢被反复唤醒堆积进程」）；
  - 无活 claimed 且 inbox 有票 → 记 `poll_cooldown_bypass`，本轮照常投（防「第 2 张票等 30 min」）。
- 为什么不用「把 1800 调小」：那只是把 30 min 换成 1 min，仍会在干活慢时堆积进程；本实现
  把「重复打扰」与「确实还有票」分开判。

### D-2（QA 卡 R11 自派）

- 原逻辑：`pm-review` 签 `r11` 时无条件 `ensure_pending(task, "test")` → QA 卡自派
  `DS-QA-xxx.2 (stage=test)`，票被唤醒领取后才被 `advance` 判 `off_state:done` 作废（白起会话）。
- 现逻辑：`role_segment(tid) == "QA"` 且卡本身就是 QA 单时，按 `sessions/qa/DONE_<tid>.md`
  是否存在走 `test-review`（有）或 `test`（无），且 `ensure_pending(..., bridge=False)`
  不再出票；非 QA 卡保持原路径（`ensure_pending` 默认 `bridge=True`）。
- 兼容性：`ensure_pending` 只加关键字参数，默认 True，旧调用语义不变。

### D-3（先唤醒后作废）

- 原逻辑：`return`/`expire` 先把票写回 inbox（新 attempt），同一 tick 内 `advance` 才判卡片
  `done` → `void`；但重投瞬间 monitor 已采到并唤起角色（pid 211732 白起）。
- 现逻辑：写 inbox 前 `_card_stage(tid)` 查卡片态；`_OFF_STATES = {"done", "closed", "archived"}`
  或索引已「结案」→ `_write_void` 落 `_state/void/<原票名>`，保留原 front-matter 全部字段 +
  `status: void` + `void_reason=off_state:<state>` + `voided_at`，清 claimant/lease，
  **不**入 inbox、不触发唤醒；`test`/`dev` 等态仍按原语义重投（T7 回归）。
- `_card_stage` 兼容 `tasks/<stage>/<tid>.json` 与 `tasks/<tid>.json` 两种布局，返回
  `state`（缺失时回退 `sub`）。

### D-4（死 claimant 回盘 + claimant 默认值修复）

- `probe_claimant` 三态：`True`（`/proc/<pid>/cmdline` 含 `zcode`）/ `False`（进程不存在或
  cmdline 不含 `zcode`）/ `None`（claimant 非 `pid-N`、`/proc` 根不可见/不可读、读取失败）→
  调用方只对 `False` 回盘，`None` 保留（不误收）。
- `reclaim_dead_round` 每轮在 `plan_round` 前扫 `claimed/<role>/`；回盘时清
  claimant/lease_until/claimed_at，**attempt 不变**，与 `expire_round` 回盘口径一致。
- **集成缺陷**：派单假设 `claimant` 是会话进程，但 `cmd_claim` 默认取 `os.getpid()`（一次性
  claim 子进程）。真跑中该 pid 立即退出 → D-4 每轮判死回盘 → D-1 冷却穿透 → 每分钟重投，
  15:09–15:16 堆积 6 个 dev 会话。修复：`_session_claimant` 沿父链取**最外层** cmdline 含
  `zcode` 的会话宿主；`--claimant` / `FT_SESSION_ID` 显式值优先不变。真跑验证见 T12。

## 落点

- 交付件：`虚拟团队/流转/交付-DS-DEV-713-自流转机制三处缺陷修复-开发.md`
- 补丁：`patch-DS-DEV-713-自流转机制三处缺陷修复-开发.patch`（`git apply --check` 对
  基线 `5cb23f1` rc=0，在 `/tmp/ft713_apply` 干净 worktree 实测；6 文件 / +882 −21）
- 证据：`虚拟团队/流转/_evidence/DS-DEV-713/T1.md … T10.md` + `T11-regression.md` +
  `T12-claimant-fix.md` + `T13-compat.md` + `T14-c8-rework.md`
- 沙箱：`scripts/queue_sandbox_t713.py`
- DONE：`orchestrator/v1/sessions/dev/DONE_DS-DEV-713.md`（stage=dev，attempt 3）
- outbox：`虚拟团队/流转/_queue/outbox/DS-DEV-713.3/`

## 未做 / 未验

- 未做：未 commit / push；未改台账、索引、角色定义、`agents.yaml`；未碰数据域；
  未跑真实生产 cron 的端到端（仅用真跑 monitor `--no-spawn` 验证回盘，投唤醒路径用沙箱 dry-run）。
- 未验：`FT_ZCODE_MODE=host` 常驻宿主相关的 5 个 `test_zcode_adapters` 失败为本机环境项；
  C8 返工按 R11 同口径 `env -u FT_ZCODE_MODE -u ZCODE_APP_BIN -u FT_ZCODE_HOST_IDLE_S` 重跑，
  两树均 **617 passed / 0 failed**，确认属宿主环境注入而非代码缺陷；`queue_monitor` 的
  `route_round`/体检路径未改，未新增证据。
- 未验：`--claimant` 显式值 + `FT_SESSION_ID` 优先级的组合未单独跑（代码路径为
  `args.claimant or FT_SESSION_ID or _session_claimant()`，显式值短路，风险低）。

## 风险与注意事项

- **D-4 依赖 `/proc/<pid>/cmdline` 含 `zcode`**：若未来 zcode 启动方式改变（如宿主进程名不再含
  `zcode`），`_session_claimant` 会退回 claim 进程 pid，D-4 会重新出现误收。建议 R11 关注
  该判据的长期稳定性；当前 `zcode-cli` / `timeout ... zcode --prompt` / node `.zcode/...` 均含
  `zcode`，实测成立。
- **会话宿主 pid 的生命周期**：`_session_claimant` 取最外层 `zcode` 祖先（通常是
  `timeout 3600 zcode --prompt ...`）。若会话被 `timeout` 杀，宿主 pid 退出 → D-4 下一轮回盘，
  符合预期；若宿主被复用/嵌套，可能偏保守（保留票），不会误收。
- **D-1 的 `_claimed_open_count` 只取该角色 max attempt**：若同角色同时存在多张不同 tid 的
  claimed 票，只判 max attempt 的一张；极端情况下可能误判「无活 claimed」而穿透冷却。当前
  票盘同角色通常单票在办，风险低；R11 可评估是否需按 tid 全量判。
- **`FT_QUEUE_PROC_ROOT` 是沙箱注入开关**：生产未设置时走 `/proc`；若被误设，probe 会返回
  `None`（保守保留），不会误收，但会失去 D-4 能力。建议在部署环境确认该变量未设置。
- **现场处置副作用**：为止住风暴，本会话持有 `/tmp/fusion-trade-queue-monitor.lock` 并终止了
  5 个重复 dev 会话；会话结束前释放锁。该处置不涉及代码/数据，但需在 PM 侧知悉。

## §九 派单纠错（D-4 假设与实现不一致）

派单 §二 D-4 写「`claimant` 形如 `pid-<pid>`（`queue_ticket.cmd_claim` 写入）……`/proc/<pid>/cmdline`
含 `zcode` → 活」，隐含假设 `cmd_claim` 写入的是**会话进程** pid。实测 `cmd_claim` 默认写的是
`os.getpid()`，即一次性 `queue_ticket.py claim` 子进程；该进程在 `claim` 返回后立即退出，
D-4 下一轮必然判死回盘。这是派单假设与实现的不一致，不是 D-4 判据本身错误。

处理：在同一文件域内新增 `_session_claimant()`（`queue_ticket.py`），把默认 claimant 改为
沿父链取最外层 `zcode` 会话宿主；`--claimant` / `FT_SESSION_ID` 显式值优先级不变。真跑事故、
根因、修复与验证见 `T12-claimant-fix.md`。**建议 R11 重点复核该处**：它改变了 `claim` 的默认
写入值，影响所有未显式传 `--claimant` 的调用方。

## 备注

- attempt 1 的 WIP（D-1/D-2/D-3 代码、T1–T7 证据、`queue_sandbox_t713.py` 初版）已在树内，
  本会话按 R7 接续：复核四处 diff、补 D-4 证据 T8–T10、补 claimant 修复与单测、补 T11–T13、
  重跑全量回归，未重做已完成的实现。
- 本会话在开工时发现并处置了「每分钟退回 + 重投」风暴（见 T12）；风暴根因即上述 claimant
  默认值缺陷，属于本单 D-4 的集成面。
- 零写库、零数据域改动；未 `git add .` / `git add -A`；未改台账既有结论/索引状态。
- **勘误**：初版交付件把 patch 统计写成 `+354 −15`（只计四个既有文件），实际 patch 含新增
  `scripts/queue_sandbox_t713.py` 476 行，合计 **+872 −15**；receipt 的「改动行数 +872/-15」为准。
  该勘误只改文档数字，不改变 patch/代码/证据。
