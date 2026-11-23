# 派单 · DS-DEV-011 · 实时行情通道正式启用部署（盘中轮询脚本 + 计划任务 + indicators 实时接入）· 开发

> **编号**：DS-DEV-011（系统线·开发段）
> **任务性质**：部署单（正式启用实时通道，**不新增算法/不改业务逻辑**，仅写调用脚本+注册计划任务）
> **承接角色**：开发（真独立会话，非 PM/架构/数据工程/测试自兼、非子代理）
> **派单回合**：PM-446（台账）
> **前置自证**：DEV 段前最大 DS-DEV-010 → 011，全库 `grep 'DS-DEV-011'`=0；**编号由 PM 统一分配**（§五.2）
> **依据**：
> - DS-DEV-007（S9 核心链路放行，`src/data/realtime/` 8 文件已在场）
> - DS-DEV-008（L2 分时实装）+ DS-DEV-009（indicators 接入实时流，代码已就绪未激活）
> - DS-AR-005（实时通道契约 + 降级策略）+ DS-AR-034（L2/L4 增强档）+ DS-AR-037（WS 聚合源评估）
> - `S9放行正式结论-PM.md`（PM-302，2026-11-18，S9 核心链路已通过独立复核放行）
> - `派单-DS-DEV-011-S9实时行情实施-开发.md`（原 S9 实施单参考）
> - `01-红线与约束.md` R1/R4/R5/R7/R11

---

## 〇、一句话说清要干什么

**技术组件全部就绪**（S9 核心链路已于 11-18 经 PM-302 放行），差的是"把服务跑起来"这一步。本单负责写**盘中定时轮询脚本**（复用已有 `RealtimeService`），注册 **Windows 计划任务**，正式激活实时通道；**零新增算法/零业务库写入**。

---

## 一、前置状态核实表（必填）

| 项 | 当前状态（PM 核实） |
|---|---|
| 实时服务代码 | `src/data/realtime/` 8 文件已在场（service/transport/quote/freshness/degradation/indicators_bridge/minute/calibration） |
| `RealtimeService.fetch_l1_l3()` | 已实现（L1 报价 + L3 盘口 + 时间戳新鲜度） |
| 降级三级 | `degradation.py` 已实现（L0/L1/L2 显式告知、不静默失效） |
| 代理调度 | `src/proxy/router.py` 已实现（熔断回退、域白名单） |
| 实时库 | `data/store_sys_realtime.db`，`realtime_daily_snapshot` 表已建（DS-DE-131 用过） |
| r5_realtime_snapshot.py | 已有（DS-DE-131 落地 `get_signal_direction()`，可复用其 adj_factor/signal_direction 写入逻辑） |
| 盘后守卫计划任务 | `FusionTrader-PostCloseIntegrityGuard`（每日 21:00，可参照其注册方式） |
| indicators 接入实时流 | DS-DEV-009 代码已就绪，未正式启用 |

---

## 二、任务块

### 块 A（必做·脚本）：盘中实时轮询脚本

**文件**：`scripts/rt_realtime_poll.py`

**功能**：
1. **标的列表**：从 `data/store_sys_realtime.db.realtime_daily_snapshot` 读当日已有行的 code 列表（或从 config 指定）
2. **实时抓取**：调用 `src.data.realtime.service.RealtimeService.fetch_l1_l3(codes)` 获取 L1 报价 + L3 盘口
3. **写实时库**：UPSERT 到 `realtime_daily_snapshot` 表
   - 已有 code+trade_date 行 → `UPDATE close/volume/amount/bid1/ask1/quote_ts/source`
   - 新 code → `INSERT INTO ... ON CONFLICT DO UPDATE`（UPSERT）
   - **复用 DS-DE-131 的 `get_signal_direction()` 函数**（从 `r5_realtime_snapshot.py` 导入）
4. **adj_factor / signal_direction 刷新**：同 r5_realtime_snapshot.py 逻辑
5. **降级处理**：DegradationManager 产生降级事件时写 agent 侧日志 `data/rt_poll_log/degrade_<ts>.json`（不上用户页面，B62-02 合规）
6. **退出码**：成功 → 0；降级 → 0（但写日志）；全部不可达 → 1；异常 → 2

**硬边界**：
- **零写生产库** `fusiontrader.db`
- **仅写实时库** `store_sys_realtime.db.realtime_daily_snapshot` 两列（已有表）
- 不改 `src/indicators/` 任何文件
- 不改 `src/data/realtime/` 任何文件

**验收**：
- dry-run `--once --dry-run`：打印拟写入数据，不实际写库；
- `--once --execute`：单次执行写库成功、EXIT=0；
- 复用 DS-DE-131 的 `get_signal_direction()` 函数（从 `r5_realtime_snapshot.py` 导入）。

### 块 B（必做·计划任务）：注册 Windows 计划任务

**任务名**：`FusionTrader-RealtimePoll`

