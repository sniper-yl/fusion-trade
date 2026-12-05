# 定时任务可靠性计划（PM 主管 · 2026-12-05）

> 目标：13 个 systemd timer 全部可正常运行、可靠获取数据。
> 依据：全表新鲜度审计（基准 2026-12-04）+ 12-01~12-04 事故复盘。

## 一、数据新鲜度现状（2026-12-05 审计）

### 当日齐（主链路，daily-chain 覆盖）
stock_daily(5219) / fundflow(5220) / market_snapshot / market_judgement /
stock_limit_up / stock_lianban / stock_zhaaban / lhb_detail(80) / dzjy_detail

### 设计口径滞后（非欠账，无需修）
| 表 | 最新 | 口径 |
|---|---|---|
| stock_yjkb_report | 2026-09-30 | 季频披露，披露季才更新 |
| universe_snapshot | 2026-11-20 | 月频调仓（rebalance_date） |
| share_capital | 2026-11-11 | 事件驱动（股本变动才有行） |
| stock_st_period | 2026-11-04 | 公告驱动（ST 区间变更才更新） |

## 二、真缺口与处置

| # | 缺口 | 根因 | 处置 | 状态 |
|---|---|---|---|---|
| 1 | fundflow 缺 11-30/12-01/12-02 | 东财 WAF 封本机 IP | Windows 换 IP 抓取 → CSV 回传 → DE 导入（派单已出） | 等回传 |
| 2 | daily-chain S0b 误杀全链 | adjfactor 20:49 完成 > chain 20:40 检查 | S0b 内部 600s 重试（PM-977 已修） | 已修待验证 |
| 3 | S3/S4/S5 超时崩链不落 json | run_step 无超时 catch | catch TimeoutExpired（PM-977 已修） | 已修 |
| 4 | 15 unit 无失败重试 | 配置缺失 | RestartSec=1800×3/24h 窗口（PM-979 已改） | **待 sudo 部署** |
| 5 | 网络/磁盘/锁无防护 | 脚本层裸奔 | 见下 §三，派单 DE 实施 | 本单 |

## 三、运行时三层防护（派单 DE 实施）

### 网络层（P0）
- 所有 HTTP 调用 timeout=(10,30)，超时即失败不挂死
- 失败退避重试 5s→15s→45s×3，仍败切备源（fundflow 已有，其余单源脚本补）
- 熔断：同端点 1h 失败≥5 次 → 熔断 30min，期间走备源/跳过+告警

### 磁盘层（P0）
- 写库前检查剩余空间 ≥500MB，不足 abort+告警
- 原子写：临时文件完整 → fsync → rename
- WAL checkpoint：实时库每 4h `PRAGMA wal_checkpoint(TRUNCATE)`

### 锁层（P1）
- 进程锁：同脚本 fcntl.flock，已启动则跳过（防并发撞锁）
- 启动时 WAL >1GB 先 checkpoint 再继续
- busy_timeout 统一 10000ms（已修）

## 四、验收判据（"可靠获取数据"的判定）

1. 连续 5 个交易日 daily-chain status=done，全表当日齐
2. 任一 timer 失败：unit 重试 ≤30min 内自愈，或告警触达 PM
3. fundflow 四日缺口补齐后，stock_l4_fund_flow_eastmoney 无空洞
4. 磁盘/网络故障时不静默丢数据：abort+告警，不写残数

## 五、分工

| 项 | 归属 |
|---|---|
| unit 部署（sudo cp + daemon-reload） | 用户 |
| Windows fundflow 抓取回传 | 用户 |
| CSV 导入 + registry 补数 | DE（派单已出：派单-fundflow缺口CSV回传导入） |
| 三层防护实施 | DE（本单派单） |
| 每日新鲜度巡检 | PM（scripts/_freshness_audit.py 已备） |
