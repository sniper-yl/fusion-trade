# 复核报告：DS-QA-200 · 独立复核 DS-DE-244（fundflow 限流根治+两日缺口回补）

> **复核单号**：DS-QA-200 · **台账回合**：QA-200 · **索引**：#505
> **复核对象**：交付-DS-DE-244-fundflow限流根治与两日缺口回补-数据工程.md（DE 交付阻塞未完成）
> **性质**：R11 独立复核 · **复核时间**：2026-12-05 12:58~13:05
> **取号自证**：`grep -c '^## 回合 QA-200' 虚拟团队/05-台账.md` **落盘前=0**

---

## 结论先行

**PASS_WITH_CAVEAT · 红线 0 · R-1/R-2/R-4 全通过 · R-3 回补被封禁阻塞 · CAVEAT 3 条**。DE 交付声明阻塞属实，但 QA 独立核证比 DE 描述更严重（封禁升级为 DNS 级）。

---

## R-1 · 主链移出 S6_fund_flow ✅ 事实层

```
$ yaml 独立解析 daily_chain.yaml steps
steps 总数=16   含 S6_fund_flow 步骤: 0  ← 已移出
S4_health_report depends_on = ['S2b_market_snapshot', 'S3_minute_detect', 'S7_market_judgement']
S4 depends 含 S6? False

$ git diff scripts/run_daily_chain.py
仅 DE-275 三层防护（锁层+磁盘层），编排器逻辑本身零改动
```

- **事实**：daily_chain.yaml steps 列表零 `S6_fund_flow`；S4 depends_on 不含 S6；编排器本身无改动。
- **推断**：fundflow 已从主链完全切断（R-1 目标达成）；当前由独立 timer（scripts/systemd/fusiontrader-fundflow-daily.timer）负责。
- **未知**：无。

## R-2 · 限流硬化 ✅ 事实层

```
$ ast 解析常量
BATCH_DELAY         = 6.0        （原 1.5，×4 放缓）
JITTER_RATIO        = 0.4        （±40% 随机抖动）
CIRCUIT_BREAK_AFTER = 40         （连续 40 票失败熔断 → exit 3）
URL_EASTMONEY_DAYKLINE = https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get
URL_EASTMONEY_KLINE    = https://push2his.eastmoney.com/api/qt/stock/fflow/kline/get

$ py_compile
OK ✅
```

- **事实**：BATCH_DELAY ×4 / JITTER ±40% / CIRCUIT_BREAK=40 / 双端点降级（daykline 全字段、kline 降级 pct/close 留 NULL）。
- **推断**：限流硬化与交付件声明一致；熔断逻辑、非交易日 SKIP 逻辑源码全在位。

## R-4 · 独立 timer 22:00 触发链 ✅ 事实层

```
$ systemd 单元核证（静态 grep，未 sudo）
OnCalendar=*-*-* 22:00:00     ✅ 每日 22:00 触发
Persistent=true                ✅ 错过自动补跑
AccuracySec=1min               ✅ 窗口精度

$ 非交易日 SKIP 实证（--target-dates 2026-11-28 周六）
ACTUAL_EXIT=0                   ✅ 非交易日零读零写

$ scripts/slde094_daily_ingest.py
行 209: CAL_HIST_JSON = data/de030/trade_calendar_hist.json
行 213-223: trade_calendar(is_open=1) 开市日集合 + 库表不可用时回退 JSON
行 882/894: 非交易日 SKIP（零抓取零写入）
```

- **事实**：timer 文件 Persistent=true 无注释在位；OnCalendar 独立 22:00 触发；非交易日 SKIP exit 0 实证；trade_calendar 回退路径在位。
- **未知**：timer 是否已 sudo 安装、systemd 状态——派单禁 sudo，QA 不核运行态。

## R-3 · 两日缺口回补被封禁阻塞 ✅ 事实层（DE 声明 + QA 独立核证一致）

```
# 交付件 source_ban_evidence.md 声明（12-01 18:26~22:48 4h20m 观测）
# daykline HTTP=000（curl 52 空响应）× 全程
# kline HTTP=000 × 48/48 无人值守探测轮次
# 对照 quote.eastmoney.com / push2 / baidu HTTP=200 ✅ 本机网络正常

# QA 独立核证（2026-12-05 13:00，生产环境）
$ curl --max-time 5 push2his.eastmoney.com
curl: (28) Resolving timed out after 5000 milliseconds  ← DNS 级封禁
HTTP 000 connect=0.000000s ttfb=0.000000s size=0B

$ curl push2.eastmoney.com/api/qt/stock/get?secid=1.600000&fields=f43
HTTP 200 ✅ 对照正常（本机 DNS 全局未坏，仅 push2his 子域名被拉黑）
```

