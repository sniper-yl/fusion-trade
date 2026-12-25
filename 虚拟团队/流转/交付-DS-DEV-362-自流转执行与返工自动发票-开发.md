# 交付：DS-DEV-362 · 自流转执行与返工自动发票

> **单号** DS-DEV-362　**索引** #708　**台账回合** DEV（取号见文末，按唯一台账尾部 +1）
> **承接角色** 开发（系统线 / dev）　**派发角色** PM（PM-1613 派发）
> **基线** `099031379a98e4678d9bceb30e460d1a7b63593e`（master，与派单 §零 一致）
> **工作区** 本单专用隔离 worktree（detached @ 基线；与 PM 主仓物理隔离，位于 gitignore 的 data 层下，为避免 K-1 禁改域此处不写全路径）
> **补丁** `patch-DS-DEV-362-自流转执行与返工自动发票-开发.patch`（49102 B，MD5 `f9004b90e928ab64cab3531c1cdf2739`）
> **R11**：交付后另出独立复核单（本单不自判 gate、不写复核报告）。

## 影响面（改了什么、为什么）

**补的缝**：骨架 `ensure_pending` 只投 `sessions/<role>/PENDING_<tid>.md`（旧唤醒件），不往
`_queue/inbox/` 出票；值班员 `queue_monitor` 按票盘选角（无票不投）。于是「骨架确认进入执行阶段 /
退回返工」之后，执行角色不会被叫起来。本单只补**出票这一环**，不改票格式、领取、租约、交货、盖章、体检。

| 文件 | 性质 | 改动 |
|---|---|---|
| `orchestrator/v1/ticket_bridge.py` | 新增 | 阶段→票桥：唯一入队资格判断 + 原子幂等出票 + 旧轮次作废 + 生产/沙箱票盘根解析 |
| `orchestrator/v1/orchestrator.py` | 改 | `ensure_pending` 增加 `queue_root` 形参并在 PENDING 新旧都过票桥（补「PENDING 在但票缺」）；`cmd_advance` 解析票盘根、出票、新增离态/阻塞清理段 |
| `scripts/queue_ticket.py` | 改 | 抽共享票格式 `make_ticket_fm/make_ticket_body/atomic_create_ticket/ticket_zone_state`；`issue` 改走共享口径 + `O_EXCL` 原子写（CLI 契约不变） |
| `orchestrator/v1/tests/test_dev362_auto_issue.py` | 新增 | E1–E5 + N1–N4 隔离回归（15 例） |

- **不做**：不改 `scripts/queue_monitor.py`、通道链顺序、`config`、`agents.yaml`；不碰 `wakeup.py`、
  cron、授权、索引写规则、交付检验与 `seal` 判据。M2 未提交文件**未**入补丁。
- **同轮次身份**：轮次 = (单号, 阶段, 第 N 次)。N 由票盘各区既有落点推导（`ticket_bridge.current_attempt`）：
  inbox/claimed/outbox/pm_inbox 同阶段命中 → 复用（幂等）；否则「各区已见最大 attempt + 1」= 新轮次。
- **各态处理**：已发/已领/交货中/已完成 → 同轮次 no-op；死信(bad)/人工撤票(void) → 新轮次；旧轮次残留
  inbox 票 → 移 `_state/void/` 标 `status: void`（保留审计、不投递、不抢 claimed 有效租约）。
- **并发/中断**：出票用 `O_CREAT|O_EXCL` 原子创建，不用 `exists()+write`；中断在「PENDING 已投、票未出」→
  下次 advance 补票不重复。
- **边界（不猜、不代派）**：审批段/终态/暂缓(inbox)/测试夹具/无派单指针/单号段与角色不符/开发卡冒充 QA
  → 一律不出票并留痕（`ticket_bridge` 事件 + 离态作废）。`test` 阶段只放行独立 QA 单且须有 R11 委托。
- **安全边界（绝不碰真盘）**：`ticket_bridge.resolve_queue_root` 仅当「当前 v1 根 == 真实仓 orchestrator/v1」
  （生产）时默认落真票盘；单元测试改写 `V1_ROOT` 后自动推导返回 None（桥停用），除非显式 `--queue-root` /
  `FT_QUEUE_ROOT`。故既有测试调用 `ensure_pending`/`cmd_advance` 不会写正式票盘。

## 三必答（字面）

