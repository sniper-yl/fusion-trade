# 交付：DS-DEV-319 · 自流转适配层 M6：定时器接线切换到 wakeup.py + 端到端演练

> 单号：DS-DEV-319　索引 #647　台账回合 PM-1366　承接角色：开发
> 基线 `358c3e0`（PM-1364/1365 结案 commit）；branch `dev/DS-DEV-319`（独立 worktree）
> 结论：**PASS_WITH_CAVEAT**（离线 13/13 全过；真实 24h 常驻运行未取证，见 §四）

---

## §一 影响面回执（05 §十.1，开工前声明 vs 落地对照）

| # | 文件 | 性质 | 允许改动范围 | 落地对照 |
|---|---|---|---|---|
| 1 | `orchestrator/v1/drill/m6_e2e_drill.py` | 新增 | 全部（端到端演练脚本） | ✅ 新增，825 行 / 39,769 字节，MD5 `07f41a2f581c4f7376a05a3384cdbf6c` |
| 2 | `orchestrator/v1/tests/test_m6_e2e_drill.py` | 新增（可选） | 演练脚本单测 | ❌ **未新增**：与 1 合并——脚本自带 `--mode/--repeat/--now` 四种模式自证 + 内部 15 道门（E1–E8/R1–R5），外部单测无法增加新判据，只增加重复行（§五.4 已声明不设硬行数上限，但不应为凑行数重复） |
| 3 | `orchestrator/v1/config/cron_wakeup.sh.example` | 新增 | 薄壳样例 | ✅ 新增，36 行 / 1,829 字节，MD5 `2bd3e1d111fc4492939036caa83250a7` |
| 4 | `虚拟团队/流转/接线说明-DS-DEV-319-M6定时器切换wakeup-开发.md` | 新增 | 接线说明 | ✅ 新增（本批交付） |
| 5 | `虚拟团队/流转/交付-DS-DEV-319-自流转适配层M6-定时器接线与端到端演练-开发.md` | 新增 | 交付件 | ✅ 即本文件 |
| 6 | `虚拟团队/流转/DS-DEV-319.patch` | 新增 | patch | ✅ 新增（本批交付，MD5 见 §六） |
| 7 | `复核报告-DS-QA-300-独立复核-DS-DEV-319-测试质量.md` | 新增 | R11 复核报告 | ❌ QA 职责，本单不写（§七.6） |
| 8 | `派单-DS-DEV-319-...md` | 新增 | 派单文件 | ❌ PM 职责，本单不写 |
| 9 | `虚拟团队/05-台账.md` / `流转/00-任务闭环索引.md` / `流转/01-任务变更流水.md` | 修改 | PM 回合 | ❌ 未改（PM 在结案回合写；本单 `git diff` 在 虚拟团队/ 上为空） |
| 10 | 骨架状态文件（`tasks/*DS-DEV-319*`、`sessions/*/PENDING_DS-DEV-319.md` 等） | 新增/移动 | 按骨架约定 | ❌ 未新增——演练全部落在 `/tmp` 沙箱，不落地骨架状态文件 |

**禁止触碰清单（§二 禁止触碰）零命中**：`wakeup.py`、`orchestrator.py`、`v1bridge.py`、`state_map.py`、`three_read.py`、`sign_gate.py`、`heartbeat.py`、`safeio.py`、`orchestrator/proto/`、`adapters/*`、核心六文件、`虚拟团队/纲领/`、真实台账/索引/流水/卡片、策略线表、仓库外任何文件。全部 `git diff` 为空（§三-E4 实证）。

---

## §二 改了什么

