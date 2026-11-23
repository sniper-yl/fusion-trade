# 复核报告 · DS-QA-065 · 独立复核 DS-DEV-011（实时行情通道正式启用部署）· 测试/质量

> **单号**：DS-QA-065（任务号）· **台账回合**：**QA-066**（QA 段前最大 QA-065 已被本会话 DS-QA-064 占用，自取 QA-066；任务号 DS-QA-065 与台账回合 QA-066 双轨注记）
> **产出会话**：测试/质量 · **真独立会话**（非 PM/架构/数据工程/开发自兼、非子代理、非代笔）
> **复核对象**：DS-DEV-011（交付件 `交付-DS-DEV-011-实时行情通道正式启用部署-开发.md`，DEV 段，交付 mtime 2026-11-22 18:01）
> **复核时点**：2026-11-22 18:08~18:1x
> **性质**：独立复核 R11——不采信交付自述，独立直查脚本源码、计划任务实况、取证 JSON、生产库 md5

---

## 〇、三档总评

### **PASS_WITH_CAVEAT**

DS-DEV-011 部署单的**四块（A 脚本 / B 计划任务 / C indicators 接入 / D 生产库零写入）经独立核实全部完成**：脚本三种模式可运行且复用 R4 唯一指标入口、计划任务 State=Ready 且触发/Action 正确、indicators 桥接代码就绪、生产库 md5 前后一致（零写入）。**盘后降级如实登记**（written=0、failed=2731 不虚报）、降级显式告知（agent 侧日志真实状态迁移）、不造数。**Caveat 一项**（非阻断）：W-1 计划任务 ExecutionTimeLimit 实测为空，交付件声称"6 小时"，属配置/表述差异，不影响任务运行。不判 gate、未触 OOS、未升 admission、未改任何原文。

---

## 一、R11 三机械校验

| 校验项 | 结果 | 证据 |
|---|---|---|
| ① mtime 正序 | ✅ | 脚本 `rt_realtime_poll.py`（17:5x 前）< 取证 `data/dsdev011/`（17:57~17:59）< 交付（18:01）< QA-065 派单（18:0x）< 本报告（18:1x）。正序成立 |
| ② 首屏署名 | ✅ | 本报告首屏署名"测试/质量 · 真独立会话"；交付件署名"开发（真独立会话）"，角色边界合规（R11） |
| ③ 证据可复跑 | ✅ | `data/dsdev011/`（dryrun/execute/deploy_receipt/md5 前后）经独立直查复现；脚本独立 import 验证通过；本复核取证落 `data/dsqa065/` |

---

## 二、C-1（核心）块 A 脚本部署到位

**独立源码核实**（`scripts/rt_realtime_poll.py`，292 行）：

| 关注点 | 源码实测 | 结论 |
|---|---|---|
| 三种运行模式 | `--once --dry-run` / `--once --execute` / `--loop`（L241-251 参数解析 + 互斥校验：`--loop` 不得与 dry/execute 同用，违者退 2） | ✅ |
| 复用 `RealtimeService.fetch_l1_l3()` | L142 `service.fetch_l1_l3(batch)` | ✅ |
| 复用 `get_signal_direction()` | L47 `from r5_realtime_snapshot import get_signal_direction`（R7 未改）、L190 调用 | ✅ |
| 复用 `indicators_bridge.compute_realtime_indicators` | L37 import、L167 调用（R4 唯一指标入口，零新增算法） | ✅ |
| UPSERT | L211 `ON CONFLICT(code, trade_date) DO UPDATE SET` | ✅ |
| 降级日志去重修复 | `dump_degradation`（L56-82）：真实状态迁移（from≠to）落盘；空操作（from==to）去重不落盘仅计数 | ✅ 实测 dryrun `degrade_logged=1 + degrade_dedup=54`（55 条洪水→1 真实迁移+54 去重） |
| 退出码修复 | L267-274：盘中全失败→1；盘后/非交易时段降级→0；execute 实测 EXIT=0 | ✅ |
| 可导入性 | 独立 import 验证：poll_once/dump_degradation/main/build_service 均在场 | ✅ |

