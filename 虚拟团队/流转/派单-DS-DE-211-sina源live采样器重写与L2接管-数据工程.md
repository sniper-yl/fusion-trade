# 派单：DS-DE-211 · sina 源 live 采样器重写（替代 dsde116，接管 de152 L2）

> **单号**：DS-DE-211　**索引**：#442　**台账回合**：PM-621
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：实施（换源重写采样器 + unit 模板；协调线 PM 结案）　**立单时间**：2026-11-26 15:2x
> **优先级**：P1（dsde116 已判 A=下线，L2 每交易日 CRITICAL 需新采样器接管）
> 📌 提示词见会话正文（本文件只留占位注记；承接角色按会话正文提示词执行）

---

## §零 前置状态核实（PM-621 亲验）

| 核查项 | 实测 | 结论 |
|---|---|---|
| dsde116 现状 | 网关四层断链、每轮 exit 2、今日样本 0；已判 **A=下线**（DE-209） | 旧通道不可修复，需换源 |
| 候选源实测 | DE-206 评估：sina rt 通道 **4/4 成功、230–241ms**；push2 限流；akshare 1.20.45 触发 Push2RateLimit；pytdx 行情面被拒 | **推荐 sina（rt-poll 生产同源）** |
| 下游消费 | 仅 de152 L2（`dsde116_dir` + `expected_stocks`，读 `data/dsde116/samples_<date>_<code>.jsonl`） | 保持目录/文件名契约即可无缝接管 |
| L2 判据 | DS-DEV-020 已上线：交易日 >09:31 且最新样本日≠今天 → `l2:dsde116_stale` CRITICAL | 新采样器 09:30 触发即可满足 |
| 白名单 | 非白名单 | 常规 |
| 三源一致性 | 索引/台账/评估报告/监控代码 | ✅ 一致 |
| 派单前脚本 | `bash scripts/pre_dispatch_check.sh DS-DE-211` → 允许（EXIT=0） | 通过 |

---

## §一 任务目标

新写一个**基于 sina 实时行情通道**的 live 采样器，替代 `scripts/dsde116_live_sampler.py`；输出沿用现有文件契约，使 de152 L2 无需改代码即可接管。**不冒充平台字段、不伪造时间戳。**

- 标的：600519 / 000933 / 603235（与现采样池一致，3 只）
- 时段：交易日 09:30–11:30、13:00–15:00，每 120s 一条（沿原 DS-DE-116 设计）
- 输出：`data/dsde116/samples_<YYYY-MM-DD>_<code>.jsonl`（**保持目录/文件名契约**，追加写）
- 通道：复用 `src/data/realtime/service.py` 的 sina host 池与解析方式（**只读复用，不改该文件**）

---

## §二 动作

### R-1 采样器实现

- 新脚本：`scripts/live_sampler_sina.py`（或 `scripts/dsde211/live_sampler_sina.py`，交付件说明选型）。
- 复用：优先 import `src/data/realtime/service.py` 的 host 池/URL/解析函数；若接口不可复用，允许最小复制并在文件头注明「来源与同步责任」。
- 字段（**诚实口径**）：
  - `source_tag='sina_hq'`、`code`、`trade_date`、`sample_ts`（本地接收时刻）、`host`、`ok`
  - `rtt_ms`（本地往返延迟）、`cost_ms`（本地解析耗时）
  - `caliber='sina_local_rtt'`（**明确不是平台 query_time**）
  - `market_status`：仅当能从行情时间戳/价格可靠推导时填 `trading/closed`，否则填 `unknown`；**禁止硬编码/猜测**
  - `counted=true`（非 selftest）
- 不写 `query_time` 冒充平台打点；如保留该字段必须为 null + `caliber` 说明。
- 交易/非交易日与时段判断复用现有口径（`src` 内已有实现优先），非交易日直接退出不产样本。
- **禁止沿用 `scripts/dsde116_live_sampler.py` 的 `TRADING_DAYS_TARGET` 硬编码白名单**（当前仅 `2026-11-23/24/25`，DE-206 交付 §七.2 已坐实为第二阻塞）；必须用 `trade_calendar`/运行时动态判断，否则换源后仍会返回 NOT_TRADING_DAY。
- 每个标的每轮一条，追加写；文件锁/短事务避免并发写坏行。

### R-2 unit 模板

- 新增 `scripts/systemd/fusiontrader-live-sampler-sina.service` / `.timer`：
  - `Type=oneshot`、`User=kelvin`、`WorkingDirectory=/home/kelvin/workbuddy/fusion-trade`
  - `OnCalendar=Mon..Fri *-*-* 09:30:00` + `13:00:00`、`Persistent=false`、`AccuracySec=30s`
  - `TimeoutStartSec=4h`、日志追加 `data/systemd/live-sampler-sina.log`
- 旧 `fusiontrader-dsde116-sampler.{service,timer}` 保留（已 R7 标注下线），由用户 sudo disable。

