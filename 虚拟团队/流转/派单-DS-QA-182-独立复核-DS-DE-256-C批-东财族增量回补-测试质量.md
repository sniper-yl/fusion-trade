# 派单：DS-QA-182 · DS-DE-256 C 批独立复核（东财族增量回补）

- 线别：系统线 · 角色：测试/质量 · 索引 #535 · 派发回合 PM-924
- 依据：PM-924 粗评 PASS（C 批 4 表增量回补，PM 独立复算零偏差，写库变更，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DE-256-C批-东财族增量回补-数据工程.md`（2026-12-02 20:25，台账 DE-269）+ `粗评-DS-DE-256-C批-东财族增量回补-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsde256/`（C 批追加 7 件 + A/B 批原有文件）

## §一 复核范围

1. **E1~E10 独立复算**（只读连库 mode=ro，不写库）：
   - stock_dzjy_detail：count=219,480 / max(trade_date)=2026-12-02（+509）
   - stock_gdhq_change：count=71,440 / max(change_date)=2026-12-01（+174）
   - macro_indicator bond 10Y：count=5,131 / max(as_of)=2026-12-02（+10）
   - stock_yjyg_report：count=105,256 / max(announce_date)=2026-12-02（+3）
   - stock_yjkb_report：count=34,916 / max=2026-11-06（无新增如实 0）
   - stock_consensus_eps：count=120 / max=2026-11-19（no-PK 阻塞不写）
   - share_capital：count=205,774 / max=2026-11-11（RED 改判 GREEN，不写库）
   - universe_snapshot：count=1,129,188 未变（策略线派生，不写库）
   - guard：`dsde125_integrity_guard.py --quiet` EXIT=0
   - md5（checkpoint 后）：9d341f23…
2. **写库边界**：仅 4 表增量 INSERT/INSERT OR REPLACE；无 DELETE/重建/ALTER；无 `to_sql(if_exists="replace")` 到目标表
3. **如实登记项核验**：consensus no-PK 阻塞不写、gdhq 456 票接口空响应如实记录、share_capital RED 改判 GREEN 依据、yjkb 无新增快报、CPI/PMI 未公布不改、bond 换 bond_china_yield 口径透明
4. **取证时序**：交付件 mtime 12-02 20:25 > 派单 12-02 12:30；三必答齐全

## §二 复核约束

- 只读连库 `file:data/fusiontrader.db?mode=ro&immutable=1`，不写库、不改任何交付件/派单/脚本
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-924 · DS-QA-182 · C 批独立复核*