**配置**：
- 触发器：每日 09:25 启动（盘前 5 分钟），持续到 15:05 退出；
- 轮询间隔：**3~5 秒**（按 `calibration.py` 的 `FRESH_THRESHOLD_SECONDS`）；
- 命令：项目解释器全路径 `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe`
- 参数：`scripts/rt_realtime_poll.py --loop`
- 工作目录：项目根
- 计划任务参考：`FusionTrader-PostCloseIntegrityGuard`（每日 21:00 盘后守卫）
- 注册命令示例：
```powershell
$action = New-ScheduledTaskAction -Execute "C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe" `
  -Argument "scripts/rt_realtime_poll.py --loop" `
  -WorkingDirectory "D:\文档\WorkBuddy\FusionTrader"
$trigger = New-ScheduledTaskTrigger -Daily -At "09:25:00"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -ExecutionTimeLimit (New-TimeSpan -Hours 6)
Register-ScheduledTask -TaskName "FusionTrader-RealtimePoll" `
  -Action $action -Trigger $trigger -Settings $settings
```

**验收**：
- 计划任务注册成功（State=Ready）；
- 手动触发一次成功（LastTaskResult=0）；
- 盘后 21:00 `PostCloseIntegrityGuard` 不受影响（独立任务）。

### 块 C（必做·indicators 接入实时流）

**动作**：
- DS-DEV-009 已实现 indicators 接入实时流代码（代码已就绪未激活）；
- 本单**激活**该接入：在 `rt_realtime_poll.py` 主循环中调用 `indicators_bridge.compute_realtime_factors(quotes)`；
- **零新增算法**：仅调用已有 `indicators_bridge.py` 的接口。

**验收**：
- `rt_realtime_poll.py --once --execute` 单次执行后，`factor_json` 字段有实时指标值；
- 值域覆盖与 DS-DEV-009 单测一致（无旁路计算）。

### 块 D（必做·验证）

1. **单次 dry-run**：`python scripts/rt_realtime_poll.py --once --dry-run`
   - 打印拟写入的行情（code/price/volume/amount/signal_direction/adj_factor）
   - 不实际写库
2. **单次实跑**：`python scripts/rt_realtime_poll.py --once --execute`
   - 写 `store_sys_realtime.db.realtime_daily_snapshot`
   - 生产库零写入验证（md5 前后一致）
3. **计划任务注册验证**：`Get-ScheduledTask -TaskName "FusionTrader-RealtimePoll"`
   - State=Ready
4. **留痕**：`data/dsdev011/deploy_receipt.json`（含 dry-run 输出、单次实跑结果、计划任务注册结果、生产库 md5 前后）

### 块 E（不做·边界声明）

- **不写生产业务库**（fusiontrader.db 全程 mode=ro 或未碰）
- **不写 signals 表**（那是 B 侧盘后管道产物，不由本单生成）
- **不新增算法/不改业务逻辑**（仅调用已有函数）
- **不改 `src/indicators/` / `src/data/realtime/` 任何文件**
- 不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表（DEV 段回合自取）

---

## 三、硬边界

- **零写生产业务库**：`fusiontrader.db` 全程不碰或 mode=ro；
- **仅写实时库** `store_sys_realtime.db.realtime_daily_snapshot`；
- **R7 只增不改**：新增脚本 + 注册计划任务，不修改已有脚本/裁定/复核报告；
- **不造数（R1）**：实时行情源不可达时如实记录错误、不填默认值；
- **降级显式告知**（N-5）：DegradationManager 产生事件写 agent 侧日志、不上用户页面（B62-02 合规）；
- **禁写"双源交叉验证通过"**（PM-088）；
- **不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表**（DEV 段回合自取）；
- **本单 ≠ 实时通道正式运行 ≠ de038 第 4 项 PASS ≠ R5 闭环 ≠ DS-DE-108 结案**。

---

## 四、交付物与落点

1. `虚拟团队/流转/交付-DS-DEV-011-实时行情通道正式启用部署-开发.md`
   - 块 A 脚本代码全文 + dry-run 输出
   - 块 B 计划任务注册结果（PowerShell `Get-ScheduledTask` 输出）
   - 块 C indicators 实时接入验证
   - 块 D 验证留痕（dry-run / 实跑 / 生产库 md5）
   - 硬边界合规
2. `scripts/rt_realtime_poll.py`（新增脚本）
3. `data/dsdev011/`：
   - `dryrun.json`（dry-run 输出）
   - `execute.json`（单次实跑结果）
   - `deploy_receipt.json`（部署收据）
   - `prod_db_md5_before.txt` / `prod_db_md5_after.txt`
4. 台账 DEV 段自取回合号（前最大 DEV-010 → 011），**不改索引主表**

---

## 五、验收口径（PM 粗评）

- **脚本在位**：`scripts/rt_realtime_poll.py` 存在、`--once --dry-run` / `--once --execute` 均可运行；
- **计划任务注册**：`FusionTrader-RealtimePoll` State=Ready；
- **实时库写入**：`realtime_daily_snapshot` 表 UPSERT 成功、signal_direction 有值；
- **indicators 实时接入**：`factor_json` 有实时指标值；
- **生产库零写入**：md5 前后一致；
- **降级显式告知**：DegradationManager 事件写 agent 侧日志。

> 📌 可直接复制转发的提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。