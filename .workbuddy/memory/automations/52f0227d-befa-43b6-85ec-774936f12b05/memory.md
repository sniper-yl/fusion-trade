# 自动化执行记录：开盘前后台任务验证与异常止血

## 2026-11-24 09:44~09:52 首次执行
结论：四项全部正常，零止血。台账 PM-515 已追加，工作日志 2026-11-24.md 已记录。
关键实况（供后续运行对照）：
- RealtimePoll 主进程 PID 22800，11-23 13:52 启动，活跃（CPU 增量>0）；任务 LastRun 常因夜间睡眠显示为唤醒补跑时刻（StartWhenAvailable=True），不是异常。
- 实时库 realtime_daily_snapshot 为 (code,trade_date) upsert 表，行数恒定≈成分数，验证取数要看 MAX(ingested_at) 推进，不看行数增长。首次查询可能遇 database is locked，加 timeout=20 + busy_timeout=18000 重试即可。
- DSDE116 采样器 DS-DE-149 修复逻辑（第 1/4 次探测重试）11-24 实测已生效，09:41 场 4 tick×3 files 正常。
- 生产库 md5 实况 7620ac73c05de56d2b960b88a63bd00b（≠旧先验 4c316448，11-23 已登记写库事实链，重新基线化待裁定）；后续运行勿拿旧锚点当判据。
- 无 deliverable 文件，结果仅落台账/日志。
