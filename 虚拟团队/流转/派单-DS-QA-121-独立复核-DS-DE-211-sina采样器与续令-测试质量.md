# 复核单：DS-QA-121 · 独立复核 DS-DE-211（sina live 采样器 + PM-626 续令，R11）

> **单号**：DS-QA-121　**索引**：#442（DS-DE-211 R11）　**台账回合**：PM-626 / PM-629
> **派发角色**：PM　**承接角色**：**测试/质量（必须真测试/质量会话）**
> **任务性质**：R11 独立复核（DS-DE-211 代码入库前置；次日首跑为外部验收）
> **立单时间**：2026-11-26 16:0x CST　**优先级**：P0（今日完成）
> **复核单状态**：已派发 · 待独立复核
> 📌 提示词见会话正文（本文件只留任务边界；承接角色按会话正文提示词执行）

---

## §零 前置状态核实（PM-629 亲验）

| 核查项 | 实测 | 结论 |
|---|---|---|
| 索引 #442 | DS-DE-211 主体通过、续令已派、待 R11 | 形式成立 |
| 父派单 | `派单-DS-DE-211-sina源live采样器重写与L2接管-数据工程.md` | 先于交付 |
| 续令 | `派单-DS-DE-211-续令sample_ts接收时刻修正与旧oneshot心跳R7留痕-数据工程.md` mtime 15:37:43 | 先于续令修复 |
| 采样器 | `scripts/live_sampler_sina.py` mtime 15:42:34；`sample_ts/trade_date` 均取 `fetch_round()` 返回后的 `received_at` | R-1 已修 |
| 离线断言 | `scripts/dsde211/test_sample_ts_receive_time.py` mtime 15:42:50；PM 16:00:49 复跑 3 票 lag≈0.2997s，3 文件 3 行、counted=false | 可复跑 |
| 真实 selftest | PM 16:01:08 复跑 3/3；`request_ts=16:01:07.580` → `sample_ts=16:01:08.689`；契约样本前后均 0 | 字段口径成立 |
| `--once` | PM 16:01:09 盘后 `OUT_OF_WINDOW`，exit=0 | 成立 |
| unit 模板 | `systemd-analyze verify` 两文件 exit=0 | 成立 |
| DE-209 R7 | §1.6 现有两条 R7 均保留；第二条 mtime 15:43:04，晚于续令 | R-2 已补 |
| 交付风险 | 旧 oneshot 心跳、trade_calendar 2026-12-31 上限均已写入 §七 | R-3 已补 |
| 安装状态 | 新 timer 未安装；旧 timer 仍 disabled；本单禁止代安装 | 外部前置 |
| 白名单 | 非白名单 | 常规 |
| 三源一致性 | 索引 #442 = 台账 PM-626 = 工作树代码/交付件 | ✅ 一致 |
| 派单前脚本 | `printf 'y\n' \| bash scripts/pre_dispatch_check.sh DS-QA-121` → EXIT=0（新 QA 号无索引行属预期，人工核父单三源一致） | 通过 |

---

## §一 复核目标

独立验证 DS-DE-211 是否满足父派单与 PM-626 续令，重点判定：

1. `sample_ts` 是否确为**本地接收时刻**，不是请求开始、平台时间或未来伪造值；
2. selftest/失败/非窗口是否严格不污染 `data/dsde116/samples_*.jsonl` 契约文件；
3. 交易日历、窗口、host failover、文件契约是否 fail-closed 且可复跑；
4. 两个 systemd 模板是否与交付安装步骤一致；
5. 第二条 R7 是否追加而非改写，交付件是否如实保留旧心跳与日历风险；
6. 是否越界改生产服务、监控判据、实时链或数据库。

**本复核不安装 timer、不做次日 09:30 首跑、不判策略 gate/OOS。**

---

## §二 复核对象与铁边界

**对象（只读审查 + 允许的自检命令）**：

- `scripts/live_sampler_sina.py`
- `scripts/dsde211/test_sample_ts_receive_time.py`
- `scripts/systemd/fusiontrader-live-sampler-sina.service`
- `scripts/systemd/fusiontrader-live-sampler-sina.timer`
- `虚拟团队/流转/交付-DS-DE-211-sina源live采样器重写与L2接管-数据工程.md`
- `虚拟团队/流转/交付-DS-DE-209-dsde116处置与de152禁用原因核查-数据工程.md` §1.6
- `data/dsde211/`、`data/dsde116/`（只读核查；selftest 只允许写 `data/dsde211/` 与自身日志）

**允许**：

- 复跑离线 mock 断言；
- 复跑真实 `--selftest`（必须 `counted=false` 且契约样本 0）；
- 复跑盘后 `--once`（当前 16:00 后不在窗口，必须 exit=0 且不写样本）；
- `systemd-analyze verify` / `calendar`；
- 用临时目录 mock 文件写入与 host failover；
- `git diff`、mtime、SHA256、只读 SQLite/文件统计。

