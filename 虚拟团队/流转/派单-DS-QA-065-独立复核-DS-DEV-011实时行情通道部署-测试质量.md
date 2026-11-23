# 派单 · DS-QA-065 · 独立复核 DS-DEV-011（实时行情通道正式启用部署）· 测试/质量

> **单号**：DS-QA-065（PM 统一分配；QA 段前最大 064→065、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
> **派发角色**：项目经理 PM（兼产品）
> **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理、非代笔）
> **任务性质**：独立复核 R11——DS-DEV-011 部署单（盘中轮询脚本 + Windows 计划任务 + indicators 接入），按 R11 铁律必须真独立会话复核
> **派发时点**：2026-11-22 18:0x
> **前置核查**：`pre_dispatch_check.sh DS-QA-065` EXIT=0
> **复核对象**：DS-DEV-011（交付件 `交付-DS-DEV-011-实时行情通道正式启用部署-开发.md`，DEV 段，交付 mtime 2026-11-22 18:01）
> **粗评依据**：PM 粗评 PASS_WITH_CAVEAT（四块完成、生产库零写入、计划任务注册成功、盘后降级如实登记）

---

## 〇、一句话说清要干什么

开发会话完成 DS-DEV-011 部署单：写 `rt_realtime_poll.py`（三种运行模式，复用 RealtimeService + get_signal_direction）、注册 Windows 计划任务 `FusionTrader-RealtimePoll`、激活 indicators 实时接入。你要独立核实：**生产库零写入（md5 验证）、计划任务 State=Ready、脚本可运行、降级显式告知（N-5）、不造数、盘后降级如实登记**，并给三档总评。

---

## 一、前置状态核实表（必填）

| 核查项 | 命令/方式 | 结果 | 核查人/时点 |
|---|---|---|---|
| 白名单检查 | `grep DS-DEV-011 WHITELIST_RULES.md` | 否 | PM / 11-22 18:0x |
| 读索引实行 | `grep -n "DS-DEV-011" 00-任务闭环索引.md` | #350 部署交付 | PM / 11-22 18:0x |
| 读台账回合 | `grep "^## 回合 PM-446" 05-台账.md` | 在案（派单）+ PM-453（粗评） | PM / 11-22 18:0x |
| 交付件 mtime | `stat 交付-DS-DEV-011*.md` | 2026-11-22 18:01 | PM / 11-22 18:0x |
| 白名单 | `grep DS-DEV-011 .workbuddy/memory/WHITELIST_RULES.md` | 无此项 | PM / 11-22 18:0x |
| 三源一致 | 索引=台账=交付件 | ✅ 一致 | PM / 11-22 18:0x |

---

## 二、复核范围与关注点

### C-1（核心）块 A 脚本部署到位
- `scripts/rt_realtime_poll.py` 存在（14K）、可导入；
- 三种运行模式：`--once --dry-run` / `--once --execute` / `--loop`；
- 复用 `RealtimeService.fetch_l1_l3()` + `get_signal_direction()` + `indicators_bridge.compute_realtime_indicators`；
- 降级日志去重修复（55条→1条真实迁移+54去重）；
- 退出码修复（盘后降级报 0，避免计划任务误报）。

### C-2（核心）块 B 计划任务注册成功
- Windows 计划任务 `FusionTrader-RealtimePoll` State=Ready；
- Action: `python.exe scripts/rt_realtime_poll.py --loop`；
- Trigger: Daily 09:25:00，ExecutionTimeLimit 6h；
- 手动触发验证：State=Running、PID 2864、命令行含 `--loop`；
- **PostCloseIntegrityGuard 独立性**：State=Ready，未受影响。

### C-3（核心）块 C indicators 实时接入激活
- `rt_realtime_poll.py` 调用 `indicators_bridge.compute_realtime_indicators`（R4 唯一入口）；
- **盘后时段无实测数据**（written=0），需交易时段首跑验证；
- 交付件如实登记，不虚报"已验证"。

### C-4（核心）块 D 生产库零写入
- 生产库 `fusiontrader.db` md5 前后一致 `4c3164482ca10697ed6edaf883afd650`；
- 仅写实时库 `store_sys_realtime.db.realtime_daily_snapshot`；
- 本轮盘后降级 written=0（预期）。

### C-5 不造数（R1）+ 降级显式告知（N-5）
- 行情不可达如实记 failed + note，不填默认值；
- adj_factor 缺失返回 None（不填 1.0）；
- DegradationManager 真实状态迁移写 agent 侧日志 `data/rt_poll_log/degrade_*.json`；
- 空操作事件（from_state==to_state）去重不落盘。

### C-6 硬边界 + R11 三机械
- 未判 gate（0/23）、未触 OOS、不升 admission、不起子代理、不改索引主表（PM 更新）；
- **三机械校验**：①mtime 正序（派单 < 脚本 < 取证 < 交付 < QA 派单 < 报告）②首屏署名测试/质量真独立会话 ③证据 `data/dsdev011/` 可复跑；
- **复跑纪律**：复跑若重写证据 JSON 须 `cp -p` 备份原件、复跑另存 `*.pm453-rerun.json`、恢复 md5/mtime（R7）。

### Caveat 确认（如实登记，非阻断）
- **盘后时段无实时数据**（written=0），需交易时段首跑验证；
- **bid1/ask1 写入 note JSON** 而非独立列（表无该列+源不返，按 R7 不改 schema）；
- **factor_json 未拿到实测值**（需交易时段首跑验证）。

---

## 三、硬边界（复核方）

- 只出复核报告 + `data/dsqa065/` 取证，**不改任何原文**、**不写任何库**、不判 gate、不触 OOS、不升 admission、不起子代理、不改索引主表（QA 段回合自取）；
- **复核放行 ≠ 实时通道正式运行 ≠ 盘中首跑验证 ≠ de038 第 4 项 PASS ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission**。

---

## 四、交付物

- `虚拟团队/流转/复核报告-DS-QA-065-独立复核-DS-DEV-011实时行情通道部署-测试质量.md`：首屏三档总评、C-1~C-6 逐项定级 + 证据引用；
- `data/dsqa065/`：复跑取证；
- 台账 QA 段回合自取、不改索引主表。

---

## 五、依据

用户 11-22 18:0x 指令；派单-DS-DEV-011；交付-DS-DEV-011（DEV 段）；粗评 PM-453；`data/dsdev011/`（dryrun/execute/deploy_receipt/prod_db_md5_before/after）；`scripts/rt_realtime_poll.py`；`src/data/realtime/service.py`（RealtimeService.fetch_l1_l3）；台账 PM-446/PM-453；`01-红线与约束.md` R1/R5/R7/R11；DS-AR-005/034（实时通道契约）。

> 📌 提示词见 PM 会话正文，本文件只留占位注记。