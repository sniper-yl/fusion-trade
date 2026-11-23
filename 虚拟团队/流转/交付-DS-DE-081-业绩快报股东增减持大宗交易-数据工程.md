【交付】
任务对应：DS-DE-081（系统线数据工程）
线别：系统线
改了什么：
- 三表入库：
  - `stock_yjkb_report`：34,916 行，业绩快报（报告期 20100331~20260930，含 eps/营收/净利润/roe，as-of=announce_date），东财单源，registry DA-CMN-20 exhibit/validation
  - `stock_gdhq_change`：71,266 行，股东/董监高增减持（变动日期 2005-05-15~2026-11-18，含姓名/职务/变动数/均价/变动后持股，as-of=filing_date），上交所单源（深交所 502 失败、巨潮非同口径），registry DA-CMN-21 exhibit/validation
  - `stock_dzjy_detail`：218,971 行，大宗交易（交易日期 2010-01-04~2026-11-18，含成交价/折溢率/成交量/成交额/买卖营业部，as-of=trade_date），东财单源，registry DA-CMN-22 exhibit/validation
- registry 6 行：三组 exhibit (system_only) + validation (pending)
怎么验收：
1. 只读直查：三表行数/覆盖起止/关键字段可核
2. 双源对拍结果：业绩快报单源、股东增减持单源（深交所 502、巨潮股本变动非增减持）、大宗交易单源
3. 事件族三链完整可核（预告→快报→正式报；回购/解禁/增减持）
4. registry 逐行登记，六步留痕齐 + 指纹重取
5. 差异核对：新建 3 表 + data_source_registry 变化，其余用户表 md5 全等
自查结果：
- 副本验证通过：yjkb=34,916, gdhq=71,266, dzjy=218,971, registry=37
- 生产库写入前后指纹采集完成，差异仅 registry + 3 新表
- 新锚点落盘 data/fingerprint_after_de081_20261118_222547.json
- 直查确认三表行数、registry 6 行状态均符合预期
- 六步全部通过，退出码 0
数据口径声明：本轮仅做字段标准化、代码前缀、去重，未填充缺失值，缺失如实置空，符合 R1。
指标来源声明：本轮未动指标计算，不涉及盘后/实时管线指标同步，符合 R4。
未成交/未执行记录：本任务为事件表入库，不涉及回测/信号/交易执行，无未成交记录。
遗留/风险：深交所股东增减持待补；三类 validation 均 pending，后续守门人复签。