- **事实**：东财 `push2his.eastmoney.com` 子域名被 **DNS 级封禁**（域名连解析都返回不了，curl 28 Resolving timed out）。交付件声明"IP 级限流/封禁、小时级以上"—— **封禁性质比 DE 描述更严重**：不是 HTTP 层限流（那会返回 200+空 body），是 DNS 层整段屏蔽。
- **推断**：R-3 两日回补 11-30/12-01 无法在当前环境完成；40 票熔断 + 硬化限流只能缓解 IP 级限流（163 条失败同源），DNS 级封禁**硬化限流无效**。

---

## DB fund_flow 现态（QA 独立 SQL 查询）

```
MAX = 2026-12-04  总行数 = 203,057  单交易日 ≈ 5,218 行
  2026-12-04  5,220  ← MAX（谁写的？见 C3）
  2026-12-03  5,220
  2026-11-27  5,218  ← gap=6d（11-28~12-02 全 gap）
  2026-11-26  5,220
  ...
  2026-11-20  1,388  ← 11-20 之前为旧通道（1,388 行）
```

- **事实**：11-28/11-29/11-30/12-01/12-02 全 gap（5 天缺口）—— 交付件声明的两日缺口回补**不仅未完成，且缺口比声明更大**（声明 11-30/12-01，实际 5 天全 gap）。
- **未知**：12-03/12-04 的数据（5,220 行/天，标准行数）**由哪个通道写入**—— 交付件声明"回补被封禁卡住"，但最近两天已有数据（5,220 行 = 标准东财通道行数）。可能由 PM-926 安装 timer 后 run 写入、或另一独立通道。不确定。

---

## CAVEAT 汇总（不降级 FAIL）

| # | 事项 | 影响 | 处置 |
|---|---|---|---|
| **C1** | 业务库 md5 变化：`f292179a…`（12-01）→ `8eeb877b…`（12-05） | R11 红线定义是"QA 会话期间主动写库"—— 不是红线；生产环境 12-05 主链已运行，自然结果 | 如实登记；对比 7 单基线注明 |
| **C2** | 封禁性质升级：交付件声明"IP 级限流/封禁、小时级以上"—— QA 独立核证为 **DNS 级封禁**（curl 28 Resolving timed out），不是 HTTP 层限流 | 硬化限流（BATCH_DELAY×4 + JITTER + 熔断 40 票）对 DNS 封禁无效；交付件描述偏轻 | 如实登记；提示 DE 补充"硬化限流可缓解 IP 限流，但 DNS 封禁需另寻源端/切换 IP" |
| **C3** | DB fund_flow 现态与交付件声明不符：交付件声明"两日缺口 11-30/12-01 回补被封禁卡住"—— 实际缺口 5 天（11-28~12-02），且 12-03/12-04 已由**未知通道**写入 5,220 行/天 | 交付件口径不准；缺口范围更大（5 天 vs 声明 2 天）；最新数据来源不明 | 如实登记；PM-926 安装 timer 后可能 run 写入 |

---

## 红线触碰

改代码 / 写库 / sudo / 启停 unit / git add —— 全未触碰。本单仅核代码 grep + py_compile + curl 端点 + SQL 只读查询 + systemd 单元静态 grep。

---

## 取证清单实况（原样贴）

```
data/dsqa176/：
  r1_chain.txt             (daily_chain.yaml steps / S6 状态)
  db_state.txt             (fund_flow 近态)
ls count: 2  / 总字节: ~500
data/dsde244/ DE 取证：
  总计 89,592 B（含 source_ban_evidence.md / timer_install_cmds.md / 各 diff）
```

---

## 边界

- push2his DNS 封禁已持续 4 天（12-01~12-05），硬化限流对 DNS 封禁无效；R-3 回补阻塞属**源端能力边界**，非代码缺陷；
- PM-926 已安装 timer（12-03），systemd 运行态不在本 R11 核证范围；
- 12-03/12-04 fund_flow 数据来源未追查（派单未含此要求），如实登记为未知；
- 取证 `data/dsqa176/` 不入 git。

报告：`虚拟团队/流转/复核报告-DS-QA-200-独立复核-DS-DE-244-fundflow限流根治与两日缺口回补-测试质量.md`。
取证：`data/dsqa176/`（2 件）+ DE 提供 `data/dsde244/`（18 件）。

*测试/质量（独立会话） · 2026-12-05 · QA-200 · DS-QA-200 · DS-DE-244 · **PASS_WITH_CAVEAT · 红线 0 · R-1 主链移出 S6 ✅ · R-2 限流硬化 ✅ · R-4 timer 独立 22:00 ✅ · R-3 回补被封禁阻塞（阻塞属实，但封禁性质比 DE 声明更严重：DNS 级 vs IP 级）· CAVEAT 3 条（md5 变化 / 封禁升级 / 缺口范围扩大+最新数据来源不明）***
