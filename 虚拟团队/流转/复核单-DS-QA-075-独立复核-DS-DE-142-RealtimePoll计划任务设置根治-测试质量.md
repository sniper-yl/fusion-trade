# 复核单 DS-QA-075 · 独立复核 DS-DE-142（RealtimePoll 计划任务设置根治：时限/重启/补跑）

**任务性质**：系统线·测试/质量·独立复核（新派单）
**单号**：DS-QA-075（QA 段前最大 DS-QA-074 → 075）
**派单方**：PM
**承办方**：测试/质量（**真独立会话**——非 PM/架构/数据工程/开发自兼，非子代理。R11 铁律：复核报告只能由测试/质量会话产出）
**派单时间**：2026-11-23 10:4x
**前置核查**：`pre_dispatch_check.sh DS-QA-075` EXIT=0；单号前缀与文件名查重=0

---

## 一、复核对象（注意：本单复核对象是 Windows 计划任务设置，非业务代码）

- 交付件：`虚拟团队/流转/交付-DS-DE-142-RealtimePoll计划任务设置根治-数据工程.md`（mtime 10:41:45）
- 派单：`虚拟团队/流转/派单-DS-DE-142-RealtimePoll计划任务设置根治-数据工程.md`（mtime 10:00:17）
- 取证目录：`data/dsde142/`（4 文件：before.xml 10:32:02 / before_settings.json 10:32:06 / after.xml 10:41:21 / after_settings.json 10:41:23）
- 被改对象：Windows 计划任务 `FusionTrader-RealtimePoll`（**真实系统设置，非代码文件**）
- 关联：PM-476 实查基线（PT6H / StartWhenAvailable=False / RestartCount=0）、PM-477 拉起止血、PM-478 派单

## 二、PM 粗评已独立复跑的项（正向，复核仍须独立再跑确认）

PM 未采信交付件自述，已用 `Get-ScheduledTask -TaskName 'FusionTrader-RealtimePoll'` **实查当前真实设置**，均成立：
- `ExecutionTimeLimit=PT0S`（改前 PT6H）✅ 取消时限
- `StartWhenAvailable=True`（改前 False）✅ 漏跑补跑
- `RestartCount=3`、`RestartInterval=PT5M`（改前 0 / 空）✅ 失败自动重启
- 不改项保留：`MultipleInstances=IgnoreNew`、触发器每天 09:25、动作 `pythoncore-3.14\python.exe scripts/rt_realtime_poll.py --loop` ✅
- `data/dsde142/` before.xml vs after.xml diff 仅含目标字段：`ExecutionTimeLimit` 改值 + 新增 `<RestartOnFailure><Count>3</Count><Interval>PT5M</Interval></RestartOnFailure>` + 新增 `<StartWhenAvailable>true</StartWhenAvailable>`，无其他字段变动 ✅
- before_settings.json / after_settings.json 与实查值一致；生产库 md5 `4c3164482ca10697ed6edaf883afd650` 复算未变；mtime 正序（派单 10:00 < before 10:32 < after 10:41 < 交付 10:41:45）✅

## 三、复核必答项

### C-1（核心卡点）三项设置当前真实值——必须独立实查，不能只看 after.xml
- 用 PowerShell `Get-ScheduledTask -TaskName 'FusionTrader-RealtimePoll'` 读**当前真实值**（不是取证文件里的快照），逐项确认：`ExecutionTimeLimit=PT0S` / `StartWhenAvailable=True` / `RestartCount=3` / `RestartInterval=PT5M`。
- **必答**：当前实查值是否与交付件声明一致？若不一致（如会话切换、任务被他人改回、after.xml 与系统实际脱节），据实定位并判定。
- 注意：当前任务 State=Running（PM-477 拉起的进程仍在），读任务设置不受进程运行影响；**复核不得重启/停止该进程、不得改动任何设置**。