**禁止**：

- ❌ `sudo`、安装/复制 unit、`systemctl enable/start/stop/restart`、`daemon-reload`；
- ❌ 启动旧/新采样器常驻或跨窗口长跑；
- ❌ 写 `data/dsde116/samples_*.jsonl`（正常写入测试只能在临时目录）；
- ❌ 写生产库、改 `src/data/realtime/service.py`、rt-poll、`monitor_tasks.py`、`config/monitor_tasks.yaml`；
- ❌ 改采样器/unit/交付件/DE-209/索引主表；不得 `git add`；
- ❌ 引用交付件或 PM 数字充作结论；所有关键数字须本会话独立取得；
- ❌ 不起子代理、不装包、不判 gate/OOS/策略。

**证据落点**：`data/dsqa121/`。报告首屏必须写「产出会话：测试/质量（独立会话）」；报告 mtime 必须晚于本复核单。

---

## §三 逐项复核要求（Q-1 ~ Q-10）

| 项 | 要求（独立复算 / 独立判断） |
|---|---|
| **Q-1 sample_ts 时钟语义** | 静态确认 `request_ts` 与 `received_at` 分离；独立 mock 请求耗时 ≥0.2s，逐票断言 `sample_ts - request_start ≥0.2s`、`sample_ts ≤断言结束时刻`、`trade_date` 与接收日一致；不得把 `quote_ts/query_time/rtt_ms` 改成平台时间 |
| **Q-2 真实 selftest 与字段卫生** | 独立跑 `--selftest`：3/3、exit=0、14 字段齐、`source_tag=sina_hq`、`query_time=null`、`caliber=sina_local_rtt`、`counted=false`；记录 `request_ts/sample_ts/lag/rtt/cost`；前后契约样本数均为 0 |
| **Q-3 失败/空响应零样本** | mock 两路径均失败、部分缺票、全空三种情况：失败轮不得写样本行；部分缺票只写真实成功票且日志留痕；不得伪造缺失票 |
| **Q-4 文件契约与并发写** | 临时目录正常写入：3 个 `samples_YYYY-MM-DD_<code6>.jsonl`、每文件 1 行、14 字段、`counted=true`；文件名匹配 de152 正则；静态核 `flock(LOCK_EX)`、整块 write、fsync |
| **Q-5 交易日历三态** | 独立验证 open 日、周六/法定节假日、超出 `trade_calendar` 最大日三态；确认无 `TRADING_DAYS_TARGET` 或硬编码日期白名单；expired 必须 fail-closed exit 3 |
| **Q-6 窗口与单轮行为** | 静态核 AM 09:30–11:31、PM 13:00–15:01 边界与 `--once`；当前盘后实跑必须 `OUT_OF_WINDOW` exit=0 且不写契约文件；不得为测试改系统时间 |
| **Q-7 host failover** | 独立 mock：pool session 失败→direct 成功；反向 direct 失败→pool 成功；两路径均失败；断言 attempts 留痕、成功轮 3 票、失败轮不写样本、无未捕获异常 |
| **Q-8 systemd 模板** | 核 `Type=oneshot`、`User=kelvin`、WorkingDirectory、ExecStart、`TimeoutStartSec=4h`、日志 append；timer 两个 `OnCalendar`、`Persistent=false`、`AccuracySec=30s`、`Unit=` 指向正确 service；`systemd-analyze verify/calendar` 实跑 |
| **Q-9 R7 与交付真实性** | DE-209 §1.6 原句 + 两条 R7 完整保留，第二条 mtime 晚于续令；交付件明确旧 oneshot 心跳不会自动清零、日历 2026-12-31 上限、source_tag 分池；不得声称安装新 timer 后所有告警自动清零 |
| **Q-10 边界与遗留** | `git diff/status` 核本单范围；未改 service.py/rt-poll/monitor/config/unit 安装态；未写生产库；旧 timer 未启用；次日 09:30 首跑明确为外部验收，不能冒充已完成 |

---

## §四 验收门槛

- [ ] Q-1~Q-10 逐项给出 PASS / FAIL / CAVEAT，并附本会话独立命令输出或数值
- [ ] Q-1 mock 的请求耗时、sample_ts、lag、trade_date 逐票可复算
- [ ] Q-2 真实 selftest 3/3、counted=false、契约样本前后 0
- [ ] Q-3/Q-7 失败路径不写样本、attempts 有留痕
- [ ] Q-4 临时目录文件契约与 de152 正则匹配
- [ ] Q-5 open/holiday/expired 三态正确，无硬编码交易日
- [ ] Q-8 unit verify/calendar 与安装步骤一致
- [ ] Q-9 两条 R7 和原文均保留，交付件无过度承诺
- [ ] Q-10 未越界、未安装、未写库；次日首跑标为未验
- [ ] 报告首屏「产出会话：测试/质量」；mtime 晚于本复核单
- [ ] `data/dsqa121/` 证据可复跑；临时目录自毁或明确清理

