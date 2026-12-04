# 复核单：DS-QA-197 · 独立复核 DS-DE-264（fundflow 韧性收口）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（写库+代码改动，必派）
> **前置**：PM 粗评 PASS_WITH_CAVEAT（`粗评-DS-DE-264-fundflow韧性收口-PM.md`，PM-972）
> **复核对象**：`交付-DS-DE-264-fundflow韧性收口-数据工程.md`（mtime 17:52）+ `scripts/slde094_daily_ingest.py`（修改）+ `scripts/backfill_watch.sh`（新增）+ `scripts/systemd/fusiontrader-fundflow-daily.service`（修改）

## 一、R11 五重点

1. **E3 数据独立复点**：只读查库 12-04 行数/source 分布/东财 11-23~27 五行零改动（对照派单前基线 5,212~5,220）；主力勾稽抽 ≥20 票（ths 源净额字段）
2. **E4 切源链独立重跑**：`--dry-run` 复跑三级降级（东财仍封则天然复现）；核 R7 动态选源符合性=探测决定源、非硬编码假定东财可用
3. **E5 熔断指纹代码级独立审**：封禁指纹（RemoteDisconnected/ConnectionReset+push2 host）→ 不重试；429/超时→退避带 jitter；构造/找日志实证两分支
4. **E6 unit 文件独立审**：RestartPreventExitStatus=3 / RestartSec=1800 / StartLimit 段位 [Unit] / ExecStopPost 告警分支语法 `systemd-analyze verify` 或干读——**部署态实测归 PM/用户 sudo，QA 审文件正确性**
5. **E8 watch 动态缺口**：`get_gap_dates()` 逻辑独立复算（当前应返回 11-30~12-03 四日）；探测节流 ≥60s 声明实证

## 二、CAVEAT 独立判定（最高优先级）

- **C-1 新浪端点**：DE 报 `CN_Bill.getBillList` 空响应 NOT_RUN；PM 实测 `MoneyFlow.ssl_qsfx_lscjfb` 有值（opendate/netamount，单票按日历史）。**QA 独立复测该端点**（≥3 票×多日），判定：①端点确实可用→E2 属「端点选型缺陷非源不可用」，四日缺口有「不等解封」路线；②端点也不稳→维持等东财解封结论。给处置建议（不代拍板）。
- **C-2 档位 NULL**：核 ths 行档位字段 NULL 非 0 填充（R1 合规）。

## 三、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | ths 行混入东财同 (code,trade_date) | 库内无重复键跨源行（SQL 实证） |
| R2 | 熔断码 3 仍被 Restart 拉起 | unit 文件 RestartPreventExitStatus=3 在位 |
| R3 | watch 脚本写死日期 | get_gap_dates 动态实读 |
| R4 | 探测间隔 <60s 高频打封禁端点 | 日志时间戳间隔实证 |

## 四、交付要求

`复核报告-DS-QA-197-独立复核-DS-DE-264-fundflow韧性收口-测试质量.md` 落 `虚拟团队/流转/`；首屏三要素+mtime 晚于本复核单；取证 `data/qa197/`（wc -c 非零）。

*PM · 2026-12-04 · PM-972 · 复核单 DS-QA-197*