### C-2（核心卡点）改动范围不越界——XML diff 只含目标字段 + 不改项保留
- 独立比对 `before.xml` / `after.xml`：确认 diff 仅含时限、重启、补跑三类字段；**触发器（每天 09:25）、动作命令行、`MultipleInstances=IgnoreNew`、优先级、网络条件等均未改**。
- **必答**：是否存在越界改动（如触发器被改、动作被改、实例策略变成 Parallel、优先级变化）？如有即 FAIL 并指出具体字段。

### C-3 回滚方法可执行性（R7 可回滚）
- 交付件 §四给出回滚命令：`Unregister-ScheduledTask` + `Register-ScheduledTask -Xml (Get-Content before.xml | Out-String)`。
- **必答**：`data/dsde142/before.xml` 是否为完整可导入的任务 XML（含 Task/Triggers/Actions/Settings/Principal 等必要节点）？回滚命令在语法与语义上是否可行？**复核只做静态核验，不得实际执行回滚**（会破坏当前已改设置）。若 before.xml 不完整或回滚命令有误，要求交付件补正。

### C-4 机械项复核（PM 已跑，复核独立再跑确认）
- 生产库 md5 复算一致；`data/dsde142/` 4 文件在位；mtime 正序；交付件首屏署名数据工程真独立会话；before/after_settings.json 与系统实查值一致；R7 改前留 before.xml 备份。逐项 PASS/FAIL + 证据。

### C-5 交付边界如实性——"改设置"不等于"盘中写入恢复"
- 本单只改计划任务设置（治"每天 15:25 被强杀 + 失败不重启 + 漏跑不补跑"），**不解决**"进程活着却取不到数、今日实时库写入 0 行"——后者归 DS-DE-139 块 C（QA-072 复核中）。
- **必答**：交付件是否严格限定在"三项设置根治"，有无越界声称"盘中写入已恢复""实时数据已正常"？下游是否可能误读？如有误导表述，要求补注记。

## 四、三档总评口径

- **PASS**：C-1~C-5 全部澄清，当前实查三项设置与声明一致、diff 无越界、回滚可行、md5 未变、边界如实。
- **PASS_WITH_CAVEAT**：设置本身改对，但存在如实标注的边界（如回滚命令需补正、盘中写入仍待 DE-139 块 C），且 C-1/C-2 已给可信结论。
- **FAIL**：当前实查设置与声明不符、XML diff 有越界改动（触发器/动作/实例策略被改）、before.xml 不可回滚且拒不补正、md5 变化、交付越界声称写入已恢复、或 R1 造数。

## 五、交付物与落点

1. `虚拟团队/流转/复核报告-DS-QA-075-独立复核-DS-DE-142-RealtimePoll计划任务设置根治-测试质量.md`——首屏标注"产出会话：测试/质量（真独立会话）"，三档总评 + C-1~C-5 逐项证据。
2. 取证目录 `data/dsqa075/`：当前 `Get-ScheduledTask` 实查输出（要求带时间戳）、before/after XML diff 独立重算、before.xml 结构完整性核验、md5 复算、文件清单与 mtime。
3. 台账 QA 段自取回合号（以台账实际最大为准），只在文末追加变更记录，不整体重写台账、不改他人回合；索引主表状态行由 PM 改。

## 六、硬边界

- 只复核不代交付，不改任何计划任务设置、不重启/停止进程、不改交付件/取证文件/既有报告原文（R7）；不造数（R1）。
- 零写生产库和实时库业务表（只读 `mode=ro`）；md5 须保持 `4c316448…`。
- 不判 gate(0/23)、不判 admission、不触 OOS、不升 admission、不改 registry、不重判资产（DA-SYS-03/07 归守门人）、不起子代理、不改索引主表。
- **C-1 当前设置实查、C-2 改动范围不越界为核心卡点必须给结论**；禁止"流程走完即 PASS"；确认设置未真正生效或越界改动即 FAIL。
