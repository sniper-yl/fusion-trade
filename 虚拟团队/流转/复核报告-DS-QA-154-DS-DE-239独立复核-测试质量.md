# 复核报告：DS-QA-154 独立复核 DS-DE-239（数据链编排器 run_daily_chain + 体检单表 + 清单驱动）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-239（索引 #496；交付件 DE-239，2026-11-30 18:15；台账 DE-239；派单回合 PM-797）
对应复核单：复核单-DS-QA-154-DS-DE-239独立复核-测试质量.md（PM-799，2026-12-01 10:12）
本报告首次落盘：2026-12-01（mtime 晚于复核单 > 粗评 > 交付件 > 派单，R11 时序成立）
复核范围：复核单 §二 A（六条验收主判据）+ B（清单驱动 R-B-1~3 专项）+ C（三条口径 R-C-1~5）+ D（边界 R-D-1~5）+ E（粗评 CAVEAT）
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（放行，附一处实现缺口）。** DS-DE-239 数据链编排器独立复核：**A 段六条验收全过 + B 段清单驱动专项全过 + D 段边界守卫全过**；**C 段 R-C-1 发现一处已定口径未落地**——yaml 声明的「21:30 兜底告警」在源码中从未被消费，到达戳未到时只静默返回、不发兜底告警。无红线触碰。

| 段 | 项 | 结果 |
|---|---|---|
| A | 六条验收（独立复跑） | **全过**（6/6） |
| B | 清单驱动可扩展（专项） | **全过**（3/3） |
| C | 三条口径 + null 不 0 | **1 处缺口**（R-C-1 兜底告警未实现）；R-C-2~5 全过 |
| D | 边界守卫 | **全过**（5/5） |

**核心功能到位、可放行结案**；C-1 缺口不阻断六条验收、非红线，登记为 CAVEAT 交 PM 结案评审裁定（建议第 5 件挂 timer 时一并补齐，或确认以 CLI 超时替代 21:30 兜底口径）。

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（2026-12-01）> 复核单（12-01 10:12）> 粗评（12-01 10:05）> 交付件（11-30 18:15）> 派单（11-30 17:13）。R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DE-239 + 对应复核单 DS-QA-154；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa154/evidence.txt`（全部命令+输出）。独立重跑 acceptance 场景 + grep 源码 + 追加 dummy step 实测。全程只读 PROD（`mode=ro`），未写三库、未改源码/yaml/交付件/复核单，未 `git add`。

---

## 二、A 段：六条验收（**独立复跑**，主判据，全过）

> 不接受「退出码 0 / 文件存在」正向证据，逐条看编排器返回的 status/health 字段。测试全程用隔离 testcfg（echo 模拟 S1/S2，不写 PROD；freshness 只读 PROD/realtime 库）。

| # | 判据 | 独立复跑实测 | 判定 |
|---|---|---|---|
| 1 | **删戳不启动** | `rm data/_ready/2026-11-27.done` → `run --trade-date 2026-11-27` → `status=blocked_no_stamp`，S1~S5 未启动、无 health.db、无 alerts | ✅ |
| 2 | **人为改早日期后 lag 归 0** | T5 每日 freshness 以 expected=预期交易日对照 latest_date → `lag=0`（齐平）落 `info`（stock_daily latest=2026-11-30, lag=0, info）；无到达戳阻塞由 T1 覆盖 | ✅ |
| 3 | **S1 失败时 S2 标 skipped 且告警** | S1 `cmd=exit 1` → S1=`failed`、S2/S3=`skipped`（reason 上游未成功）、S4/S5=`ok`（must_run）、`alerts=6`（S1 critical + S2/S3 warning + 异常指标） | ✅ |
| 4 | **非交易日不写快照不发告警** | `--trade-date 2026-11-29`（周六，不在 trade_calendar）→ 静默退出 rc=0，health.db 未创建、alerts 未创建 | ✅ |
| 5 | **连续 3 日全绿** | 11-25/26/27 各造戳跑 → 9 条 `data_freshness` 全 `passed=1`、`level=info` | ✅ |
| 6 | **一条命令 10 日红黄绿** | `run_daily_chain.py report --days 10` → 红黄绿（🟢/🟡/🔴）汇总 + json/md 落 report 目录 | ✅ |

**判定：六条全过。**（交付自陈 `acceptance_results.json all_pass=true` 与我独立复跑一致；我首次重跑 acceptance 脚本时因环境残留锁进程报 `database is locked`，属测试环境污染、非编排器缺陷，清理后逐条独立复跑确认成立。）

---

## 三、B 段：清单驱动可扩展（**硬要求，专项，全过**）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| R-B-1 | 不硬编码 S0~S5 | `grep -nE "S0_|S1_daily|S2_derived|S3_minute|S4_health|S5_failure"` 源码 → **0 命中**（仅 docstring 概念性提及）；执行按 `type` 字段 + `depends_on` 拓扑排序 | ✅ |
| R-B-2 | 加链=改清单不改代码 | 向 yaml 追加 `S9_dummy_probe`（type=command, `echo`），**源码 md5 前后一致** `fadaf5c0f6ff93ec321be6dcce7cd289`；编排器不改一行即识别并执行：`S9 status=ok, tail=QA154_DUMMY_STEP_EXECUTED`，overall=done | ✅ |
| R-B-3 | 三情形注释 + 三纪律 | `config/daily_chain.yaml` 注释含情形 A/B/C + 幂等/失败传播/禁新旧并行 | ✅ |

**判定：硬要求全落地。** 无源码改动、仅改清单即可挂入新环节，可扩展性成立。

---

## 四、C 段：三条已定口径 + 缺数据 null 不 0

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| **R-C-1** | 事件驱动 + **21:30 兜底告警后退出** | `grep deadline_local scripts/run_daily_chain.py` → **仅 L11 docstring 提及，源码从不读取 `cfg["runtime"]["deadline_local"]`**。wait 循环只用 CLI `--wait-timeout-sec`；到达戳超时未到 → `stamp_ok=False` → 直接 `return status=blocked_no_stamp`，**不调用 send_alert**。yaml `deadline_local: "21:30"` 是声明但未被代码消费 | ⚠️ **缺口** |
| R-C-2 | 交易日判定 = trade_calendar 存在性 | `grep is_open / weekday` → 仅 docstring，无逻辑判定；`cmd_run` 用 `today not in cal` 判定 | ✅ |
| R-C-3 | S4/S5 must_run | T3 中 S1 失败，S4/S5 仍 `ok`（must_run=true） | ✅ |
| R-C-4 | 缺数据 null 不 0 | `lag_trading_days` latest 空 → `None`；min_bar `latest_date=null, lag=null`（非 0） | ✅ |
| R-C-5 | 分钟线只检测不入库 | `grep INSERT/UPDATE min_bar` → 0 命中；min_bar 仅经 `read_table_freshness` 只读 | ✅ |

**R-C-1 缺口详述（不阻断，登记为 CAVEAT）**：派单 §三 已定口径第 1 条明确「21:30 定时兜底告警」，交付件 §2.2 也写「越过 `runtime.deadline_local`（21:30）仍未到 → 发兜底告警后退出」。但源码 `run_chain` 的到达戳等待分支（L292-302）仅实现阻塞等待 + CLI 超时返回 `blocked_no_stamp`，**没有任何读取 `deadline_local` 时间、或在超时后调用 `send_alert` 兜底告警的路径**。`deadline_local` 是 yaml 声明的悬空字段，未接线。
**影响评估**：不阻断六条验收（A2/A1 均不依赖兜底告警）、非红线、核心编排功能完整；缺口限于「到达戳迟迟未到时不会主动告警」，属告警完备性问题。建议第 5 件挂 timer 时补齐（按 deadline_local 计算剩余秒数、超时发告警），或由 PM 裁定以 CLI `--wait-timeout-sec` 替代 21:30 时钟口径。

---

## 五、D 段：边界守卫（全过）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| R-D-1 | 零写 PROD | 交付时窗 md5 `7cc9f484…`（prod_md5_before/after，自洽）；复核期间 PROD md5 `1c2602dd…`（11-30 20:00 dsde155 正常写 11-30 日线，PM-798 已查明，**不计本单违规**）；我的独立复跑全程只读，PROD md5 稳定未变 | ✅ |
| R-D-2 | 原型 sha256 不变 | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b`（基准一致，ui-prototype 两处均此值） | ✅ |
| R-D-3 | monitor_tasks.py 未改 | `git diff` 零命中 | ✅ |
| R-D-4 | 体检单写独立 health.db | `config` health_db=`data/daily_chain/health.db`；编排器源码无任何 `fusiontrader.db` 写语句（INSERT/UPSERT 0 命中） | ✅ |
| R-D-5 | 不判 gate/OOS/admission | 交付件 §四 边界声明在位，未触碰 | ✅ |

