# 派单：DS-QA-185 · DS-DE-258 独立复核（停更数据取数自动化收编进 daily_chain）

- 线别：系统线 · 角色：测试/质量 · 索引 #537 · 派发回合 PM-933
- 依据：PM-933 粗评 PASS（daily_chain.yaml + run_daily_chain.py 代码改动，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DE-258-停更数据取数自动化收编进daily_chain-数据工程.md`（2026-12-03 10:57，台账 DE-264）+ `粗评-DS-DE-258-停更数据取数自动化收编进daily_chain-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsde258/`（design_batch1.md + 4 run json）

## §一 复核范围

1. **yaml 独立复算**（只读）：
   - `config/daily_chain.yaml` 16 step = 9 既有（S0/S0b/S1/S2b/S3/S4/S5/S6/S7）+ 7 新增（S_fetch_lhb_detail/S_fetch_xdxr/S_fetch_yjyg/S_fetch_dzjy/S_fetch_yjkb/S_fetch_macro/S_check_live_tables）
   - 新 step depends_on=["S1_daily_increment"]、must_run=false；既有 step 零变化（diff 仅新增）
2. **链跑实跑核验**：run json 4 份（10:50~10:55）——only-steps 隔离实跑，6 取数 step 全部 ok（lhb +77→12-02 / xdxr +9）；禁整体偷跑全链实证
3. **库面写入**（只读 mode=ro）：
   - stock_lhb_detail：258,198 / max 2026-12-02
   - stock_xdxr_event：51,311 / max 2026-12-11
   - stock_yjyg_report：105,256 / max 2026-12-02（幂等重跑值不变）
   - stock_dzjy_detail：219,480 / max 2026-12-02
   - stock_yjkb_report：34,916 / max 2026-11-06（源无新增如实 0）
4. **写库纪律**：仅增量 INSERT/INSERT OR REPLACE；零 DELETE/重建/ALTER/to_sql(replace)；guard EXIT=0
5. **反例**：C1 既有 step 零变化 ✅ / C2 must_run=false 不阻塞主链 ✅ / C3 依赖真实接线 S1（非 S4/S5 假门）✅
6. **退役清单核验**：de082_ingest_xdxr（to_sql replace 损伤）→ r8_backfill 替代；de035_ingest_lhb（一次性迁移）→ b_backfill 替代
7. **取证时序**：交付件 mtime 12-03 10:57 > 派单 12-02 12:28；三必答齐全

## §二 复核约束

- 只读连库 `file:data/fusiontrader.db?mode=ro&immutable=1`，不写库、不改任何交付件/派单/yaml/脚本
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-933 · DS-QA-185 · DE-258 独立复核*
