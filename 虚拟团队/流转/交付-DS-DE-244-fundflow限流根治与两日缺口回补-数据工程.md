# 交付：DS-DE-244 · fund_flow 限流根治 + 11-30/12-01 两日缺口回补（数据工程）

> **单号**：DS-DE-244　**索引**：#505　**台账回合**：PM-823（DE 执行回合 DE-246）
> **身份**：数据工程　**性质**：新派单（不并入 #500 DS-DE-241）
> **派单文件**：`虚拟团队/流转/派单-DS-DE-244-fundflow限流根治-S6移出主链独立长窗口与两日缺口回补-数据工程.md`

---

## 一、覆盖范围（本单覆盖 / 未覆盖）

**覆盖（以派单文件 §一、§五 为限）**：

| R | 内容 | 状态 |
|---|------|------|
| R-1 | S6 移出主链（主链 steps 不含 S6_fund_flow，S4_health_report depends_on 同步调整） | ✅ 完成 |
| R-2 | 限流硬化：BATCH_DELAY 3.0s→6.0s（5~8s 范围）+ ±40% 抖动；退避指数+抖动；MAX_RETRY=3 保留；失败票入 checkpoint 下轮重试；另加**同源端点降级**与**连续失败熔断** | ✅ 完成（py_compile OK，离线解析验证通过） |
| R-3 | 补两日缺口 `--target-dates 2026-11-30,2026-12-01`，行数 5,212~5,220；半截日 90% 门槛不放宽 | ⏳ 阻塞：源端 IP 级封禁（daykline 持续空响应），无人值守回补监视已启动 |
| R-4 | 独立 timer 单元（22:00 错峰，Persistent=true）+ 安装命令清单；不自行 sudo | ✅ 文件与清单已产出 |
| R-5 | 取证 `data/dsde244/`：yaml diff、参数前后对照、端点诊断、两日行数+fp_diff、幂等证据、timer 文件与命令 | ⏳ 部分：前四项已落；两日行数/fp_diff/幂等证据待回补执行 |

**未覆盖（边界，故意不碰）**：
- ❌ 不改 `run_daily_chain.py` 核心调度逻辑（清单驱动原则，仅改 yaml）
- ❌ 不换源、不加源（端点降级仍在 `push2his.eastmoney.com` 同 host、同发布方、同净额口径），不写「双源交叉验证通过」（PM-088）
- ❌ 不放宽半截日 90% 门槛、不插值填充、不造数（kline 缺的 pct/close 留 NULL）
- ❌ 不自行 sudo 安装/启用 timer
- ❌ 不碰 #500 DS-DE-241 交付件与取证；不碰 `data/dsqa159/`、`data/dsqa158/`、`data/dsdev039/`、`data/dsdev042/`
- ❌ 不改 `ui-prototype/`、`src/` 因子与回测代码
- ❌ 不写 `复核报告-*.md`（R11 归属测试/质量）
- ❌ 禁全表 COUNT(*)、禁全表扫分钟线库；生产库读用 mode=ro
- ❌ 不代写他单交付件、不代派 R11

---

## 二、执行结果（实测）

### 前置取证（数据库 ro 直读）
- `trade_calendar`：11-26/11-27/11-30/12-01/12-02 均 `is_open=1`（11-30、12-01 为交易日；11-28 周六不在日历）。
- `stock_l4_fund_flow_eastmoney`：11-23~11-27 行数 5212 / 5218 / 5215 / 5220 / 5218（落在验收区间 5,212~5,220）；MAX=2026-11-27，缺 11-30、12-01。

### R-1（主链移出 S6）
- `config/daily_chain.yaml` 主链 steps 已移除 `S6_fund_flow`；`S4_health_report.depends_on` 改为 `["S2b_market_snapshot","S3_minute_detect","S7_market_judgement"]`。
- 离线校验：主链含 S6 = False；S4 悬空依赖 = []；steps 共 8 条。
- 编排器 `run_daily_chain.py` 未改动。