**红线触碰 0 条。**

---

## 六、E 段：粗评 CAVEAT 核实（不阻断，登记）

- **生产 health.db 空 → 报告「0 交易日」**：核实成立——`data/daily_chain/health.db` 存在但无正式跑链数据（测试数据归档于 `data/dsde239/test_health.db`）。属未挂 timer 的预期，待第 5 件正式跑链后填充，非缺口。
- **backfill 批量未实测**：核实交付件 §四 已如实登记，归第 4 件事（派单 §七 边界内），非缺口。
- 以上两项与粗评一致，CAVEAT 如实，无隐瞒。

---

## 七、边界声明

- 只读：生产库 `mode=ro&query_only=1`；未写 `data/fusiontrader.db`、未写 `data/daily_chain/`（测试写独立 test_health.db + 我方 dsqa154 取证目录）；未改 `scripts/run_daily_chain.py`、`config/daily_chain.yaml`（源码 md5 前后一致 `fadaf5c0…`）、交付件、粗评、复核单；未 `git add`
- 测试用隔离 testcfg（echo 模拟 S1/S2，不写 PROD）；临时取证 `data/dsqa154/`（出仓即清，不入 git）
- 未判 gate/OOS/admission 可用性；R3/R6 未消耗
- 本报告不覆盖任何他人结论原文

---

## 八、结论：**PASS_WITH_CAVEAT（放行）**

DS-DE-239 数据链编排器独立复核：**A 段六条验收全过（独立复跑，非交付自述）、B 段清单驱动硬要求全过（含 dummy step 改清单不改代码实测）、D 段边界守卫全过**；**C 段 R-C-1「21:30 兜底告警」未在源码落地**（yaml 声明但未接线，到达戳未到仅静默 blocked、不发兜底告警），登记为 CAVEAT。**红线触碰 0 条，无阻断功能缺陷。** 建议 PM 结案评审放行，C-1 缺口随第 5 件挂 timer 补齐。

*测试/质量 · 2026-12-01 · DS-QA-154 · DS-DE-239 · **PASS_WITH_CAVEAT（放行）** · 红线 0 · A六条全过+B专项全过+D全过 · C-1 兜底告警未实现（CAVEAT）· 零写库零改码 · R11*