### R-3 自测与实采证明

- `--once`：非交易时段应正确退出（不产样本）；提供 `--force`（或 `--selftest`）在盘后对 3 只票各真实请求 1 次，验证 host 池/解析/字段（**样本标 `counted=false`，不冒充盘中样本**）。
- 断网/host 失败：走 host 池切换并记录失败，不抛未捕获异常。
- 附 `systemd-analyze verify` 输出。

### R-4 首次实盘验证（明日 09:30）

- 交付件给出用户安装命令（sudo，由用户执行）：
  `disable 旧 timer → cp 新 unit 到 /etc/systemd/system → daemon-reload → enable --now 新 timer`
- **明日 2026-11-27 09:30** 首跑后，PM 亲验：`data/dsde116/samples_2026-11-27_*` 存在、de152 `--once` 的 `l2:dsde116_stale` 清零。

### R-5 记录更正（R7）

- 在 `虚拟团队/流转/交付-DS-DE-209-dsde116处置与de152禁用原因核查-数据工程.md` §1.6 末尾**追加**更正注记（原文不删）：
  「R7 更正（PM-621）：'下线后监控不再告警'仅对进程检查成立；DS-DEV-020 的 `l2:dsde116_stale` 在每个交易日 09:31 后仍会 CRITICAL，直至新采样器（DS-DE-211）接管。」

---

## §三 验收门槛

- [ ] `--once` 非交易时段正确退出；`--selftest` 3 只票各 ≥1 条真实响应，字段齐全
- [ ] 输出路径/文件名与 `data/dsde116/samples_<date>_<code>.jsonl` 契约一致
- [ ] `market_status` 无猜测；`caliber` 明确本地 RTT；无伪造平台时间戳
- [ ] host 失败切换有留痕；无未捕获异常
- [ ] unit 模板 `systemd-analyze verify` 通过；安装步骤可照抄执行
- [ ] R7 更正注记已追加
- [ ] 未改 `service.py`/rt-poll/监控代码、未写生产库、未装包
- [ ] 明日 09:30 首跑样本存在（依赖用户安装，PM 次日核）

---

## §四 禁止事项

- ❌ 不改 `src/data/realtime/service.py`、rt-poll、`scripts/monitor_tasks.py`、de152 配置
- ❌ 不写生产库；样本只落 JSONL 文件
- ❌ 不伪造 `query_time`/`market_status`/`counted`；selftest 样本必须标 `counted=false`
- ❌ 不自行 sudo/不安装 unit（安装命令交用户执行）
- ❌ 不装包、不常驻、不起子代理、不判 gate/OOS、不 `git add`

---

## §五 交付物

| # | 落点 | 内容 |
|---|---|---|
| 1 | `scripts/live_sampler_sina.py`（或 `scripts/dsde211/…`） | 新采样器 |
| 2 | `scripts/systemd/fusiontrader-live-sampler-sina.{service,timer}` | unit 模板 |
| 3 | `data/dsde211/selftest_20261126.json` | 盘后实采 3 只票证据（counted=false） |
| 4 | `虚拟团队/流转/交付-DS-DE-211-sina源live采样器重写与L2接管-数据工程.md` | 交付报告（含安装命令、字段口径、R7 更正） |

---

## §六 业界参考 + 本项目处置

| 项 | 业界做法 | 处置 |
|---|---|---|
| 行情探针/采样 | 独立轻量 probe，与生产通道同源、不侵入生产服务 | **【照搬】** 复用 sina host 池，独立进程 |
| 延迟口径 | 区分服务端时间戳延迟与客户端 RTT，禁止混用 | **【适配】** 本项目 sina 无服务端时间戳 → 只报 local RTT，`caliber` 显式标注 |
| 定时采样 | systemd timer 工作日双窗口触发 | **【照搬】** 沿用原 09:30/13:00 双窗口 |

---

## §七 后续流程

1. 交付 → PM 亲验（盘后 selftest、字段审读、文件契约、systemd-analyze）→ **必派 R11（DS-QA-120）**。
2. R11 PASS → 用户安装新 timer（旧 dsde116 timer 停用）→ 次日 09:30 首跑 → PM 核样本 + de152 清零。
3. 首跑通过后，旧 `dsde116_live_sampler.py` 正式退役（保留 R7 注记，不删文件）。

---

## §八 Git 结案提交锁定（四字段）

| 字段 | 值 |
|---|---|
| 归属线 | 协调线（系统线），PM 结案并提交 |
| 任务编号 | DS-DE-211（索引 #442；DE 段 210→211 已核号） |
| 结案判据 | §三验收门槛全过 + R11 PASS + 次日首跑 PM 亲验 |
| 交付物边界 | 新采样器 + unit 模板 + selftest 证据 + 交付件；不改生产服务/监控代码/数据库 |

---

*PM 派单 · 2026-11-26 PM-621 · DS-DE-211*