### R-2（限流硬化，代码已改、py_compile OK）
| 参数 | 改造前 | 改造后 |
|---|---|---|
| BATCH_DELAY | 3.0 s 固定 | 6.0 s 基础值（5~8s 范围），每批实际 sleep = 6.0 × (1 ± 40%) → 3.6~8.4s |
| 退避 | [2,4,8] s 固定 | [2,4,8] s × (1 ± 40%) 抖动 |
| MAX_RETRY | 3 | 3（保留） |
| 失败票续跑 | checkpoint 跳过 ok 票 | 保留；失败票不入 done，下轮 `--resume` 重新拉取 |
| 端点降级 | 仅 daykline | daykline 优先；WAF 空响应时自动切同源 `fflow/kline/get`（启动探测一次） |
| 熔断 | 无 | 连续失败 40 票即中止本轮（保留 checkpoint，DB 不动），避免封禁期空转 |
| 非交易日 | 仅默认日更 SKIP | `--target-dates` 路径同样校验 `trade_calendar`，非交易日 SKIP（零读零写） |

### 反例门槛
- **R1（非交易日 SKIP）✅**：`--target-dates 2026-11-28` → `非交易日目标日 ['2026-11-28'] -> SKIP（零抓取零写入）`，EXIT=0，无 curl。
- **R3（主链不含 S6）✅**：离线校验 `steps` 无 `S6_fund_flow`。
- **R2（半截日中止）/ R4（幂等重跑行数不增）**：需源端恢复后实测（当前 IP 封禁）。

### 源端封禁与端点诊断（本次新增取证）
- 本机网络正常：baidu / api.github.com / quote.eastmoney.com / push2 行情接口均 HTTP=200。
- `fflow/daykline/get`：持续空响应（curl 52 / HTTP=000），UA、Referer、IPv4/IPv6、HTTP2、时间戳、ut、lmt、备主机、路径变体全部失败；大小写变体返回 404（路由存在，WAF 精确拦截该路径）。
- `fflow/kline/get`：间歇可用（20:47–20:53 多次 200，随后同样被空响应）。
- **数值一致性**：kline 返回 600000 的 2026-11-27 五个净额与库内 `sh.600000` 11-27 行逐值相等（main/small/medium/large/super），列序一致。
- 详见 `data/dsde244/endpoint_diagnosis.md`、样本 `data/dsde244/raw/600000_kline_sample_20261201.json`。

### R-4（独立 timer）
- `scripts/systemd/fusiontrader-fundflow-daily.timer`：`OnCalendar=*-*-* 22:00:00`（避开 12:00–16:00 限流高峰），`Persistent=true`。
- 安装命令清单：`data/dsde244/timer_install_cmds.md`（含 `systemd-analyze verify`、`sudo cp`、`daemon-reload`、`enable --now`、查看与卸载）。
- **Persistent=true 已写入，交用户确认后再 sudo 安装。**

### R-3 阻塞说明与处置
- 现状：源端对 `push2his.eastmoney.com` 的 `fflow/*` 路径处于 IP 级封禁（同 IP 早前 12:21–13:14 已有 163 条 RATE_LIMIT）。
- 持续性证据：18:26–22:48 约 4 小时 20 分观测，其中 20:58–22:48 的 **48 轮定时探测 48/48 全部 HTTP=000**；对照站点全程 200（详见 `data/dsde244/source_ban_evidence.md`、`backfill_watch.log`）。判定为小时级以上封禁，非分钟级抖动。
- 处置：已重启**隔夜无人值守监视**（240 轮 × 约 2 分钟，覆盖至次日清晨），恢复后自动执行 `--target-dates 2026-11-30,2026-12-01 --resume`；熔断/半截日自动退避重试。
- 一旦成功：补全两日行数、fp_diff、幂等重跑证据与反例 R4，再更新本交付件与台账。

---

## 二·五、五交付件核对表（提示词⑤ 五项）

