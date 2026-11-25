# 派单：DS-QA-113 · 独立复核 DS-DEV-018 DS-DE-152 监控迁移

> **单号**：DS-QA-113　**索引**：#422　**台账回合**：QA-113（测试/质量真独立会话自取）
> **派发角色**：PM　**承接角色**：**测试/质量（真独立会话，非 PM/架构/数据工程/开发代跑、非子代理）**
> **任务性质**：R11 独立复核（协调线，测试/质量产出复核报告，PM 采信结案）
> **立单时间**：2026-11-26　**优先级**：P0 · 明日切换前必须完成

---

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|--------|----------|----------|-------------|
| **白名单检查** | `grep DS-QA-113 白名单.md` | 否 | PM / 2026-11-26 |
| **读索引实行** | `grep -n "DS-QA-113" 虚拟团队/流转/00-任务闭环索引.md` | 无同编号 | PM / 2026-11-26 |
| **读被复核交付件** | `stat 虚拟团队/流转/交付-DS-DEV-018-监控迁移Ubuntu-开发.md` | mtime 01:13 | PM / 2026-11-26 |
| **三源一致性** | 索引=台账=交付件 | 一致 | PM / 2026-11-26 |

> **派单人确认**：DS-DEV-018 已交付（`交付-DS-DEV-018-监控迁移Ubuntu-开发.md`），PM 粗评 PASS，现派测试/质量独立复核。
> **派单人/时间**：PM / 2026-11-26

---

## §一 复核对象

**被复核任务**：DS-DEV-018 DS-DE-152 监控迁移 Ubuntu
**交付件**：`虚拟团队/流转/交付-DS-DEV-018-监控迁移Ubuntu-开发.md`
**改动文件**：
- `scripts/monitor_tasks.py`（`ScheduledTaskHeartbeatChecker` → `SystemdUnitHeartbeatChecker`）
- `config/monitor_tasks.yaml`（路径 + unit 名 + 心跳任务清单）
- `scripts/systemd/install_all_units.sh`（新增 monitor 数组）
- `scripts/systemd/fusiontrader-de152-monitor.service/.timer`（新增）

---

## §二 复核范围（七项硬条件逐项独立复算）

| # | 复核点 | 独立复算方法 | 通过标准 |
|---|--------|--------------|----------|
| **C-1** | 语法/可解析 | 1) `bash -n scripts/systemd/install_all_units.sh` 2) `systemd-analyze verify scripts/systemd/fusiontrader-de152-monitor.{service,timer}` 3) `.venv/bin/python -c "import yaml; yaml.safe_load(open('config/monitor_tasks.yaml'))"` | 三项 exit=0 |
| **C-2** | checker 类名变更无遗留 | `grep -rn "ScheduledTaskHeartbeatChecker\|scheduled_task_heartbeat" scripts/ config/` | 仅历史文档/注记命中，**代码/配置零命中** |
| **C-3** | 8 检查器全跑 | PM 亲跑 `--once` 输出 25 项（8 检查器），测试复跑确认 | 8 检查器全执行、逐项状态真实 |
| **C-4** | 过渡期分流正确 | 亲跑 `--once` 观察：7 个未装 unit 应报 warning（not-found）而非 critical「从未运行」 | 7 unit warning、0 误报 critical |
| **C-5** | enable_only 分流正确 | 检查 de065-bmonitor 报「未安装」而非「未运行」（设计上只 enable 不 start） | de065 报 transitional warning |
| **C-6** | 零越权边界 | 1) 生产库 md5 前后对比 2) `src/` mtime 对比 3) 无子进程、无网络装包、无 OOS/gate/admission 调用 | 零写非目标、零改业务代码、零越权 |
| **C-7** | 交付件 self-check 与实测一致 | 亲跑 `--once` 输出 vs 交付报告 §self-check 逐项对照 | 25 项状态一致（15/25 通过、EXIT=1） |

---

## §三 R11 三机械校验（硬性前置，缺一不可）

1. **报告 mtime > 复核单 mtime > 交付件 mtime**（时间序正序）
2. **首屏真独立署名**：报告首行必须含 `测试/质量真独立会话`、`非 PM/架构/数据工程/开发代跑`、`非子代理`
3. **取证可复跑**：`data/dsqa113/independent_verification_summary.md` 含全部复核命令、输出、结论，PM 可独立 `bash` 复跑

---

## §四 结论分档

| 档 | 条件 | 处置 |
|---|------|------|
| **PASS** | C-1~C-7 全绿、R11 三机械全过 | PM 采信，DS-DEV-018 结案，索引 #421/#422 同步转终态 |
| **PASS_WITH_CAVEAT** | 主指标达标但有非阻断观察项（如已安装单元的触发判定待安装后验证） | PM 采信挂账，DS-DEV-018 结案 |
| **FAIL** | 任一硬条件不达标 | 退回 DS-DEV-018 返工，不结案 |

---

## §五 执行约束（红线，违反即无效）

- ✅ **全程只读**：生产库 `mode=ro`、实时库 `mode=ro`、不写任何库
- ✅ **真独立会话**：产出会话＝测试/质量角色会话，**非** PM/架构/数据工程/开发代跑，**非**子代理
- ✅ **取证落盘**：`data/dsqa113/independent_verification_summary.md` 逐项可复跑
- ❌ 禁起子代理、禁装包、禁常驻、禁跑 OOS、禁判 gate/admission、禁代改代码/文档
- ❌ 禁改交付件原文、禁改索引主表（仅文末追加变更记录）

---

## §六 交付物

| # | 文件/路径 | 性质 |
|---|-----------|------|
| 1 | `虚拟团队/流转/复核报告-DS-QA-113-独立复核-DS-DEV-018-监控迁移Ubuntu-测试质量.md` | 新增 |
| 2 | `data/dsqa113/independent_verification_summary.md` | 新增 |

---

## §七 依据

- AGENTS.md §二.4：白名单任务三读一核（本单非白名单但同标准）
- AGENTS.md §二.11：R11 真独立复核铁律（被复核写代码+改配置 → 必派 R11）
- DS-QA-056 教训：承接角色不符（架构会话冒充测试/质量）→ 标记无效、重派，**本单强制约束承接角色=测试/质量真独立会话**
- DS-DEV-018 交付报告 §五「待复核提示」：本机过渡期无法实测已安装单元的触发判定，需测试在真实环境复核

---

## §八 后续流程

1. **测试/质量真独立会话执行** → 产出复核报告 + 取证
2. **PM 采信**（读报告 + 独立抽查 1-2 项复核命令）
3. **PM 更新索引**：#421 DS-DEV-018 → 终态、#422 DS-QA-113 → 终态
4. **PM 结案提交**（协调线，PM-576，按 §十 四字段锁定值执行）

---

*PM 派单 · 2026-11-26 · DS-QA-113*