# 派单：DS-QA-252 · 独立复核 DS-DE-288（数据源补充与新鲜度修补·返工后终态）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-252（索引 #603 备注，系统线测试/质量）
**R11 类型**：R11 独立复核（写库 carry-forward + 定时任务链路 + 数据侧代码改动）
**上游**：DS-DE-288（#603，返工后终态，PM-1230 派 R11）

## 一、任务说明

- **复核对象**：DS-DE-288（#603）返工交付件 `交付-DS-DE-288-返工-生产调度落地与新鲜度实测-数据工程.md` + 原始交付件 R7 追加 + 取证 `data/dsde288r/C2/` + 库内实测
- **缺陷来源**：PM-1188 核收 PARTIAL（E3/E4 未过转返工）；返工后 PM-1229 亲测 PASS
- **PM 自查结论**：PASS（PM-1229/1230，PROD position_snapshot MAX=2026-12-08 真实 close 重算、F2 重跑 19ok/0fail/0skip 全绿）
- **本单任务**：R11 独立复核，不得替代 PM 自查，须给出 PASS/FAIL 必附命令+输出

## 二、判据 E1~E6 + R1~R4（返工后终态）

- **E1 生产调度落地**：daily_chain 12-08 全链跑通（S0b→S1→S2→S2b→S_refresh→S_sync→S3→S7→S_backfill→S4→S5），systemd unit 部署口径（repo 内 scripts/systemd/ 修正件，PM 部署另计）
- **E2 数据源补充**：5 空态实例（sec:quad/attr:piebox/perf:curve/perf:mheat/perf:pheat）真实数据源/计算入口在位，接口只读
- **E3 新鲜度实测**：stock_limit_up/stock_lianban/stock_zhaaban/market_snapshot/daily_market_cap MAX 推进到 2026-12-08（PM 库内 select max() 复核）
- **E4 持仓快照**：PROD position_snapshot MAX=2026-12-08（sh.600000 quantity=4600/cost_price=11.0216 逐字保留、close_price=10.27 真实、unrealized_pnl=-3457.38 重算、price_fallback_count=0）；SIM MAX=2026-12-09（授权 carry-forward，PM 裁定接受）
- **E5 定时任务**：S_refresh_position_snapshot / S_sync_account_snapshot 调度形态在位，幂等 skip 正常
- **E6 取证**：data/dsde288r/C2/ 非零取证（写前快照、md5 前后对照、独立核验脚本输出）
- **R1 红线**：无造数（adj_factor 零默认值 1.0、缺失「—」不填 0）
- **R2 红线**：无 gate 绕过（fail-closed 保守拒绝保留）
- **R3 红线**：口径未改（routeA adj_factor 递推、min_bar 有界计数判定口径不变、carry-forward 真实 close 重算）
- **R4 红线**：无既有清洗/填充逻辑改动

## 三、独立性要求

- PM 亲测结论仅作对照，QA 独立重跑（库内 select max()、F2 run json、md5、写前快照存在性）
- 154 个 adj_factor 口径污染码（sz.000805/sz.000787/sh.600003 保留 NULL）登记为披露项，不判 FAIL（另单挂 item #18 待用户裁定）
- F3-④ 四张事件表（stock_yjkb_report/stock_st_period/universe_snapshot/share_capital）按用户裁定「口径已如实」结项，monitor 四表 critical 归口径披露项，不判 FAIL
- 不采信开发/数据自述，独立验证

## 四、派发信息

- **R11 适用**：写库 carry-forward + 定时任务链路 + 数据侧代码改动
- **结案判据**：E1~E6 全过 + R1~R4 全拒 + 用户视觉确认（数据补齐后终验，与 DS-DEV-086 同门）

---

*项目经理（PM） · 2026-12-09 · DS-QA-252 · 独立复核 DS-DE-288*
