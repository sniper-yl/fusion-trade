# 派单：DS-QA-253 · 独立复核 DS-DE-289-A（数据新鲜度检测与受控自动写库·gate③ 执行后终态）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-253（索引 #605 备注，系统线测试/质量）
**R11 类型**：R11 独立复核（受控写库 carry-forward + 数据侧代码/定时任务链路）
**上游**：DS-DE-289-A（#605，PM-1252 派 R11）

## 一、任务说明

- **复核对象**：DS-DE-289-A（#605）交付件 `交付-DS-DE-289-A-数据新鲜度检测与受控自动写库-数据工程.md`（主交付 12-09 + 窗口执行段 + gate③ 段，R7 只增）+ 取证 `data/dsde289a/gate3_20261210/`（verification.json + 写前备份）+ 库内实测
- **缺陷来源**：无（本单为正常流转，非返工）
- **PM 自查结论**：PASS（PM-1252，gate③ carry-forward 执行核过）
- **本单任务**：R11 独立复核，不得替代 PM 自查，须给出 PASS/FAIL 必附命令+输出

## 二、判据 E1/E2/E4~E6 + R1~R5（终态口径）

- **E1 检查覆盖扩展**：daily_chain.yaml freshness check 增量添加 stock_lianban[PROD trade_date]/position_snapshot[PROD+SIM snapshot_date]/account_equity_daily[SIM trade_date] 到现有四表之外，分级阈值（warning_lag/critical_lag），禁覆盖现有四表
- **E2 只读检测**：`python3 scripts/freshness_update.py`（默认 read_only）按表输出 stale 清单；只读零写库
- **E4 gate③ carry-forward 终态**：PROD `position_snapshot` MAX(snapshot_date)=2026-12-09；sh.600000 quantity=4600/cost_price=11.021603362787783 逐字保留；close_price=10.32（stock_daily 真实）；unrealized_pnl=-3227.375468823799（(10.32-11.021603362787783)*4600 重算）；原 2026-11-03/2026-12-08 两行零改动；trade_log after 2026-12-08=0
- **E5 受控写库机制**：freshness_update.py --auto-update 受控路径（在线快照/bounded verify/rollback/audit/retry/熔断）；gate② 落定（NOTIFY_CMD 未配置，告警落文件 fallback，data/daily_chain/alerts.jsonl + data/dsde289a/freshness_alerts.jsonl）；systemd timer 部署口径（PM-1212 安装验证全过）
- **E6 取证**：data/dsde289a/ 非零取证（写前备份 backup_fusiontrader_prod_dsde289a_gate3_20261210_144617.db quick_check=ok、md5 前后对照、verification.json）
- **R1 红线**：无造数（position_snapshot 不发明持仓，carry-forward 只推进已知持仓）
- **R2 红线**：无 gate 绕过（external_changes_verified 未提供时 fail-closed 拒绝写入保留；并发锁 proc_lock 守）
- **R3 红线**：口径未改（真实 close 重算、quantity/cost_price preserved、无第三套复权口径引入）
- **R4 红线**：无既有清洗/填充逻辑改动；无验收判据改动
- **R5 红线**：未成交/未执行如实登记（窗口段零写库段、gate③ 未满足拦截段均如实留痕）

## 三、独立性要求

- PM 亲测结论（PM-1252）仅作对照，QA 独立重跑（库内 select max()/count、quick_check、md5、写前备份存在性、freshness_update 只读输出）
- gate② 用户裁定「不接 Slack 外发」为披露项，不判 FAIL
- gate③ external_changes_verified 依据=用户确认（item #16 e249 + item #15/PM-1215），QA 复核执行正确性不重裁用户授权本身
- 不采信数据工程自述，独立验证

## 四、派发信息

- **R11 适用**：受控写库 carry-forward + 数据侧代码/定时任务链路（05 §四）
- **结案判据**：E1/E2/E4~E6 全过 + R1~R5 全拒 → 复核报告 PASS → PM close（结案预取 PM-1206）

---

*项目经理（PM） · 2026-12-10 · PM-1252 · DS-QA-253 派单*
