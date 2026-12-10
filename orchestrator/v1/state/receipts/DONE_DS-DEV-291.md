---
task_id: DS-DEV-291
stage: dev
role: dev
---

# 完成回执：DS-DEV-291（dev 阶段，角色 dev）· live 实盘接口 + 前端接线

- 交付件：虚拟团队/流转/交付-DS-DEV-291-live实盘接口与前端接线-开发.md
- 派单：虚拟团队/流转/派单-DS-DEV-291-live实盘接口与前端接线-开发.md（PM-1240）；R11 预取 DS-QA-261
- 取证：data/dsdev291/（build.log、interaction.log/json 16/16、live_db_readonly.log、verify_086r.log、截图 4 件；0 空件）
- 改动：web/server.py（+LIVE_DB/live_ro 与 4 个 /api/live/* 只读接口）；web/src/api.ts（live 类型与方法）；WatchView（pos/attr/trade 改 live）；BacktestView（模拟盘页 SIM 成交表）；新增 web/evidence_291_live.mjs
- 实测：trades 433、positions 3（澳洋顺昌待核/中顺洁柔/康强电子）、equity 1 期（总资产 15906.45）、cash-flow 228；实盘页读 live 并显示 6 卡与成交表；已匹配行→个股抽屉 5 页签，待核行→待核说明；SIM 61 笔移模拟盘页；console 0
- 只读：live md5 `32c10075…` 前后一致、mtime 未变、query_only 写被拒；PROD/SIM md5 未变
- 机器断言：`node evidence_291_live.mjs ../data/dsdev291` → total=16 pass=16 fail=0；086R 80/80 OK
- 反例：R1 未用 SIM 冒充实盘 / R2 待核不猜 code / R3 缺失「—」不填 0 / R4 未写库
- 口径：positions 按派单公式（买入累计−卖出累计>0）实现；与 equity 快照（仅康强电子）差异如实并列，待 DS-DE-292 契约裁定；单票市值/浮盈亏无现价源显「—」
- 遗留：DS-DE-292 契约未到；290 的 J2c/J2c2（SIM 结算弹窗）被本单 live 化取代
- 边界：未改台账/索引/流水/角色文件；未 commit/push
- 结论：交付完成，待 PM 粗评与 R11 DS-QA-261
- 产出会话：开发（本会话）
