【交付】
任务对应：DS-DE-086（系统线数据工程）
线别：系统线
改了什么：
- 新表 `macro_indicator`：5121 行，含 CPI（nbs_cpi 当月/同比）/ PMI（nbs_pmi 制造业/非制造业）/ 无风险利率_中债10Y（chinabond，日度）；as_of CPI/PMI 按"次月15日"保守公布日（非统计月，禁前视）；利率 as_of=观测日
- `stock_lhb_seat` 补齐：最近交易日 2026-11-11 共 660 行（原始 730 行经 PK 去重），as_of=2026-11-12（下一交易日，满足 CHECK as_of>trade_date）
- registry 新增 2 行：`DA-BASE-10` (admission: system_only) / `DA-STR-11` (admission: system_only)
- 未写：`stock_lhb_seat_alias` / `stock_lhb_hm_map`（无可用源/无人工规则，宁缺毋滥 R1）
怎么验收：
1. 只读直查：`SELECT COUNT(*) FROM macro_indicator` = 5121；`SELECT COUNT(*) FROM stock_lhb_seat` = 660
2. 未来收益列核查：`PRAGMA table_info(stock_lhb_seat)` 无任何含 next/future/收益/涨/跌 的列，命中 0
3. 六步留痕齐全：data/de086/ 备份/副本/指纹/差异报告；新锚点 data/fingerprint_after_de086_20261119_013154.json
4. 差异核对：仅 data_source_registry 变化（stock_lhb_seat 由 0→660 行，md5 变化属预期）
5. benchmark 库无利率表：`data/store_sys_benchmark.db` 仅含 index_benchmark/sync_state，不重复入库
自查结果：
- 副本验证通过：macro=5121，seat=660（唯一 PK 去重后）
- 生产库写入前后指纹采集完成，差异仅 data_source_registry
- 新锚点 md5=ff1633c3…；registry 两行状态正确
- 六步全部通过，退出码 0
数据口径声明：宏观 CPI/PMI as_of 按公布日保守值（次月15日），利率 as_of=观测日；无前视。席位表满足全部 CHECK（as_of>trade_date、seat_type 枚举、code GLOB），未填充缺失值，符合 R1/L23。
指标来源声明：本轮未动指标计算，不涉及盘后/实时管线指标同步，符合 R4。
未成交/未执行记录：本任务为宏观/席位事实表入库，不涉及回测/信号/交易执行，无未成交记录。
遗留/风险：seat_alias/hm_map 两附表维持 0 行（无可用源），后续守门人评估是否另派。