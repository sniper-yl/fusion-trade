# 派单 · DS-QA-048 · 独立复核 DS-DE-116（DA-SYS-05 覆盖度增强·三交易日盘中定时采样调度）（测试/质量 · 系统线）

> **单号**：DS-QA-048（QA 段前最大 DS-QA-047；落盘前 `grep DS-QA-048` 全库=0 自证，只增不复用。**编号由 PM 统一分配**，§五.2 分配即登记）
> **派发角色**：项目经理 PM（兼产品）——系统线派单权唯一持有者
> **承接角色**：测试/质量（真独立会话，非子代理，非编排子代理）
> **线别**：系统线（DA-SYS-05 覆盖度增强，未来 3 交易日盘中采样调度链路）
> **复核对象**：`交付-DS-DE-116-DA-SYS-05覆盖度增强三交易日盘中定时采样调度-数据工程.md`（mtime 2026-11-20 16:52:34）+ `派单-DS-DE-116`（16:23:38）+ `data/dsde116/` 全证据 + `scripts/dsde116_live_sampler.py` + `config/neodata_connector.json` + Windows 计划任务实况
> **复核定位**：**验证"调度链路已搭好且独立进程实跑可达"这一机械交付真实性**，R11 独立复核。**复核放行 ≠ 覆盖度达标 ≠ DA-SYS-05 状态变更 ≠ DS-DE-113/116 结案**（见 §四）

---

## 一、复核背景
DA-SYS-05 覆盖度增强因历史 live 样本不可事后补采（QA-046 裁定的 live 口径），须靠未来 3 交易日盘中真实采样补齐。用户 11-20 16:22 拍板 Windows 任务计划程序方案（每交易日 09:30/13:00 触发、120s 采样、11-23/24/25 三天）。PM 发现原采样脚本硬依赖 `CODEBUDDY_MCP_CONFIG` 会话临时变量（仅 Process 级），计划任务独立进程会 KeyError 崩溃，故派单要求先做凭证持久化改造 + 独立进程实跑验证。交付件称调度链路完工、V2 独立进程 + V4 SYSTEM 计划任务双证达标。PM 已独立复跑，按 R11 派复核。

## 二、前置状态核实表（派单规范强制）

| 核查项 | 核查结果 | 核查人/时间 |
|---|---|---|
| 白名单检查 | DA-SYS-05 为白名单任务，但本单复核对象 DS-DE-116 是"调度实施单"非解锁本身；PM 已对 DA-SYS-05 单独做三读一核（维持 DS-DE-107 解锁态） | PM 19:5x |
| 读索引实行 | 复核对象 DS-DE-116 在索引 #308，PM 本次从"已派单·在途"改为"已交付·粗评 PASS_WITH_CAVEAT·待 R11" | PM 19:5x |
| 读台账最新回合 | DS-DE-116 交付回合 DE-132（2026-11-20 16:5x），交付件 mtime 16:52:34 | PM 19:5x |
| 读交付件 mtime | 2026-11-20 16:52:34 > 派单 16:23:38，正序成立 | PM 19:5x |
| hm_map 专项核查 | 不涉及 | PM 19:5x |
| 三源一致性 | 索引 = 台账 DE-132 = 交付件 mtime，一致 | PM 19:5x |
| 派单前置脚本 | `pre_dispatch_check.sh DS-DE-116` 返回"允许生成派单" | PM 19:54 |

## 三、常规复核项（逐项给结论）
1. **调度任务真实注册**：`Get-ScheduledTask -TaskName FusionTrader-DSDE116-Sampler` 实况（PM 实测 State=Ready / LastTaskResult=0 / NextRun=2026-11-23 09:30:00）；触发器每周一/二/三 09:30+13:00、SYSTEM 最高权限、StartWhenAvailable=True；配置导出 `data/dsde116/task_export_FusionTrader-DSDE116-Sampler.xml`（2591 字节）。
2. **前置改造（关键·DS-DE-116 立项根因）**：`CODEBUDDY_MCP_CONFIG` 会话依赖是否真消除——凭证落 `config/neodata_connector.json`（PM 实测 md5 `fe0e81b556714f732a04ca1d61e74cba`）、`.gitignore` 第6行保护；采样器加载优先级 config_file → process_env → 两者皆无 exit 2 + FATAL 文案；**凭证明文不得进 git、不落日志**。
3. **独立进程实跑（验收硬条件）**：V2 `env -u CODEBUDDY_MCP_CONFIG` 剥离会话变量后纯配置文件驱动 selftest 成功（`cfg_src=config_file`、3 条样本、`query_time` 秒级打点）；V3 缺配置失败路径 exit 2 + FATAL（非裸 KeyError）；V4 真实 SYSTEM 计划任务进程实跑 LastResult=0、走 `config_file`、按 `NOT_TRADING_DAY` 正确退出。**PM 关注点请测试核实**：V4 日志仅显示"启动→交易日判定退出"，未直接展示 connector 采数动作，交付件措辞"连上 connector 采到数据后退出"与日志略有出入——请裁定 V4 证据强度是否足够，还是须以 V2（独立进程 selftest 真实采数）为主证。
4. **采样产物口径预埋**：样本落点 `data/dsde116/samples/`、每 120s × 3 标的（600519.SH/000933.SZ/603235.SH）；每条含 `source_tag=mcp_neodata`/`query_time`/`local_recv_wallclock`/`wallclock_delta_s`/`market_status`/`trace_id`；**caliber 字段标"平台口径非交易所 tick"（PM-326）**；selftest `counted=false` 不混入覆盖度池；connector 失败记 ERROR 不补数（R1）。
5. **零越权**：未改 `src/`；未触 OOS；未写台账 DA-SYS-05 条目（v2 登记条件未达成）；未起子代理；未写 `复核报告-*.md`（R11）；生产库全程未写。

## 四、结论与边界
- 结论三档 PASS / PASS_WITH_CAVEAT / FAIL，逐项给结论+依据。
- 报告落 `虚拟团队/流转/复核报告-DS-QA-048-....md`，QA 段回合自取；**不改主表状态行**。
- **复核放行 ≠ 覆盖度达标 ≠ DA-SYS-05 状态变更 ≠ 结案**：覆盖度 7 门槛本单零重算、零判定，须等 11-23/24/25 三天真实盘中样本落地后由盘后统计回答；DA-SYS-05 维持 DS-DE-107 解锁基线、v2 不登记、gate 不判（仍 0/23）、OOS 不触。本复核只认证"调度链路机械交付真实 + 独立进程可达"。

## 五、依据链
`交付-DS-DE-116` 全文；`派单-DS-DE-116`；台账 PM-398/401 + DE-132；PM 本轮独立复跑（计划任务实况/凭证 md5/selftest/日志）；`data/dsde116/` 全证据；`scripts/dsde116_live_sampler.py`；`config/neodata_connector.json` + `.gitignore`；`01-红线与约束.md` R1/R7/R11；PM-326（平台口径≠交易所 tick）；`系统线任务派单编号规则.md` §五.2。

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
