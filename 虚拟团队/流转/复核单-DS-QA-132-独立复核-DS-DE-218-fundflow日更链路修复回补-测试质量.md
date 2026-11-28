# 复核单：DS-QA-132 · 独立复核 DS-DE-218 fund_flow 日更链路修复+回补

> **单号**：DS-QA-132　**索引**：#451　**台账回合**：PM-685
> **派发角色**：PM　**承接角色**：测试/质量
> **复核对象**：[交付-DS-DE-218-fundflow日更链路修复+回补-数据工程.md](file:///home/super/workbuddy/fusion-trade/虚拟团队/流转/交付-DS-DE-218-fundflow日更链路修复+回补-数据工程.md)（DE-205，2026-11-28 15:42）
> **性质**：独立 R11 复核　**派单时间**：2026-11-28

---

## 一、背景

DS-DE-218 为 fund_flow（DA-STR-08）日更链路修复单，执行了：
1. 源可达性先验（push2his.eastmoney.com）
2. 新建 `slde094_daily_ingest.py` 全 A 日更脚本（含 3s 限流、六步写库、半截日防护、非交易日 SKIP）
3. 回补 11-23~11-27 共 5 交易日（**写库单**，69→5212 整日替换，新增 26083 行）
4. 交付 timer/service 单元（**不启用**，禁本单 install）
5. 监控验证自愈（lag=0, INFO）

交付件 15:42 落盘；交付进程 mtime 15:41（回写 + 幂等复验后）；PM 粗评核验 DB 事实全部吻合（MAX=11-27、每日 5212-5220、主键重复 0、主力 NULL 0、registry DA-STR-08 维持 pending、monitor_tasks.yaml mtime 未动、timer 文件未装、反例自测 8/8）。**必须独立验证，不得采信 PM 结论**。

## 二、PM 已核（仅供参考，不得跳过独立验证）

| 核验项 | PM 实测 |
|---|---|
| DB MAX trade_date | 2026-11-27 ✅ |
| 每日行数 | 5212/5218/5215/5220/5218 ✅ |
| 主键重复 | 0 ✅ |
| DB size+mtime | 4051439616 / 15:41:55 ✅ |
| monitor_tasks.yaml mtime | 00:19:58 未动 ✅ |
| systemctl timer | No such file ✅ |
| registry DA-STR-08 | admission: pending, cover_end=2026-11-23 未动 ✅ |
| monitor --once | lag=0 / INFO / 22/24 通过 ✅ |
| test_daily_ingest.py | 8/8 PASS（EXIT=0）✅ |

## 三、必验项（≥8 条独立取证）

### E1 写库事实（必须独立核验生产库，只读）
- `stock_l4_fund_flow_eastmoney` MAX trade_date = ?
- 每日行数 11-23~11-27 = ?
- 主键重复数（code, trade_date）= ?
- 主力净额 NULL 计数（11-23 后）= ?
- **注意**：不得改动任何数据

### E2 历史 1388 行是残缺血统？
- 交付件声称历史 1388 行只覆盖沪主板 1388 只，漏 sh.600000 等 312 只
- 独立取证：历史批次（trade_date<=2026-11-20）distinct code 集合 vs 本次回补 distinct code 集合差集
- 差集中取 3-5 只代表（应含 sh.600000），确认 `stock_meta` status=1 且 `stock_daily` 有 close（证明确实是活跃交易票）

### E3 源可达性 + 限流 + 断点续跑
- 读 `scripts/slde094_daily_ingest.py`：curl --noproxy / 3s 间隔 / 指数退避 / checkpoint 代码路径
- 独立探测 endpoint（curl --noproxy 1 只样本即可），不得跑全池

### E4 半截日防护（阈值 90% 池）
- 读代码确认阈值 4701 行（int(5224×0.90)）
- 自测脚本 R2 半截日中止逻辑可复现

### E5 非交易日 SKIP
- 读代码 + 自测脚本 R4（或 `python3 slde094_daily_ingest.py --date 2026-11-28 --dry-run`）

### E6 六步写库完整性
- 读 `scripts/slde094_daily_ingest.py` 主流程：①备份→②副本验证→③主库事务（BEGIN IMMEDIATE）→④前后指纹→⑤逐日 diff→⑥registry/台账说明
- 确认事务异常即 ROLLBACK

### E7 registry / 资产台账未动
- `SELECT * FROM data_source_registry WHERE name='DA-STR-08'` 应维持 `admission: pending`、`cover_end='2026-11-23'`
- 资产台账未改（只读核验）

### E8 阈值 + 去重状态未改
- `git diff -- config/monitor_tasks.yaml` 应为空
- 去重状态文件未落盘（`scripts/monitor_tasks.py` 状态目录）

### E9 install_all_units.sh 增量追加（既有条目零改动）
- `git diff -- scripts/systemd/install_all_units.sh` 应只含 fundflow-daily 相关 3 条增量（TIMERS/ONESHOOT/precheck）
- **不得** 删改既有 8 条 timer + 1 条 de152-monitor

### E10 service/timer 单元只交付未启用
- 读 `.service` / `.timer` 文件内容（OnCalendar / Type / Timeout / Restart）
- `systemctl --user is-enabled fusiontrader-fundflow-daily.timer` → 应报 No such file 或 inactive（未安装）

### E11 反例自测独立复跑
- `python3 scripts/dsde218/test_daily_ingest.py` 应 8/8 PASS
- 只读临时库，不得碰生产

### E12 交付件自披露缺陷核验
- 交付件 §八 第 1 点：「全表 COUNT(*)」——核实写库代码是否已改为 `_range_fingerprint`（只读 trade_date 范围）
- 交付件 §八 第 2 点：判据由 1380-1395 改为全 A 5212-5220——读取 PM-681 派单 §2.2 vs §2.3 原文，确认为派单自身矛盾（PM-681 承认），而非数据工程越权

## 四、反例门槛（交付件 §七 R1-R5）

| # | 反例 | 期望 |
|---|---|---|
| R1 | 源不可达（curl 返回空） | 3 次退避后 FAIL / 零写入 / 生产库不变 |
| R2 | 半截日（< 4701 行） | 中止 / 生产库不变 / 落错误日志 |
| R3 | 同批次重复执行 | 逐日零变化 / 主键重复 0 |
| R4 | 非交易日（2026-11-28 周六） | SKIP / exit 0 |
| R5 | 写库中途异常 | ROLLBACK / 行数不变 |

## 五、红线

1. 写库后生产库行数 ≠ 26083（5 日合计）或 MAX ≠ 2026-11-27 → FAIL
2. timer/service 已启用/已装 → FAIL（§2.4 禁本单启用）
3. registry DA-STR-08 admission 被篡改 → FAIL
4. install_all_units.sh 既有条目被删改 → FAIL
5. 监控阈值（max_age_days 等）被改 → FAIL

## 六、交付

- 复核报告独立署名，报告 mtime > 本复核单 mtime > 交付件 mtime
- 每项取证附独立命令输出
- 结论链分层（事实 / 推断 / 未知）

---

*PM 派单 · 2026-11-28 · PM-685 · R11 独立复核 · DS-DE-218*
