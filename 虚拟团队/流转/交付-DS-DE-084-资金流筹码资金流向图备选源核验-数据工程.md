【交付】
任务对应：DS-DE-084（系统线数据工程）
线别：系统线
改了什么：
- **不入库**：本单为源核验单，未写任何生产表、未改 registry、未改资产总账
- 核验报告：data/de084/verify_report.md，逐接口实测记录与三档结论
- 可复跑脚本：scripts/de083_fetch_consensus.py（DS-DE-083 共用脚本）；本轮核验在 Python -c 内完成（未单独落盘，实测记录已在报告 §2 逐条给出）
怎么验收：
1. 核验报告 data/de084/verify_report.md 存在且覆盖三类结论（DA-STR-08/20、DA-SYS-07）
2. `stock_individual_fund_flow(stock='600519', market='sh')` 可复跑：返回 120 行×13 列
3. `stock_cyq_em(symbol='600519')` 可复跑：ProxyError（沙箱代理白名单未覆盖 push2his.eastmoney.com）
4. 硬约束合规：未写生产表、未升 admission、未改 src/、未触 OOS
自查结果：
- `stock_individual_fund_flow` **实测成功**（120 行历史）→ DA-STR-08 可入库（另单）
- `stock_cyq_em` **ProxyError**（接口在场，网络问题）→ DA-STR-20 待网络恢复复核
- `stock_fund_flow_individual` akshare 列名解析 bug（Length mismatch），同花顺备选源待修复
- `stock_individual_fund_flow_rank` ProxyError，同 §2.2 网络问题
数据口径声明：本轮仅核验，未写任何生产库表、未动 registry、未动清洗/填充逻辑，符合 R1。
指标来源声明：本轮未动指标计算，不涉及盘后/实时管线指标同步，符合 R4。
未成交/未执行记录：本任务为核验，不涉及回测/信号/交易执行，无未成交记录。
关键纠正：
- **DATA-035 旧记录"chips/chips_em 不存在"系接口名错用**：正确名是 `stock_cyq_em(symbol='600519', adjust='')`，接口在场
- **DATA-035 旧记录"个股资金流接口失败"系参数错用**：正确参数是 `stock_individual_fund_flow(stock='600519', market='sh')`，非 `symbol='600519'`
遗留/风险：
- 筹码分布 `stock_cyq_em` 待沙箱代理白名单覆盖 push2his.eastmoney.com 后复核
- 同花顺 `stock_fund_flow_individual` akshare 列名对齐 bug，可绕过 akshare 直调同花顺 API
- 东财 vs 同花顺资金流双源独立性（AD-023 A 类）须架构裁定