---

## §五 结论分档与后续

- **PASS**：Q-1~Q-10 全 PASS，且无核心缺陷。
- **PASS_WITH_CAVEAT**：核心项全 PASS；CAVEAT 仅限已知外部遗留（旧 oneshot 心跳仍 CRITICAL、trade_calendar 上限、次日首跑未验、source_tag 历史分池），且交付件已如实披露。
- **FAIL**：sample_ts 口径错误、selftest/失败轮污染契约样本、伪造字段、硬编码交易日、unit 指向错误、R7 原文被删改、越界改监控/实时链/生产库，或关键证据不可复跑。FAIL 时 PM 退回数据工程，禁止入库/安装。

**后续流程**：

1. R11 PASS/PASS_WITH_CAVEAT → PM 提交采样器 + 离线断言 + 两个 unit + 交付件 + DE-209 R7 + 本报告；
2. 用户安装并 enable 新 timer（不 start 常驻服务；timer 到点触发 oneshot）；
3. 次日 09:30 后 PM 亲验 3 个样本文件、字段与 `l2:dsde116_stale`；旧 oneshot 心跳仍需 DS-DEV-023 另单处理；
4. 真首跑通过后索引 #442 方可转终态。

---

## §六 禁止事项

- ❌ 不安装/启停 unit、不 sudo、不启动常驻采样器
- ❌ 不写契约样本、不写生产库、不改监控/实时链/配置
- ❌ 不改代码/unit/交付件/DE-209/索引主表、不 git add
- ❌ 不以交付件或 PM 数字充作结论、不起子代理、不装包
- ❌ 不在本文件内执行任务（提示词见会话正文）

---

## §七 业界参考 + 本项目处置

| 项 | 业界做法 | 处置 |
|---|---|---|
| 接收时刻与平台时刻分离 | 客户端记录 receipt timestamp，平台时间无打点时置 null，不冒充 | **【照搬】** Q-1/Q-2 逐字段核口径 |
| 失败即不产样本 | 数据管道失败不写“成功记录”，避免污染覆盖率 | **【照搬】** Q-3/Q-7 零样本断言 |
| 交易日历 fail-closed | 日历覆盖不足时拒绝运行，不把故障伪装成休市 | **【照搬】** Q-5 expired exit 3 |
| 市场窗口定时器 | 日历触发 + oneshot + 非持久补跑，避免休市重复触发 | **【适配】** Q-8 核 Persistent=false 与双窗口 |
| 双源交叉验证 | 多源才可声明交叉验证 | **【不采纳】** 本单仅新浪单源，禁止改称双源 |

---

## §八 依据

- `虚拟团队/07-公共条款.md` §四（R11 三机械 + 补救规则）
- `虚拟团队/01-红线与约束.md` R1/R7/R11
- `派单-DS-DE-211-sina源live采样器重写与L2接管-数据工程.md` §三/§七
- `派单-DS-DE-211-续令sample_ts接收时刻修正与旧oneshot心跳R7留痕-数据工程.md` §一~§六
- 台账 PM-626（续令）、PM-629（本单派发 + PM 复跑）

---

## §九 Git 结案提交锁定（四字段）

| 字段 | 值 |
|---|---|
| 归属线 | **协调线（系统线），PM 结案并提交**。依据：DS-DE-/DS-QA- 前缀、监控/运维脚本、不触策略 gate |
| 任务编号 | **DS-QA-121**（索引 #442 的 R11） |
| 结案判据 | 本复核报告到账且 R11 三机械成立 + Q-1~Q-10 核心项 PASS；次日 09:30 首跑为 PM 外部验收，不在 QA 报告结案判据内 |
| 交付物边界 | QA 产出仅 `复核报告-DS-QA-121-*.md` + `data/dsqa121/`；PM 代码入库提交按父单边界显式携带 `scripts/live_sampler_sina.py`、`scripts/dsde211/test_sample_ts_receive_time.py`、两个 unit、DE-211 交付件、DE-209 R7、本报告、索引/台账。`data/` 证据永不入 git |

**预取结案编号**：PM-630（派单时最大 PM-628；PM-629 用于本复核单派发）。若结案前编号漂移，按“当前最大号+1”重算并在台账留痕；只增不复用。

---

*PM 派单 · 2026-11-26 PM-629 · DS-QA-121*