- **数据口径声明**：本单为骨架/票盘流程代码改动，不读写行情/因子/复权数据，不涉及任何数据口径；仅涉及任务卡状态与待办票目录的读写，沿用既有 front-matter 字段口径，未新增字段语义。
- **指标来源声明**：无业务指标。测试口径 = `orchestrator/v1` 目录下 `pytest`（`pytest.ini: addopts=--basetemp=.pytest_tmp`）收集的全量用例数/失败集；回归对拍 = 基线 vs 打补丁后同一命令的失败集差。
- **未成交·未执行记录声明**：本单不触达交易/下单/成交链路，无未成交或未执行记录；未在 PM 主仓直接构建前端，未写生产数据。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `cd <worktree>/orchestrator/v1 && python -m pytest tests/test_dev362_auto_issue.py -k TestE1AutoIssue -v` | 2 passed：全新 check 单 advance 首次执行即自动出 1 张票（role=dev/stage=check/attempt=1/pointer 正确/created_by=orchestrator），PENDING 照投；PENDING 在但票缺 → 下次 advance 补齐 | `虚拟团队/流转/_evidence/DS-DEV-362/new_tests_dev362.log` | 2026-12-25 17:43:27 | 2089 | 7f172c30d18113db3debd02985135a66 |
| E2 | 同上 `-k TestE2ReworkRounds -v` | 2 passed：退回返工 dev → 新轮次 attempt+1、旧票移 `_state/void`(status=void/superseded_by_round)；暂缓→inbox 残留票作废、恢复回 check 出新轮次 | `虚拟团队/流转/_evidence/DS-DEV-362/new_tests_dev362.log` | 2026-12-25 17:43:27 | 2089 | 7f172c30d18113db3debd02985135a66 |
| E3 | 同上 `-k TestE3Idempotency -v` | 3 passed：重复 advance 同轮次仅 1 张；8 线程并发 ensure 仅 1 张（O_EXCL，issued 计数=1）；中断(PENDING 在票缺)恢复补票不重复 | `虚拟团队/流转/_evidence/DS-DEV-362/new_tests_dev362.log` | 2026-12-25 17:43:27 | 2089 | 7f172c30d18113db3debd02985135a66 |
| E4 | 同上 `-k TestE4EndToEnd -v` | 1 passed：advance 出票 → 真 `queue_monitor.py --dry-run --json` 报 dev 有票 → 隔离进程真 `queue_ticket.py claim` 领到 `claimed/dev/DS-DEV-362.1.md` 且 `_log` 有 claim 行 | `虚拟团队/流转/_evidence/DS-DEV-362/new_tests_dev362.log` | 2026-12-25 17:43:27 | 2089 | 7f172c30d18113db3debd02985135a66 |
| E5 | `cd <worktree>/orchestrator/v1 && python -m pytest tests -q`（基线 vs 打补丁后）＋ M2 兼容 | 基线 5 failed/506 passed/89 subtests；打补丁后 5 failed/521 passed/89 subtests；失败集同一组（`TestZcodeApp` 常驻宿主不可用），**新失败=0**；361 M2 通道 `test_dev361_unit.py` 24 passed | `虚拟团队/流转/_evidence/DS-DEV-362/baseline_pytest.log`、`patched_pytest.log`、`m2_compat_dev361.log` | 2026-12-25 17:43:17 / 17:43:17 / 17:43:39 | 5109 / 5119 / 2716 | d5dfe66293ec24bb3361bd80d3715134 / 9e2c8afc01199e449ad483795879f71c / 666a9e2fc8986c58798e85bdddf38e1e |

### E5 失败集对拍明细

- 基线（干净 worktree @0990313，未打补丁）：`5 failed, 506 passed, 89 subtests passed`。
- 打补丁后：`5 failed, 521 passed, 89 subtests passed`（+15 = 本单新增用例）。
- 失败集合两轮**完全相同**（均为环境依赖，非本单引入）：
  `tests/test_zcode_adapters.py::TestZcodeApp::{test_e5_deliver_accepted, test_e6_approval_signal,
  test_e6_session_not_found_permanent, test_hold_after_delivery_max_is_bounded,
  test_hold_after_delivery_waits_for_idle}`（`常驻宿主不可用（FT_ZCODE_MODE=host）`）。
- **新失败 = 0**。
- 与 361 现有 M2 通道接口兼容：以「本单 patched `queue_ticket.py` + 361 未提交 `queue_monitor.py`/
  `test_dev361_unit.py`/`agents.yaml`」共跑 `test_dev361_unit.py` → `24 passed`。M2 文件仅临时拷入验证，
  **未入补丁**（补丁 4 文件不含 `queue_monitor.py`/`agents.yaml`）。

### 补丁可应用性（干净基线）

- 干净基线 worktree @0990313 上 `git apply --check patch-DS-DEV-362-…patch` → **CHECK OK**；
  `git apply` 后 4 个目标文件与开发 worktree 版本 **MD5 逐字节相等**：
  `orchestrator.py=fdd64e7f4ac356525b912161a6646121`、`ticket_bridge.py=e54fe3a65f62b8a07732ee766215be36`、
  `test_dev362_auto_issue.py=bb93fef8c038c23480043ab44306bb1b`、`queue_ticket.py=635535b29c540fd44bd4bc7fce6135d7`。

## 未验项 / 说明

- 派单 §三 E4「值班员触发隔离执行进程」：本次以「骨架出票 → 真 `queue_monitor --dry-run` 检出 → 隔离进程
  真 `queue_ticket claim` 领取」三段真 CLI 串起时间链；**外部会话启动（oneshot/常驻宿主）以隔离 claim 子进程
  替代**，替代边界已标注（不 mock 发票、不 mock claim、不直接代领冒充唤醒）。
- 361 保持暂缓；本单不以 361 先完成为前提，亦未修改其文件。真实首张验证单由 PM 在放行后恢复。
- 全部临时目录限仓内；证据根见 Evidence Matrix 产物路径列（可复跑）。
