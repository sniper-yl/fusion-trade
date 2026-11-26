# 派单：DS-DE-211 续令 · sample_ts 接收时刻修正 + 旧 oneshot 心跳 R7 留痕

> **单号**：DS-DE-211 续令（不新增编号，仍为索引 #442）　**台账回合**：PM-626
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：最小补充（字段口径修正 + R7 追加；不扩功能）　**立单时间**：2026-11-26 15:3x
> **优先级**：P1（补齐后立即派 R11）　**截止**：2026-11-26 15:50 CST
> 📌 提示词见会话正文（本文件只留占位注记；承接角色按会话正文提示词执行）

---

## §零 前置状态核实（PM-626 亲验）

| 核查项 | 实测 | 结论 |
|---|---|---|
| 主体交付 | 新采样器 + 两个 unit + 交付件均已落地；未 `git add` | 主体完成 |
| PM 实跑 | `systemd-analyze verify` exit=0；`--once` 盘后 exit=0；`--selftest` 15:30:41 **3/3** 成功、契约文件仍 0 | ✅ |
| 字段卫生 | `source_tag=sina_hq`、`query_time=null`、`caliber=sina_local_rtt`、selftest `counted=false`、14 字段齐 | ✅ |
| 动态交易日 | 11-26 open / 11-28 holiday / 10-01 holiday / 2027-01-04 expired；无 `TRADING_DAYS_TARGET` | ✅ |
| host 容错 | PM mock 实测：pool 失败→direct 成功，attempts 留痕、3 行写出、无未捕获异常 | ✅ |
| **R-1 缺陷** | `sample_ts` 实测为 **15:30:41.297（请求开始）**，RTT=1162.7ms，响应约 15:30:42.46；派单 §二要求「本地接收时刻」 | ❌ 口径不符，须修 |
| **R-2 监控盲点** | de152 `systemd_unit_heartbeat` 仍盯旧 `fusiontrader-dsde116-sampler.timer`；该 timer disabled 后 LastTrigger/NextElapse 为空，15:35 `monitor_tasks --once` 实测 **CRITICAL**（并非 24h 后才告警） | ⚠️ 新采样器接管后仍不会自动清零，须 R7 留痕 + 另立监控单 |
| 日历上限 | `trade_calendar MAX(trade_date)=2026-12-31`；2027-01-04 起采样器 fail-closed exit 3 | ⚠️ 非本续令代码修复，写入遗留 |
| 白名单 / 三源 | 非白名单；索引/交付/工作树一致 | ✅ |
| 派单前脚本 | `bash scripts/pre_dispatch_check.sh DS-DE-211` → 允许（EXIT=0，mtime 人工补核） | 通过 |

---

## §一 R-1 必修：`sample_ts` 改为本地接收时刻

- `sample_and_write()` 当前先取 `t_round=datetime.now()` 再 `fetch_round()`，随后把 `t_round` 传给 `build_samples()` 作为 `sample_ts`——这是**请求开始时刻**，不是派单要求的**本地接收时刻**。
- 修为：请求前时刻仅用于日志/诊断（如需保留可命名 `request_ts`，但不得冒充 `sample_ts`）；`fetch_round()` 返回后取 `received_at=datetime.now()`，用 `received_at` 生成 `sample_ts`（`trade_date` 同步用接收日）。
- `rtt_ms` 口径不变；不得把 `quote_ts` 或 `query_time` 改成平台时间。
- 补一条离线可复跑断言（mock `fetch_round`）：`sample_ts` 晚于请求开始、且接近接收完成时刻；不得用真实解冻/写库。
- 交付件 §二示例与字段表同步改为「本地接收时刻」。

**验收**：mock 请求耗时 ≥0.2s 时，`sample_ts - request_start ≥0.2s`；真实 `--selftest` 仍 3/3、`counted=false`、不写 `data/dsde116/samples_*`。

---

## §二 R-2 必修：旧 oneshot 心跳 R7 追加

在 `虚拟团队/流转/交付-DS-DE-209-dsde116处置与de152禁用原因核查-数据工程.md` §1.6 **现有 R7 注记之后追加**（两条原文均不删）：

> **R7 更正（PM-626）**：除 `l2:dsde116_stale` 外，`systemd_unit_heartbeat` 仍以旧 `fusiontrader-dsde116-sampler.timer` 为 oneshot 判据；该 timer disable 后 `LastTriggerUSec/NextElapseUSecRealtime` 为空，PM 于 2026-11-26 15:35 实测已 CRITICAL。新采样器（DS-DE-211）接管样本后，此条**不会自动清零**；须由 PM 另立监控配置单，改指 `fusiontrader-live-sampler-sina.timer` 或退役旧 entry。本续令不改 `monitor_tasks.py`/配置。

**验收**：追加注记 mtime 晚于本续令；原文两段完整保留；不修改任何监控代码/配置。

---

## §三 R-3 交付件补充（只改本单交付件）

1. §七 风险新增：`trade_calendar` 最大日 2026-12-31，2027-01-04 起会 fail-closed；需在 2026-12-31 前续期（另挂现有日历维护/PM 拍板）。
2. §七 风险新增：旧 oneshot 心跳仍 CRITICAL，须待 PM 另立监控配置单；不得声称「安装新 timer 后所有 dsde116 告警自动清零」。
3. §六 自测表补 PM-626 两处复跑事实（`--selftest` 3/3、旧心跳 CRITICAL）。

---

## §四 验收门槛

- [ ] `sample_ts` 为本地接收时刻；mock 断言通过；交付件口径同步
- [ ] `--once` 盘后 exit=0；`--selftest` 3/3、counted=false、契约样本仍 0
- [ ] 两个 unit `systemd-analyze verify` 仍 exit=0
- [ ] DE-209 §1.6 追加第二条 R7，原文不删
- [ ] 交付件补齐两条风险；不得修改 `service.py`/rt-poll/`monitor_tasks.py`/配置
- [ ] 未 sudo、未安装/启停 unit、未写生产库、未 `git add`
- [ ] 工作树 diff 仅 `scripts/live_sampler_sina.py` + 本交付件 + DE-209 R7 追加（unit 文件保持不变）

---

## §五 禁止与边界

- ❌ 不改 de152 判据、不改 `config/monitor_tasks.yaml`、不改 `monitor_tasks.py`
- ❌ 不安装/启停 unit、不 sudo、不启动旧/新采样器常驻
- ❌ 不写生产库、不造样本、不伪造 `query_time`/`market_status`/`counted`
- ❌ 不装包、不起子代理、不 `git add`

---

## §六 后续流程

1. 本续令交付 → PM 复跑 `sample_ts` mock + `--selftest` + R7 mtime → **立即派 DS-QA-121 R11**。
2. R11 PASS/PASS_WITH_CAVEAT → PM 提交新采样器+unit+交付件+报告；用户安装新 timer；次日 09:30 PM 核样本与 `l2:dsde116_stale`。
3. 旧 oneshot 心跳的配置修复**另立 DS-DEV-023（仅预留，待用户拍板）**；不并入本续令，避免越界。

---

## §七 Git 结案提交锁定（四字段）

| 字段 | 值 |
|---|---|
| 归属线 | 协调线（系统线），PM 结案并提交 |
| 任务编号 | DS-DE-211 续令（索引 #442；不新增编号） |
| 结案判据 | §四全过 + R11 PASS + 次日首跑 PM 亲验 |
| 交付物边界 | 新采样器 + unit 模板 + selftest 证据 + 交付件 + DE-209 R7 追加；不改生产服务/监控/数据库 |

---

*PM 续令 · 2026-11-26 PM-626 · DS-DE-211*
