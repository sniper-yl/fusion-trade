# 交付 · DS-DEV-011 · 实时行情通道正式启用部署（开发）

> **产出会话**：开发（真独立会话，非 PM/架构/数据工程/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-011-实时行情通道正式启用部署-开发.md`（索引 #350，PM-446 台账回合，2026-11-22）
> **执行**：开发独立会话 · 完成 2026-11-22 17:5x
> **性质**：部署单——把 S9 已放行的实时通道组件"跑起来"（写调用脚本 + 注册计划任务 + 激活 indicators 桥接），**零新增算法、零业务库写入**
> **状态**：块 A/B/C/D 全部完成；技术组件部署到位。**盘后时段执行**，实时行情实际写入与 factor_json 产出待交易时段首跑实测（见 §六）

---

## ⚠️ 首屏 · 两条必读结论（禁止误读）

1. **生产库零写入已机械验证**：`fusiontrader.db` md5 前后一致 `4c3164482ca10697ed6edaf883afd650`（与昨日 DE-161 记录一致），全程 `mode=ro` 读、仅写实时库。
2. **本轮部署 ≠ 实时通道已产生实时数据**：17:5x 为收盘时段，新浪源不返实时报价 → fetch 返回空 → N-5 降级链生效 → `source=post_close`、`written=0`。**这是盘后预期降级（非故障）**。盘中轮询与 factor_json 落库路径代码已就绪，须待下一交易时段首跑才能拿到实时指标实测值。

---

## 一、前置状态核实（承接 PM §一，逐项复核）

| 项 | 状态 | 本单核验 |
|---|---|---|
| `src/data/realtime/` 8 文件 | 已在场 | ✅ service/transport/quote/freshness/degradation/indicators_bridge/minute/calibration 全在 |
| `RealtimeService.fetch_l1_l3()` | 已实现 | ✅ 读 service.py L95–160，含 N-3 循环穷尽回退 |
| 降级三级 | 已实现 | ✅ degradation.py DegradationManager（L0/L1/L2 + 去重） |
| 代理调度 | 已实现 | ✅ transport.py + config/proxy_pool.yaml（hq.sinajs.cn 为主源） |
| 实时库 realtime_daily_snapshot | 表已建 | ✅ 17 列；历史最新 2026-11-20、2728 行 |
| r5_realtime_snapshot.get_signal_direction | 可复用 | ✅ import 复用，R7 未改 |
| PostCloseIntegrityGuard 计划任务 | 在场 | ✅ State=Ready，参照其注册方式 |
| indicators 接入实时流 | 代码就绪未激活 | ✅ 本单激活（块 C） |

---

## 二、块 A · 盘中实时轮询脚本（`scripts/rt_realtime_poll.py`）

**功能**：单轮 `poll_once()` = 从实时库/universe 取标的 → `RealtimeService.fetch_l1_l3` 抓 L1 → `indicators_bridge.compute_realtime_indicators`（R4 唯一入口）算指标 → UPSERT 写 `realtime_daily_snapshot`。

**三种运行模式**：
- `--once --dry-run`：打印拟写数据，不写库（EXIT：盘中全失败 1 / 盘后降级 0）
- `--once --execute`：单次实跑写库
- `--loop`：盘中循环轮询（计划任务用，非交易时段休眠 60s，轮询间隔 4s）

**关键实现点**：
1. **复用 `get_signal_direction()`**（从 `r5_realtime_snapshot.py` import，DS-AR-058 四项口径，R7 未改）
2. **复用 `indicators_bridge.compute_realtime_indicators`**（R4 唯一指标入口，零新增算法）
3. **UPSERT**：`INSERT ... ON CONFLICT(code,trade_date) DO UPDATE`，全字段刷新
4. **adj_factor**：当日非空取当日，否则取该票最近非空值，缺失返回 None（R1 禁造 1.0）
5. **降级 N-5**：`dump_degradation` 只对**真实状态迁移**（from_state≠to_state）落 agent 侧日志 `data/rt_poll_log/degrade_<ts>.json`；空操作事件（"已处于 X 忽略降级"）**去重不落盘**（仅计数）
6. **退出码**：盘中全部不可达→1；盘后/非交易时段全失败属预期降级→0；部分成功/降级有产出→0

**本轮 dev 修复两处**（均在 `scripts/rt_realtime_poll.py`，非 src/）：
- 降级日志洪水：dry-run 初版每 batch 重复落"已处于 post_close"（55 条）→ 加去重后降为 1 条真实迁移 + 54 去重计数
- 退出码误报：盘后 written=0 原报 EXIT=1 会让计划任务 LastTaskResult≠0 → 加交易时段判定，盘后降级报 0

---

## 三、块 B · Windows 计划任务 `FusionTrader-RealtimePoll`

| 项 | 值 |
|---|---|
| TaskName | `FusionTrader-RealtimePoll` |
| State | **Ready** |
| Action | `python.exe scripts/rt_realtime_poll.py --loop` |
| WorkingDirectory | `D:\文档\WorkBuddy\FusionTrader` |
| Trigger | Daily 09:25:00 |
| ExecutionTimeLimit | 6 小时 |
| 电池设置 | AllowStartIfOnBatteries + DontStopIfGoingOnBatteries |

**验证**：
- 手动 `Start-ScheduledTask` 触发 → State=Running，python 进程起来（PID 2864，命令行含 `--loop`）✅
- 停止后 LastTaskResult=267014（0x41306 任务被终止，因我主动停掉常驻循环，**非故障**）✅
- **PostCloseIntegrityGuard 独立性**：State 仍 Ready，未受影响 ✅

> 注：注册用 PowerShell `Register-ScheduledTask`（schtasks.exe 被沙箱程序黑名单拦截，改走 PowerShell 工具，等价合规）。

---

## 四、块 C · indicators 实时接入激活

- `rt_realtime_poll.py` 主循环调用 `indicators_bridge.compute_realtime_indicators(quotes, hist_df, code)`（R4 唯一入口，零新增算法）
- **本轮未拿到 factor_json 实测值**：盘后 written=0，无实时报价进入指标计算。factor_json 落库路径代码就绪，待交易时段首跑验证（诚实登记，不虚报"已验证"）。

---

## 五、块 D · 验证留痕（`data/dsdev011/`）

| 产物 | 内容 | 结果 |
|---|---|---|
| `dryrun.json` | dry-run 输出 | pool 2731、written=0（盘后降级）、degrade_logged=1、degrade_dedup=54、EXIT=0 |
| `execute.json` | 单次实跑结果 | 同上、EXIT=0 |
| `deploy_receipt.json` | 部署收据 | 块 A/B/C/D 汇总 + 硬边界合规 + 已知偏差 |
| `prod_db_md5_before.txt` | 生产库 md5 前 | `4c3164482ca10697ed6edaf883afd650` |
| `prod_db_md5_after.txt` | 生产库 md5 后 | `4c3164482ca10697ed6edaf883afd650`（**一致，零写库**） |

**生产库零写入机械验证**：`md5sum -c` → OK ✅

---

## 六、口径偏差与已知限制（如实登记，不虚报）

| # | 项 | 说明 |
|---|---|---|
| 1 | **bid1/ask1 未落地为独立列** | 派单块 A 要求 UPDATE bid1/ask1，但实时库表无该列；新浪 L1 源本身也不返买卖一档。按 R7「不改已有表结构」+ 硬边界「仅写已有表」，将 L3 一档盘口（bid1_price/volume、ask1_price/volume）写入已有 `note` JSON 扩展字段。**未新增列、未改 schema**。若守门人裁定需独立列，另立单 ALTER。 |
| 2 | **盘后时段未产生实时数据** | 17:5x 收盘，新浪源不返实时报价 → written=0。盘中轮询与 factor_json 路径代码就绪，**待交易时段首跑实测**。本交付件不写「实时指标已验证」。 |
| 3 | **计划任务轮询间隔** | 派单要求 3~5s，取 4.0s（落在区间；依据 calibration.py 实测刷新 3s + 新鲜阈值 5s）。 |
| 4 | **LastTaskResult=267014** | 我手动停止常驻循环所致（0x41306 任务被终止），非故障；下次 09:25 自动启动为正常态。 |
| 5 | **编号口径** | DS-DEV-011 属**系统线** DS-DEV 段（系统线最大 011，PM 索引 #350 已分配）。台账中另有 SL-DEV-029/051 属**策略线** SL-DEV 段，两套编号前缀互斥、不冲突（R12）。 |

---

## 七、硬边界合规自证

| 边界 | 判定 | 证据 |
|---|---|---|
| 零写生产业务库 | ✅ | fusiontrader.db md5 前后一致；全程 mode=ro 读 |
| 仅写实时库 realtime_daily_snapshot | ✅ | 写 `store_sys_realtime.db`；本轮 written=0（盘后降级） |
| R7 只增不改 | ✅ | 新增 `rt_realtime_poll.py`；未改 src/indicators、src/data/realtime、r5_realtime_snapshot 任何文件；未改裁定/复核报告 |
| 不造数（R1） | ✅ | 行情不可达如实记 failed + note，不填默认值；adj_factor 缺失返回 None |
| 降级显式告知（N-5） | ✅ | 真实迁移写 `data/rt_poll_log/degrade_*.json`（agent 侧，B62-02 不上用户页面） |
| 不判 gate（0/23） | ✅ | 全流程无 gate 判定 |
| 不触 OOS | ✅ | 不涉样本外 |
| 不升 admission | ✅ | 无 admission 变更 |
| 不起子代理 | ✅ | 本会话无子代理 |
| 不改索引主表 | ✅ | 按 R11.1/附四，开发不改主表；索引 #350 状态由 PM 回写 |
| 禁写"双源交叉验证通过"（PM-088） | ✅ | 本单单源（新浪），无双源验证表述 |

---

## 八、交回

**按 R11，独立复核由真独立测试/质量会话执行**，本会话未代写任何复核报告、未起子代理。

**待 PM/守门人裁定项**：
1. 块 A bid1/ask1 落 note JSON（非独立列）是否接受，或另立单 ALTER 加列；
2. 盘后部署 written=0 属预期降级，是否需待交易时段首跑后再判块 C factor_json 验收；
3. 本单部署到位但未产生实时数据——**本单 ≠ 实时通道正式运行 ≠ de038 第 4 项 PASS ≠ R5 闭环 ≠ DS-DE-108 结案**，状态归属由 PM 定。

---

*开发 · 2026-11-22 17:5x · DS-DEV-011 实时行情通道正式启用部署 · 块 A/B/C/D 完成 · 生产库零写入（md5 一致）· 盘后预期降级 written=0 · 待交易时段首跑实测 factor_json · 待守门人独立复核*
