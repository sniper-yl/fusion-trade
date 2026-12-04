# 派单：DS-QA-176 · DS-DE-256 B 批独立复核（快照族增量回补）

- 线别：系统线 · 角色：测试/质量 · 索引 #535 · 派发回合 PM-915
- 依据：PM-915 粗评 PASS（B 批 5 表增量回补，PM 独立复算零偏差，写库变更，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DE-256-B批-快照族增量回补-数据工程.md`（2026-12-02 16:09:29）+ `粗评-DS-DE-256-B批-快照族增量回补-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsde256/`（B 批追加 7 件 + A 批原有文件）

## §一 复核范围

1. **E1~E7 独立复算**（只读连库 mode=ro，不写库）：
   - stock_lhb_detail：count=258,121 / max(trade_date)=2026-12-01
   - stock_lhb_seat：count=9,418 / max(trade_date)=2026-12-01
   - zs_index：count=604 / max(snapshot_date)=2026-12-02
   - concept_block：count=800 / max(snapshot_date)=2026-12-02
   - concept_membership：count=125,444 / max(snapshot_date)=2026-12-02
   - guard：`dsde125_integrity_guard.py --quiet` EXIT=0
   - R1 合规：零填充零插值，TDX 降级源口径差异如实申报
2. **写库边界**：仅增量 INSERT/REPLACE 目标表，无 DELETE/重建/ALTER，无 `to_sql(if_exists="replace")`
3. **如实申报项**：stock_industry RED（incon.dat 行业树缺失，R1 禁臆造）、hm_map/seat_label_dict MANUAL（人工维护字典）——不回补是否正确
4. **取证时序**：交付件 mtime 16:09:29 > 派单 12:30:45；取证 7 件 wc -c 全非零；三必答齐全

## §二 复核约束

- 只读连库 `file:data/fusiontrader.db?mode=ro&immutable=1`，不写库、不改任何交付件/派单/脚本
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-02 · PM-915 · DS-QA-176 · B 批独立复核*
