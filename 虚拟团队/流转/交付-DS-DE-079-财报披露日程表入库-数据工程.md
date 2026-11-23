【交付】
任务对应：DS-DE-079（系统线数据工程）
线别：系统线
改了什么：
- 新表 `stock_disclosure_schedule`：241,314 行，覆盖 2008-04-08~2026-11-13，含首次预约时间 + 实际披露时间两列，实际披露日缺失如实标空、不填充
- registry 新增双行：`DA-CMN-18-exhibit` (admission: system_only) / `DA-CMN-18-validation` (admission: pending)，含来源、as-of 列、双源对拍证据
怎么验收：
1. 只读直查：`sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT COUNT(*), MIN(actual_disclosure_date), MAX(actual_disclosure_date) FROM stock_disclosure_schedule"` → 241,314 / 2008-04-08 / 2026-11-13
2. registry 直查：两行状态正确
3. 六步留痕齐全：data/de079/ 备份/副本/指纹/差异报告全在位；新锚点 data/fingerprint_after_de079_20261118_210010.json 存在
4. 差异核对：仅 data_source_registry + stock_disclosure_schedule 变化，其余表 md5 全等
5. 巨潮交叉验证：分母 10（20260331 期抽样），命中 9，一致率 90.0%，差异样例 002865 可解释（巨潮返回业绩说明会公告非季报）
自查结果：
- 副本验证通过：schedule 241,314 行，registry 双行状态正确
- 生产库写入前后指纹采集完成，diff 仅 registry + schedule 变化
- 新锚点落盘 data/fingerprint_after_de079_20261118_210010.json
- 直查确认行数、日期范围、registry 状态均符合预期
- 六步全部通过，退出码 0
数据口径声明：本轮读取东财 stock_yysj_em 全历史采集，清洗仅做代码前缀标准化、日期格式转换、去重，未动任何填充/插值逻辑，实际披露日缺失如实置空，符合 R1。
指标来源声明：本轮未动指标计算，不涉及盘后/实时管线指标同步，符合 R4。
未成交/未执行记录：本任务为日程表入库，不涉及回测/信号/交易执行，无未成交记录。
遗留/风险：DATA-050 业绩预告、DATA-053 回购明细仍 pending（双源未达标），后续守门人复签。