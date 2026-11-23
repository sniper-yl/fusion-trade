【交付】
任务对应：DS-DE-083（系统线数据工程）
线别：系统线
改了什么：
- 新表 `stock_consensus_eps`：120 行，覆盖 40 只沪深代表票 × FY2026/2027/2028 财年，含 EPS 均值/最小/最大/机构数/行业平均数，来源=同花顺 stock_profit_forecast_ths，as_of=当前截面（fetch_date 记录抓取日）
- registry 双行：`DA-CMN-24-exhibit` (admission: system_only) / `DA-CMN-24-validation` (blocked_pending)
- as-of 前视限制已写入 registry notes：**当前截面无历史修订序列，仅系统线展示，禁止回测/因子验证**
怎么验收：
1. 只读直查：`sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT COUNT(*), COUNT(DISTINCT code) FROM stock_consensus_eps"` → 120 / 40
2. registry 直查：`DA-CMN-24-exhibit` quality_status=admission: system_only；`DA-CMN-24-validation` quality_status=blocked_pending
3. 六步留痕齐全：data/de083/ 备份/副本/指纹/差异报告全在位；新锚点 data/fingerprint_after_de083_20261119_011809.json 存在
4. 差异核对：仅 data_source_registry + stock_consensus_eps 变化，其余用户表 md5 全等
5. 可复跑脚本：scripts/de083_fetch_consensus.py（采集）+ scripts/de083_ingest_consensus.py（六步入库）
自查结果：
- 副本验证通过：consensus=120 行，registry 新增 2 行
- 生产库写入前后指纹采集完成，diff 仅 registry + stock_consensus_eps
- 新锚点落盘 data/fingerprint_after_de083_20261119_011809.json（md5 8e0789d2…）
- 直查确认行数、registry 状态均符合预期
- 六步全部通过，退出码 0
数据口径声明：本轮采集同花顺一致预期（加工型），仅做格式转换与去重，未填充/插值；as_of 显式标为"当前截面"（fetch_date=抓取日），**严禁当历史值使用**，符合 R1/L23 前视锁死。
指标来源声明：本轮未动指标计算，不涉及盘后/实时管线指标同步，符合 R4。
未成交/未执行记录：本任务为一致预期展示层入库，不涉及回测/信号/交易执行，无未成交记录。
遗留/风险：
- validation 行维持 blocked_pending，须守门人裁定是否解锁
- 东财 `stock_profit_forecast_em` 接口实拉返回 None，未取得数据，双源不可得
- NeoData 仅提供指数成分股汇总（index_consensus），非个股一致预期，不构成个股双源