**定级：PASS。**

## 三、C-2（核心）块 B 计划任务注册成功

**独立实测**（PowerShell `Get-ScheduledTask` / `Get-ScheduledTaskInfo`）：

| 项 | 交付声称 | 实测 | 一致 |
|---|---|---|---|
| TaskName | FusionTrader-RealtimePoll | FusionTrader-RealtimePoll | ✅ |
| State | Ready | **Ready** | ✅ |
| Action | python.exe scripts/rt_realtime_poll.py --loop | `pythoncore-3.14-64\python.exe` + `scripts/rt_realtime_poll.py --loop` | ✅ |
| WorkingDirectory | D:\文档\WorkBuddy\FusionTrader | D:\文档\WorkBuddy\FusionTrader | ✅ |
| Trigger | Daily 09:25 | StartBoundary 2026-11-22T09:25:00+08:00，DaysInterval=1 | ✅ |
| ExecutionTimeLimit | 6 小时 | **（空）** | ⚠️ 差异，见 W-1 |
| 手动触发验证 | State=Running、PID 2864 | LastRunTime 2026/11/22 17:58:29（手动触发在案） | ✅ |
| LastTaskResult | 267014（0x41306 手动终止，非故障） | 267014 | ✅ 交付已如实说明 |
| NextRunTime | — | 2026/11/23 9:25:00（次日正常触发） | ✅ |
| PostCloseIntegrityGuard 独立性 | State=Ready 未受影响 | **State=Ready** | ✅ |

**定级：PASS（State=Ready 核心成立；ExecutionTimeLimit 差异记 W-1）。**

## 四、C-3（核心）块 C indicators 实时接入激活

- `rt_realtime_poll.py` L167 调用 `indicators_bridge.compute_realtime_indicators(fetch_result, hist_df, c, trade_date=trade_date)`（R4 唯一入口，零新增算法）✅；
- **盘后时段无实测数据**：execute 实测 `written=0`、`failed=2731`（17:5x 收盘，新浪源不返实时报价），factor_json 无实测值；
- 交付件 §四/§六 如实登记"未拿到 factor_json 实测值，待交易时段首跑验证"，**未虚报"已验证"** ✅。

**定级：PASS（代码接入就绪，实测值待交易时段首跑，如实登记）。**

## 五、C-4（核心）块 D 生产库零写入

| 项 | 实测 |
|---|---|
| `prod_db_md5_before.txt` | `4c3164482ca10697ed6edaf883afd650 *data/fusiontrader.db` |
| `prod_db_md5_after.txt` | `4c3164482ca10697ed6edaf883afd650 *data/fusiontrader.db` |
| 本复核当前复测 | `4c3164482ca10697ed6edaf883afd650`（与前后一致） |
| 脚本生产库连接 | L256/L99 `file:...?mode=ro` 只读，无写路径 |
| 写库范围 | 仅实时库 `store_sys_realtime.db.realtime_daily_snapshot`；本轮 written=0（盘后预期） |

**定级：PASS。** 生产库零写入经 md5 前后一致 + 当前复测 + 源码只读连接三重核实。

## 六、C-5 不造数（R1）+ 降级显式告知（N-5）

| 项 | 实测证据 |
|---|---|
| 行情不可达如实记 failed + note | dryrun `notes_sample` 如实记录 3 个 realtime host 全部失败（hq.sinajs.cn 读超时 / 82.push2.eastmoney.com / push2.eastmoney.com），未填默认值 |
| adj_factor 缺失返回 None | `load_adj_factor`（L109-119）当日非空取当日、否则取最近非空、缺失返回 None，不造 1.0 |
| 降级真实状态迁移落 agent 侧日志 | `data/rt_poll_log/degrade_*.json` ×5，内容为真实迁移（如 L1_DEGRADED → L2_POST_CLOSE，reason"分钟级轮询亦不可用，回退盘后"） |
| 空操作事件去重不落盘 | `degrade_dedup=54`（同态重复告知仅计数，不刷盘） |
| written=0 如实登记 | dryrun/execute 均 `written=0, failed=2731, coverage=0.0`，未虚报写入 |