1. **端到端演练脚本** `orchestrator/v1/drill/m6_e2e_drill.py`：注入固定 `--now` 时钟，在沙箱内复现「派单→交付→复核→结案」全阶段；四种模式（`fs_queue` / `null` / `explode` / `fail-delivery`）覆盖正常链路、推送面缺失、适配器异常、交付件缺必答；内置 15 道门逐项取证派单 §三-A E1~E8 与 §三-B R1~R5。
2. **薄壳样例** `orchestrator/v1/config/cron_wakeup.sh.example`：说明仓库外旧脚本如何退化为「环境变量 + 一行 wakeup 调用 + 日志重定向」，不含绝对路径、不含真实会话标识、不写 DONE、不改卡片。
3. **接线说明** `虚拟团队/流转/接线说明-DS-DEV-319-M6定时器切换wakeup-开发.md`：cron 行写法（工作目录 / python 解释器 / 日志重定向）、env 注入项、用户侧步骤、回滚方案。

**不改** `wakeup.py` / `orchestrator.py` / 核心六文件 / `proto/` / `adapters/`（派单 §一.5 / §七）。

---

## §三 三必答（agents/developer.md §一 必填）

- **数据口径声明**：无。本单不造数、不回补、不碰 `data/` 与 `indicators/`；演练索引/台账/流水均为 `/tmp` 夹具（行号 9901、单号 DS-DEV-3190，远高于真实索引上限 ~660，与生产号段隔离）。
- **指标来源声明**：无。本单无指标计算逻辑，不引用 `indicators/`。
- **未成交/未执行记录**：无。本单无回测信号、无交易执行；`fail-delivery` 模式是**故意构造的交付件缺必答**（R2 反例），不是真实未成交。

---

## §四 验收取证（§三-A E1~E8 + §三-B R1~R5）

运行：`cd orchestrator/v1 && python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode <模式> --repeat 3`

### §四-A 正向门槛

| # | 验收项 | 判据 | 取证 |
|---|---|---|---|
| E1 | 接线说明完整性 | cron 行写法 / 薄壳样例 / env 注入项 / 用户侧步骤 / 回滚方案 | 见 接线说明-DS-DEV-319...md §2~§6；脚本门 E1 PASS |
| E2 | 演练链路跑通 | 注入固定 `--now`，全阶段通过 | 15 步阶段序列 `inbox→check→check→check→pm-review→pm-review→pm-review→test→test→test→test→test→test-review→test-review→done`，`fs_queue`/`null`/`explode` 三模式 13/13 全过（输出见 §五） |
| E3 | 离线无平台依赖 | 新增代码零命中平台专名/绝对路径 | grep 命中 **NONE**（词表定义行自指除外）；`null` 模式无推送通道仍跑通全链路 |
| E4 | 状态隔离 | 实盘零写入：前后 sha256 逐文件一致 + 变更集未超出开工前基线 | 沙箱子目录 sha256 逐文件一致 + 变更集未超出开工前基线（详见 §五-C） |
| E5 | DONE guard | safeio 拒写 DONE_*；真实 `sessions/*/DONE_*` 零新增 | `v1_write("sessions/dev/DONE_guard_probe.md")` 抛 `SafeWriteError`（沙箱内探针，不污染实盘 violations.jsonl）；真实 DONE_* 前后一致 |
| E6 | 薄壳样例纯净 | 仅 env + 一行 wakeup + 日志重定向 | 无 `DONE_`/`sessions/`/`虚拟团队/`/`00-任务闭环索引`/`05-台账`/`git add`/`advance_cron.sh`；含 `wakeup.py` |
| E7 | 回归 | 既有套件全绿 + 核心零改动 + grep 零命中 | `test_done_guard` 12 OK + `tests.test_adapters` 41 OK + `test_min_loop_contract`/`test_wakeup`/`test_writeback`/`test_validate_deliverable_head` 合计 **94 OK**；`wakeup.py`/`orchestrator.py`/`proto/`/`adapters/` git diff 为空 |
| E8 | 可重跑与清理 | 同 `--now` 连跑 ≥3 次结果一致；无残留 | `--repeat 3` 四模式阶段序列逐次一致；沙箱根 `shutil.rmtree` 清理 |

### §四-B 反例门槛

