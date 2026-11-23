# 派单 DS-DE-142 · RealtimePoll 计划任务设置根治（取消/延长 6h 时限 + 失败自动重启 + 漏跑补跑）

- **单号**：DS-DE-142（系统线·数据工程段·运维根治小单）
- **索引号**：#368
- **任务性质**：新派单（配置根治单）
- **承接**：用户 2026-11-23 10:0x 指令「另立一张小单改任务设置——取消/延长 6 小时时限 + 加失败自动重启 + 开启漏跑补跑」；上接 PM-476（RealtimePoll 进程被终止 `0xC000013A`、手动拉起后仍降级无写入）与该任务设置实查基线。
- **边界声明（先读）**：**本单只改 Windows 计划任务设置，不改任何脚本源码、不写任何业务库**。进程拉起后「取不到数、降级 L2_POST_CLOSE、写入 0 行」的根因排查属在途 **DS-DE-139 块 C**，本单不重复排查、不改 `scripts/rt_realtime_poll.py` 一行。两单互补不重叠：本单治「每天被强杀 / 失败不重启 / 漏跑不补跑」，DS-DE-139 块 C 治「进程活着但取不到数」。

---

## 一、背景（PM 实查，非自述）

- 任务名：`FusionTrader-RealtimePoll`；动作：`C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe scripts/rt_realtime_poll.py --loop`；触发器：每天 09:25 一次。
- 当前结果码：`0xC000013A`（STATUS_CONTROL_C_EXIT = 进程被终止），实时库写入停在 11-20。
- **PM 实查设置基线（before，2026-11-23 10:00）**：

| 设置项 | 当前值 | 问题 |
|---|---|---|
| `ExecutionTimeLimit` | `PT6H` | 09:25 启动 + 6h 时限 = **15:25 准点强杀**，与"被终止"码吻合，每天必然结局 |
| `StartWhenAvailable` | `False` | 错过触发时间不补跑（如机器 09:25 关机 → 当天整天不跑） |
| `RestartCount` | `0` | 失败后不自动重启 |
| `RestartInterval` | 空 | 无重启间隔 |
| `MultipleInstances` | `IgnoreNew` | **合理，保留不动**（防重复实例） |

---

## 二、任务范围（三项，逐项验收）

### 项 1 · 取消或延长 6 小时时限
- 将 `ExecutionTimeLimit` 从 `PT6H` 改为**无限制**（Windows 计划任务设 0 / PowerShell `New-TimeSpan -Seconds 0`）**或**足够覆盖整个交易日的时长（如 `PT23H`）。二选一，数据工程按对该任务语义最稳妥的方式决定，并在交付件写明选型理由。
- **硬验收**：改后用 `Get-ScheduledTask -TaskName 'FusionTrader-RealtimePoll' | Select -Expand Settings | Select ExecutionTimeLimit` 实查，值不再是 `PT6H`。

### 项 2 · 加失败自动重启
- 设 `RestartCount ≥ 1`（建议 3），`RestartInterval` 设为明确正数（建议 5 分钟，格式 PT5M）。
- **硬验收**：实查 `RestartCount` / `RestartInterval` 均为设置后的非默认值；并在交付件给出该参数在「脚本异常退出」场景下的生效依据（官方文档或本机可控验证，二选一）。
- 注意：`MultipleInstances=IgnoreNew` 保留，避免重启时叠出多个轮询进程。

### 项 3 · 开启漏跑补跑
- 设 `StartWhenAvailable = True`。
- **硬验收**：实查值为 `True`。

### 不改项（防范围膨胀）
- 不改触发器（仍 09:25 每天一次）、不改动作命令行、不改 `MultipleInstances=IgnoreNew`。
- 不改 `scripts/rt_realtime_poll.py`（含其 `--loop` 留活逻辑）及任何 `src/` 代码。
- 不重启当前正在跑的 RealtimePoll 进程（改设置对新触发生效即可；不干扰当前止血态）。

---

## 三、交付物与取证（`data/dsde142/`）

1. **改前备份**：导出当前任务 XML（`(Export-ScheduledTask -TaskName 'FusionTrader-RealtimePoll') | Set-Content data/dsde142/before.xml`），作为可回滚基线。
2. **改后快照**：导出 `after.xml`，与 `before.xml` diff，只包含项1/2/3 对应字段变化（可多出 Windows 自身元数据时间戳，但不得有触发器/动作/实例策略变化）。
3. **设置实查证据**：before/after 的 `Get-ScheduledTask ... Settings` 输出截图或文本，逐项对应三项硬验收。
4. **交付报告**：`虚拟团队/流转/交付-DS-DE-142-RealtimePoll计划任务设置根治-数据工程.md`，首屏署名数据工程真独立会话，三块逐项给结论 + 实查值 + 选型理由 + 边界自证 + 回滚方法。
5. **台账**：DE 段自取流水号（前最大 DE-166 → 后续按规则取），只在文末追加变更记录，不整体重写台账、不改他人回合；索引主表状态行由 PM 改。

---

## 四、硬边界（R 系列）

- **零写生产业务库**（md5 `4c316448…` 锚点不变）与实时库业务表；本单是 Windows 任务配置操作，不涉及任何数据写入。
- **R1 不造数**、**R7 只增不改**：改配置前必须留 `before.xml` 备份；不得删除任务、不得覆盖他人产出。
- **R5 / PM-088**：本单不产生数据，无需双源标注；禁止借本单名义写"双源交叉验证通过"。
- **N-5 / B62-02**：不新增任何页面告警；配置操作只留 agent 侧证据。
- **免费源原则**：不采购、不引入商业源。
- **不判 gate（0/23）、不触 OOS、不升 admission、不改 registry、不重判资产（DA-SYS-03/07 归守门人）、不起子代理、不改索引主表**。
- **R11**：本单交付后 PM 粗评 + 机械复跑三项设置实查；因不涉及脚本源码与数据写入，不强制派测试会话独立复核；若交付附带新增可复跑验证脚本，则按 R11 派 QA 复核。PM 不代写任何复核报告。

---

## 五、验收判据（PM 粗评逐项对照）

| 验收项 | 通过标准 |
|---|---|
| 项1 时限 | `ExecutionTimeLimit` ≠ `PT6H`，写明选型理由 |
| 项2 重启 | `RestartCount ≥ 1` 且 `RestartInterval` 为正数，附生效依据 |
| 项3 补跑 | `StartWhenAvailable = True` |
| 备份 | `before.xml` / `after.xml` 齐，diff 只含目标字段 |
| 不改项 | 触发器/动作/MultipleInstances 三项前后一致 |
| 边界 | 生产库 md5 不变、无 src 改动、未碰 DS-DE-139 块 C 范围 |

**派单 ≠ 改设置完成 ≠ 明日 15:25 不再被杀 ≠ 盘中写入恢复**——改完须经 PM 复跑设置实查才算闭环；盘中写入恢复另由 DS-DE-139 块 C 负责。

---

## 六、业界参考栏

- 【照搬】Windows 任务计划程序官方语义：`ExecutionTimeLimit`（运行时限，到点终止）、`RestartCount`/`RestartInterval`（失败重启次数与间隔）、`StartWhenAvailable`（计划时间错过后尽快补跑）——均为系统原生参数，不引入第三方组件。
- 【适配】常驻轮询型进程（本例 `--loop` 长驻脚本）应取消时限强杀、配失败重启、开补跑，同时对 `MultipleInstances` 保持 `IgnoreNew` 以防重启叠实例；该组合针对本项目"每天 09:25 单次触发 + 常驻到收盘"的作业形态适配，非通用模板照搬。