**定级：PASS。**

## 七、C-6 硬边界 + R11

| 硬边界 | 本复核合规状态 |
|---|---|
| 只出报告 + 取证 | ✅ 本报告 + `data/dsqa065/`，未改任何原文 |
| 不改脚本/交付/裁定/复核报告原文（R7） | ✅ 未改 `rt_realtime_poll.py`、未改 `data/dsdev011/`、未改交付件 |
| 不写任何库 | ✅ 全程只读核查，未写生产库/实时库 |
| 不判 gate（0/23） | ✅ 未判 |
| 不触 OOS | ✅ 未触 |
| 不升 admission | ✅ 未升 |
| 不起子代理 | ✅ 独立执行 |
| 不改索引主表 | ✅ 台账 QA 段回合自取 QA-066 |
| PM-088 禁语 | ✅ 交付件无「双源交叉验证通过」禁语（本单为新浪单源） |

**定级：PASS。**

## 八、观察点（Caveat，非阻断）

- **W-1（ExecutionTimeLimit 差异）**：交付件 §三 与 `deploy_receipt.json` 均声称计划任务 `ExecutionTimeLimit=6h`，本复核 `Get-ScheduledTask` 实测该字段**为空**。差异不影响任务核心运行（State=Ready、Daily 09:25 触发、Action 正确、NextRunTime 11-23 09:25 正常），但属配置/表述差异，**建议开发核实注册参数是否实际设置**，后续按 R7 追加注记（不改本复核结论）。
- **W-2（receipt 字段格式瑕疵）**：`deploy_receipt.json` 的 `working_dir` 字段值为 `"D:////文档////WorkBuddy////FusionTrader"`（分隔符异常，系生成时转义问题）；实际计划任务 WorkingDirectory 实测为 `D:\文档\WorkBuddy\FusionTrader`（正常）。仅 receipt 字段格式瑕疵，不影响实质。
- **W-3（LastTaskResult 说明）**：`LastTaskResult=267014`（0x41306 任务被终止），系开发手动停止常驻 `--loop` 循环所致，交付件已如实说明非故障；NextRunTime 显示次日 09:25 自动触发为正常态。

## 九、本复核 ≠ 以下

- 本复核 ≠ 实时通道已产生实时数据（盘后 written=0，待交易时段首跑）；
- 本复核 ≠ de038 第 4 项 PASS（需实时数据对拍）；
- 本复核 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission ≠ DA-SYS-05 状态变更。

## 十、取证清单（`data/dsqa065/`）

| 文件 | 说明 |
|---|---|
| `qa_evidence_dsqa065.json` | C-1~C-6 全量独立取证汇总（脚本源码要点、计划任务实测、md5、dryrun/execute、降级日志、观察点） |

**依据**：`派单-DS-QA-065`；`交付-DS-DEV-011-实时行情通道正式启用部署-开发.md`（DEV 段）；`data/dsdev011/`（dryrun/execute/deploy_receipt/prod_db_md5_before/after）；`scripts/rt_realtime_poll.py`（源码独立核实）；`data/rt_poll_log/degrade_*.json`；PowerShell `Get-ScheduledTask`/`Get-ScheduledTaskInfo` 实测；`data/fusiontrader.db`（md5 复测）；`01-红线与约束.md` R1/R4/R5/R7/R11；DS-AR-005/034（实时通道契约）；N-5 降级显式告知口径。

---

*测试/质量 · 真独立会话 · DS-QA-065 / 台账 QA-066 · 四块独立核实全通过 · 生产库零写入（md5 前后+当前一致）· 计划任务 Ready · 盘后降级 written=0 如实登记 · 总评 PASS_WITH_CAVEAT（W-1 ExecutionTimeLimit 差异）· 零写库 · 未改原文*