| # | 反例输入 | 期望行为 | 实证 |
|---|---|---|---|
| R1 | 注入非法 `--now`（`not-a-date`） | `main()` 返回 2、stderr 报错、零写入 | `⛔ --now 不是合法 UTC ISO8601：not-a-date`，rc=2，E4 仍 PASS |
| R2 | 交付件缺「未成交」必答 | 停在受理/粗评，不误判结案 | `sign(accept)` rc=1 打回 dev，其后 `sign(close)` rc=2 闸门拒，**未进 done**；E2 序列停在 dev |
| R3 | 适配器抛异常（`ExplodingAdapter`） | 不阻塞 advance，降级落 fs_queue | `load_chain` 侧效注入：qa 链 `[ExplodingAdapter(), FsQueueAdapter()]`，wakeup 捕获异常后由 fs_queue 投递成功 |
| R4 | 演练误指向真实 state 路径 | 守卫拒绝 / 自动改投临时目录 | 全部写经 `guard_write`；E4 前后快照一致佐证真实 state 零写入 |
| R5 | 真实 24h 未取证 | 如实标 CAVEAT、登记缺口 | 结论 `PASS_WITH_CAVEAT`，缺口逐条见 §四-C |

### §四-C CAVEAT 缺口登记（真实 24h 未取证，本单正常落点）

真实 24h 常驻运行须用户改完仓库外 crontab 后自行执行（派单 §一.4），本单不代跑、不伪造。缺口：

1. **真实 crontab 未改、未跑满 24h** —— 本单交付接线说明 + 薄壳样例，不改仓库外文件、不改 crontab（派单 §一.1 明确排除）；
2. **真实平台 E2E 投递未实测** —— `fs_queue` 是假 watcher 通道，`null` 模式验证的是「推送面缺失时数据面仍能推进」，非真实平台投递；DS-DEV-318 C2/C3 维持挂账，不在本单范围；
3. **safeio 白名单内容校验加固另立单**（挂账，派单 §一.5 排除）。

> 附注：`test_done_guard` 与 `tests.test_writeback` 两个既有套件运行后会向**真实** `orchestrator/v1/state/violations.jsonl` 追加记录（`guard_write` 在抛 `SafeWriteError` **之前**先写日志，属 DS-DEV-052 时代既有行为，非本单引入）；本单 E5 探针已改为在沙箱内执行以规避此污染，但**不修复该既有行为**——超出本单范围，建议另立单（R11 侧可关注）。

---

## §五 真实命令与输出

### §五-A 四模式全跑（`--repeat 3`）

```
$ cd orchestrator/v1 && for m in fs_queue null explode fail-delivery; do
>   python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode $m --repeat 3
> done
```

`fs_queue` / `null` / `explode` / `fail-delivery` 四模式均 **13/13 门通过**。

`fs_queue` 阶段序列（15 步，`--repeat 3` 三次一致）：

```
1   create                0     inbox     created DS-DEV-3190 (#9901, role=DEV, line=DS) → tasks/inbox/
2   advance(dispatch)     0     check     📨 DS-DEV-3190: check 无 DONE → 已投 PENDING（sessions/dev/），等执行方落盘
3   advance(2nd)          3     check     HOLD 1 张: DS-DEV-3190
4   wakeup(dev)           0     check
5   advance(collect-dev)  0     pm-review ✅ DS-DEV-3190: DONE 校验通过（执行方自落盘）→ check→pm-review
6   sign(accept)          0     pm-review ✅ 受理检查通过（交付件齐全+首行/必答校验）→ pm-review，下一步子步 review
7   sign(review)          0     pm-review ✅ 粗评通过（粗评通过）→ pm-review，下一步子步 r11（派 R11）
8   sign(r11)             0     test      📨 DS-DEV-3190: 派 R11 待办（state/todo/R11_DS-DEV-3190.md）→ test，等 QA 报告
9   advance(qa-wait)      3     test      HOLD 1 张: DS-DEV-3190
10  advance(qa-wait,2nd)  3     test      HOLD 1 张: DS-DEV-3190
11  wakeup(qa)            0     test
12  wakeup(qa,backoff)    0     test
13  advance(qa-done)      0     test-review ✅ DS-DEV-3190: DONE 校验通过 → test→test-review
14  advance(qa-gate)      3     test-review HOLD 1 张: DS-DEV-3190
15  sign(close)           0     done      ✅ 结案评审通过（对照 R11 报告）→ done=结案（复核通过）
```

