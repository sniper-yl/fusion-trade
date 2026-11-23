【交付】
任务对应：DS-DE-080（系统线数据工程）
线别：系统线
改了什么：
- 三表入库：
  - `stock_limit_up`：229,104 行，涨停标记（code, trade_date, board, is_st, pct_chg, limit_pct, prev_close, close, lianban）
  - `stock_lianban`：229,104 行，连板计数（仅 lianban>0，连板最大 29）
  - `stock_zhaaban`：73,892 行，炸板标记
- registry 双行：`DA-CMN-19-exhibit` (admission: system_only) / `DA-CMN-19-validation` (admission: pending)
- 板块阈值按年份分段：主板±10%、创业板±20%(2020-08-24后)、科创板±20%(2019-07-22后)、ST±5%
怎么验收：
1. 只读直查：三表行数与日期覆盖可核（1419 万行全历史派生）
2. 板块阈值分段规则与生效日写入文档，逐段可核
3. 东财近 14 天涨停池互验：接口无历史数据，文档已标注
4. registry 逐行登记，六步留痕齐 + 指纹重取
5. 差异核对：新建 3 表 + data_source_registry 变化，其余 27 张用户表 md5 全等
自查结果：
- 副本验证通过：limit_up=229,104, lianban=229,104, zhaaban=73,892
- 生产库写入前后指纹采集完成，差异仅预期 4 表
- 新锚点落盘 data/fingerprint_after_de080_20261118_221357.json
- 直查确认行数、连板分布、registry 状态均符合预期
- 六步全部通过，退出码 0
数据口径声明：本轮从 stock_daily+stock_st_period 本地派生，仅计算涨跌幅与阈值判定，未动原始 OHLCV，未填充/插值，符合 R1。
指标来源声明：本轮未动指标计算，不涉及盘后/实时管线指标同步，符合 R4。
未成交/未执行记录：本任务为派生标记表入库，不涉及回测/信号/交易执行，无未成交记录。
遗留/风险：东财互验无历史数据（接口仅当期），后续若接口恢复需补验。