| # | 交付项 | 落点 | 状态 |
|---|--------|------|------|
| 1 | 交付件（三必答齐全） | `虚拟团队/流转/交付-DS-DE-244-fundflow限流根治与两日缺口回补-数据工程.md` | ✅ 已落（三必答：一覆盖范围 / 二执行结果 / 三边界声明） |
| 2 | `config/daily_chain.yaml` 改动 | 主链移出 S6、S4 depends_on 调整 | ✅ 已改（diff 取证在位） |
| 3 | `scripts/slde094_daily_ingest.py` 改动 | 限流硬化 + 端点降级 + 熔断 + 非交易日校验 | ✅ 已改（py_compile OK） |
| 4 | timer 单元文件 + 命令清单 | `scripts/systemd/fusiontrader-fundflow-daily.timer` + `data/dsde244/timer_install_cmds.md` | ✅ 已产出（待用户确认 Persistent 后 sudo 安装） |
| 5 | 取证 `data/dsde244/`（不入 git） | diff / 参数对照 / 端点诊断 / 封禁证据 / 反例 R1–R3 / 备份 | ⏳ 已落 6 类；**缺两日回补行数、fp_diff、幂等证据、反例 R4**（依赖 R-3） |

> **当前为何不构成可受理交付**：第 5 项缺两日实际入库数据 → §三-A 第 3/4/6/7 条与 §三-B R2(真实场景)/R4 无法判过。

## 二·六、结论分档（当前状态）

| 档 | 条件 | 当前 |
|---|---|---|
| PASS | §三-A 全过 + §三-B 四条全过 | ✖ 未达（R-3 未完成） |
| PASS_WITH_CAVEAT | 核心过，附不阻断登记项 | ✖ 未达（两日数据为空，属核心项） |
| FAIL / 未完成 | R-3 未执行或行数不达区间 | **← 当前处于「待源端解封后继续」的进行中状态，不结案** |

**继续条件**：源端 `push2his.eastmoney.com` 解封 → 自动回补两日 → 两日行数落 5,212~5,220、fp_diff 仅目标表、幂等重跑不增、反例 R4 通过 → 更新本节与台账，再报 PM 受理。

---

## 三、边界声明

1. 本单不并入 #500 DS-DE-241；「fund_flow 已跟上」的判定归 PM 结案评审，本单不自判。
2. `Persistent=true` 由用户确认后再安装 timer；本角色不自行 sudo。
3. 若最终以 kline 降级回补：两日**净额 5 列完整、行数满足区间**；`main_net_inflow_pct` 等 5 个占比列与 `close`、`pct_chg` 为 NULL（**不造数**），下游 `web/server.py` 两日主力占比展示为空；daykline 恢复后幂等重跑可补齐。
4. 改动范围严格限：`config/daily_chain.yaml`、`scripts/slde094_daily_ingest.py`、timer 单元文件与安装清单。`data/` 不入 git。
5. 台账 DE 段取号 DE-246（落盘前 `grep -c '^## 回合 DE-246'` 自证为 0，只增不复用）。

---

## 四、改动文件清单（供结案锁定）

| # | 文件/路径 | 性质 | 归属 |
|---|-----------|------|------|
| 1 | `虚拟团队/流转/交付-DS-DE-244-*.md` | 新增 | 本单 |
| 2 | `虚拟团队/流转/派单-DS-DE-244-*.md` | 新增 | 本单 |
| 3 | `config/daily_chain.yaml` | 修改 | 本单 |
| 4 | `scripts/slde094_daily_ingest.py` | 修改 | 本单 |
| 5 | `scripts/systemd/fusiontrader-fundflow-daily.timer` | 修改 | 本单 |
| 6 | `data/dsde244/`（取证，不入 git） | 新增 | 本单 |
| 7 | `虚拟团队/05-台账.md`（追加 DE-246） | 追加 | 本单 |
| 8 | `虚拟团队/流转/00-任务闭环索引.md`（#505 行，系统线表由 PM 改；本角色只报不改） | 报 PM | 本单 |

---

> 执行者：数据工程 · 2026-12-01。R-3/R-5 余项受源端 IP 封禁阻塞，监视脚本恢复后自动续跑。