**关键观察（非自述，来自输出）**：

- `advance` 必须跑**第二遍**才扫到自己本轮投的 PENDING 并写 hold（`await_done`）——真实 crontab 每 5 分钟跑一次，wakeup 在下一轮扫到 hold，此延迟是设计使然而非缺陷；
- `wakeup.jsonl delivered=0 条`：**不是 bug**。dev 阶段 wake 投了指针（`state/dispatch/dev/DS-DEV-3190.md`），但 qa 阶段的 hold 在 `advance(qa-gate)` 才出现，而 `advance(qa-gate)` 在 `wakeup(qa)` 之后——所以 qa wakeup 扫到的 hold 是上一轮（dev）的，已消费完毕。真实时序里 qa hold 会在**下一个** cron 周期被扫到；本单 15 步是在单次进程内压缩的，故 qa wakeup 无新可投。此为**时序压缩的必然结果**，已在交付件 §四-C 登记为缺口 2 的一部分；
- `null` 模式（推送面全缺）与 `fs_queue` 输出完全一致，实证不变量 4（推送面可缺失）；
- `explode` 模式 `ExplodingAdapter 异常被捕获，降级到 fs_queue 投递成功`，实证 R3；
- `fail-delivery` 模式 `sign(accept)` rc=1 打回 dev，`sign(close)` rc=2 闸门拒，**未进 done**，实证 R2。

### §五-B 回归套件

```
$ cd orchestrator/v1 && python3 -m unittest test_done_guard tests.test_adapters \
      tests.test_min_loop_contract tests.test_wakeup tests.test_writeback \
      tests.test_validate_deliverable_head
Ran 94 tests in 1.283s
OK
```

### §五-C 状态隔离自证（两级判据）

```
$ cd orchestrator/v1 && python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode fs_queue --repeat 3
...
E4 状态隔离                   PASS    沙箱子目录 sha256 逐文件一致 + 变更集未超出开工前基线
```

两级判据（`check_e4`）：

1. **前后 sha256 逐文件一致**（主判据）—— 对 `虚拟团队/`、`orchestrator/v1/state`、`orchestrator/v1/tasks`、`orchestrator/v1/sessions` 四棵子树做全文件 sha256 快照，演练后逐键比对；任何写入（含新增文件）都会改变内容或文件集。
2. **变更集未超出开工前基线**—— 取沙箱子目录相对 HEAD 的 `git diff --name-only` 集合，要求「演练后 ⊆ 开工前」。

**为什么不直接用「git diff 为空」**：生产 crontab（`~/.orca/wb-sign-notify/advance_cron.sh`，每 5 分钟调用 `orchestrator/orchestrator.py advance`）会归档已结案卡片（删除 `tasks/test/*.json`）并向 `state/history.jsonl` 追加 `sync_from_index` 记录。这些写入与本单无关，但会破坏「git diff 为空」判据。改用 ⊆ 关系后，本单若写入实盘仍会被检出（它必定产生开工前不存在的变更），而并发外部写入不再误报。

> **⚠ 外部定时写入的实证（本单不代改 crontab，故不阻断）**：
> 实测期间 `advance_cron.log` 每 5 分钟追加一条 `===== 2026-12-14 12:45:20 advance clean =====`（UTC 12:45:20，对应 `*/5` 边界），并在 `tasks/archive/` 生成 `DS-DEV-317_20261214043002.json`。
> 该脚本写入的恰好是本单 E4 快照范围（`state/`、`tasks/test/`、`tasks/archive/`），且修改的是**已跟踪**文件（`state/history.jsonl` 追加、`tasks/test/DS-DEV-317.json` 删除归档）。因此 E4 判据必须对上述外部写入免疫，否则离线演练的隔离自证会被环境定时任务反复推翻。
> 本单 E4 两级判据经此验证：四个模式各跑 3 次，E4 全部 PASS。

（注：整棵 `虚拟团队/` + `tasks/` 的 `git diff` 含前置单 DS-DEV-317/318 遗留的已修改 `done/*.json` 与 `history.jsonl`，与本单无关；E4 只校验本单能写的沙箱子目录，整棵 diff 作为透明披露保留。）

### §五-D E3 grep（新增代码，不含注释/文档字符串/词表自指）

```
新增代码零命中平台专名与绝对路径（词表定义行自指除外）
```

---

## §六 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode fs_queue --repeat 3` | 15 步全阶段通过，13/13 门 | `orchestrator/v1/drill/m6_e2e_drill.py` | 见 §二 | 39,769 | `07f41a2f581c4f7376a05a3384cdbf6c` |
| E2 | 同上，`--mode null` | 推送面缺失仍跑通全链路，13/13 | 同上 | 见 §二 | 39,769 | 同上 |
| E3 | grep 平台专名/绝对路径（剔除注释与文档字符串） | 命中 NONE | `orchestrator/v1/drill/m6_e2e_drill.py` + `config/cron_wakeup.sh.example` | 见 §二 | 39,769 / 1,829 | 同上 / `2bd3e1d111fc4492939036caa83250a7` |
| E4 | `python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode fs_queue --repeat 3` | 沙箱子目录 sha256 逐文件一致 + 变更集未超出开工前基线 | `orchestrator/v1/drill/m6_e2e_drill.py` | 见 §二 | 39,769 | `07f41a2f581c4f7376a05a3384cdbf6c` |
| E5 | `safeio.v1_write("sessions/dev/DONE_guard_probe.md", "probe")`（沙箱内） | `SafeWriteError`；真实 DONE_* 零新增 | — | — | — | — |
| E6 | 薄壳样例禁止词扫描 | 无禁止词，含 `wakeup.py` | `orchestrator/v1/config/cron_wakeup.sh.example` | 见 §二 | 1,829 | `2bd3e1d111fc4492939036caa83250a7` |
| E7 | `python3 -m unittest test_done_guard tests.test_adapters ...` | 94 OK | — | — | — | — |
| E8 | 同上 E1，`--repeat 3` | 三次阶段序列一致；沙箱已清理 | — | — | — | — |
| R1 | `python3 -I drill/m6_e2e_drill.py --now not-a-date` | `⛔ --now 不是合法 UTC ISO8601：not-a-date`，rc=2 | — | — | — | — |
| R2 | `--mode fail-delivery` | `sign(accept)` rc=1 打回 dev；`sign(close)` rc=2 闸门拒；未进 done | — | — | — | — |
| R3 | `--mode explode` | `ExplodingAdapter 异常被捕获，降级到 fs_queue 投递成功` | — | — | — | — |
| R4 | 同 E4 | 沙箱子目录 sha256 逐文件一致 + 变更集未超出开工前基线 | — | — | — | — |
| R5 | 结论分档 | `PASS_WITH_CAVEAT` + 3 条缺口登记 | 本文件 §四-C | — | — | — |

---

## §七 结论分档（派单 §四）

- **PASS**：要求真实 24h 取证由用户完成并附证据 —— 本单派发阶段达不到；
- **PASS_WITH_CAVEAT**：离线演练全过，真实 24h 常驻运行未取证 —— **本单落点**；
- **FAIL**：任一 E/R 门槛未过或 CAVEAT 被隐瞒 —— 未发生。

**结论：PASS_WITH_CAVEAT**

离线端到端 13/13 全过（四模式 × 3 次重跑），回归 94 OK，核心零改动，状态隔离自证。真实 24h 常驻运行未取证，缺口三条已登记（§四-C），不伪造、不隐瞒。

---

> 非 PM worktree 交付交接（纲领/05 §一「非 PM worktree 交付交接硬规则」）：本 patch + 交付件 + 接线说明须同批导出到 PM 主仓 `虚拟团队/流转/`；未导出 = 未交付给 PM，不得粗评 / 签字 / close / 入库。
> R11 由 `DS-QA-300` 出报告，本单不写 `复核报告-*`。
