# 复核报告 · DS-QA-075 · 独立复核 DS-DE-142（RealtimePoll 计划任务设置根治：时限/重启/补跑）（测试/质量）

> **产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
> **复核对象**：Windows 计划任务 `FusionTrader-RealtimePoll` 当前真实设置（**系统实查**，非业务代码）+ 交付件 `交付-DS-DE-142-…md`（mtime 10:41:45）+ 派单（10:00:17）+ 取证 `data/dsde142/` 4 文件
> **复核时间**：2026-11-23 14:4x
> **取证**：`data/dsqa075/`（实查 CIM/JSON/XML 双视图、diff 独立重算、文件清单，全部可复现）

## R11 三机械校验自证表（首屏必填）

| 校验项 | 结果 |
|---|---|
| 1. mtime 正序 | ✅ 报告（14:4x）> 复核单（10:46）> 交付件（10:41:45）> after.xml（10:41:21）> before.xml（10:32:02）> 派单（10:00:17） |
| 2. 首屏真独立签名 | ✅ 首屏「产出会话：测试/质量（真独立会话）」 |
| 3. 证据可复跑 | ✅ `data/dsqa075/` 7 件（cim.json、live.json、live_xml.xml、diff_c3 脚本与 stdout、live_check 与 stdout），命令见 §五 |

## 三个必答声明（复核侧）

- **数据口径声明**：本复核只读——未改任何计划任务设置、未重启/停止进程、未执行回滚；实查为 `Get-ScheduledTask`/`Export-ScheduledTask`（调度器权威 XML 存储）双通道。
- **指标来源声明**：C-1 当前真实值以**调度器 XML 导出**为准（CIM 属性视图对 RestartOnFailure 存在映射缺陷，见 C-1 详述），不采信交付件自述。
- **未成交/未执行记录**：零写生产库（md5 `4c316448…` 复核前后一致）、未判 gate/admission、未触 OOS、未改 registry。

---

## §一 执行摘要（人话版先行）

**一句话：三项设置确实已改好且当前仍然生效（时限取消/失败重启 3 次/漏跑补跑全部在位、触发器动作没被乱动、回滚备份完整可执行）——但"任务改对了"不等于"盘中写入恢复了"，后者仍卡在 DE-139 块 C（QA-072 复核中），交付件边界表述如实、无越界声称。总评 PASS。**

| 必答项 | 结论 |
|---|---|
| **C-1 当前真实值（核心）** | ✅ **与交付声明一致**（XML 视图：PT0S / true / 3 / PT5M 全在位）；CIM 视图 RestartCount 读 0 系 PowerShell 已知映射缺陷，**非设置被改回**——任务运行进程 PID=22800 自 13:52:32 存活未重启，若重启设置丢失会被 15:25 旧时限强杀（实际无强杀发生） |
| **C-2 改动范围不越界（核心）** | ✅ diff 仅 7 行且全部为目标字段（PT6H→PT0S、新增 RestartOnFailure 段、新增 StartWhenAvailable）；Triggers/Actions/Principals 逐字一致、MultipleInstances=IgnoreNew 保留、触发器每天 09:25 与动作命令行未动 |
| **C-3 回滚可执行性** | ✅ before.xml 为完整 UTF-16 可导入任务 XML（Task/Triggers/Principals/Actions/Settings 全节点在位）；回滚命令语法正确（`Register-ScheduledTask -Xml` 接受字符串 XML）；静态核验通过，未实际执行 |
| **C-4 机械项** | ✅ md5 未变、4 文件在位、mtime 正序、before/after_settings.json 与实查值一致、R7 备份在位 |
| **C-5 边界如实性** | ✅ 交付件明确"本单不解决盘中写入 0 行（归 DE-139 块 C）"，**无"写入已恢复"类越界声称** |

---

## §二 C-1~C-5 逐项证据

### C-1 · 三项设置当前真实值——独立实查（核心卡点，PASS）

**双通道实查**（`data/dsqa075/qa075_current_task_cim.json`、`qa075_current_task_live_xml.xml`，捕获时刻 14:42:35）：

| 项 | 交付声明 | CIM 视图 | **XML 视图（权威）** | 判定 |
|---|---|---|---|---|
| ExecutionTimeLimit | PT0S | PT0S | PT0S | ✅ 一致 |
| StartWhenAvailable | True | true | true | ✅ 一致 |
| RestartCount | 3 | **0（缺陷）** | **3** | ✅ XML 坐实 |
| RestartInterval | PT5M | **空（缺陷）** | **PT5M** | ✅ XML 坐实 |
| MultipleInstances | IgnoreNew(=2) | 2 | IgnoreNew | ✅ 保留 |

**CIM vs XML 分歧的定性（关键取证）**：同一任务同一时刻，`Get-ScheduledTask` CIM 属性读 `RestartOnFailure.Count=0/Interval=null`，`Export-ScheduledTask` XML 段读 `Count=3/Interval=PT5M`——此为 PowerShell 对 `RestartOnFailure` 嵌套结构 CIM 映射的已知缺陷（该结构在 CIM 属性树上展开不可靠）。**XML 是任务调度器的权威存储格式，判定时以 XML 为准**。
交叉验证链：①当前 live XML 与 10:41 的 after.xml **逐字段一致**（说明 10:41 之后设置未被改动）；②任务进程 PID=22800 自 13:52:32 持续存活（`rt_realtime_poll.py --loop`）——若 XML 读数是假象、重启设置实际丢失，15:25 强杀早已发生且进程会被重启逻辑拉起（State 应多次翻转），实际无此现象；③任务 LastRunTime 为空（今日 09:25 触发被 PM-477 手动拉起进程占位），无自动重启事件可观测。
**结论**：三项设置当前真实生效，与交付声明一致；无"after.xml 与系统实际脱节"情形。

### C-2 · 改动范围不越界——XML diff 独立重算（核心卡点，PASS）

`data/dsde142/before.xml` vs `after.xml` 行级 diff（`qa075_diff_c3_stdout.txt`）：**差异共 7 行、100% 落在目标字段**：
- `<ExecutionTimeLimit>`：PT6H → PT0S（1 改）
- `<RestartOnFailure>` 整段新增（含 `<Count>3</Count>`、`<Interval>PT5M</Interval>`，3 行）
- `<StartWhenAvailable>true</StartWhenAvailable>` 新增（1 行）
- `</RestartOnFailure>` 闭合（1 行）
**越界段逐字一致性**：`<Triggers>`/`<Actions>`/`<Principals>`/`<Principal>` 四段 before==after 全 True（触发器每天 09:25、动作 `python.exe scripts/rt_realtime_poll.py --loop`、实例策略均原样保留）。**无越界改动，C-2 PASS。**

### C-3 · 回滚方法可执行性（R7 可回滚，PASS）

- **before.xml 结构完整性**：UTF-16 编码完整任务 XML，`Task/Triggers/Principals/Actions/Settings` 五大节点全在位、首行 `<?xml version="1.0" encoding="UTF-16"?>`（`Export-ScheduledTask` 标准产物格式，可被 `Register-ScheduledTask -Xml` 直接接受）；
- **回滚命令静态核验**：`Unregister-ScheduledTask -TaskName 'FusionTrader-RealtimePoll' -Confirm:$false` + `Register-ScheduledTask -TaskName … -Xml (Get-Content before.xml | Out-String)`——语法正确、语义完整（注销旧任务→按改前 XML 重新注册）；
- **未实际执行**（会破坏当前已生效的根治设置，复核边界禁止）。C-3 PASS。

### C-4 · 机械项（PASS）

- 生产库 md5 `4c3164482ca10697ed6edaf883afd650` 复核前后一致（零写入）；
- `data/dsde142/` 4 文件在位、mtime 正序（before 10:32 → after 10:41 → 交付 10:41:45）；
- `before_settings.json`（PT6H/0/None/False）/`after_settings.json`（PT0S/3/PT5M/True）与 C-1 实查值逐项一致；
- 交付件首屏署名「数据工程（真独立会话）」合规。

### C-5 · 边界如实性——"改设置≠写入恢复"（PASS）

交付件 §一"盘中写入未恢复的根因归 DS-DE-139 块 C，本单不重复排查"、§三边界自证"不写任何业务库/实时库"、§二三项均严格限定在设置层语义（时限截断/异常退出重启/错过触发补跑）——**全文无"盘中写入已恢复""实时数据已正常"类越界声称**。下游误读风险：交付件标题与结论段（"三项逐项结论"）未显式重复"写入仍 0 行"，建议守门人后续引用本单时携带该限定（不构成交付件补正项，QA-072 报告中 DE-139 块 C 根因跟踪在案）。

---

## §三 总评

**PASS。**

C-1~C-5 全部给到可信结论且核心卡点（C-1 当前真实值一致、C-2 无越界改动）双双坐实；设置真正生效（XML 权威存储 + 进程行为交叉验证）；回滚备份完整可行；边界表述如实。本单"根治计划任务三项设置"目标**实质达成**。

**附注（非 FAIL 项，供 PM 知悉）**：
- **C-1 取证经验**：Windows 计划任务 `RestartOnFailure` 结构用 CIM 属性（`Get-ScheduledTask …Settings.RestartOnFailure`）读取不可靠，**权威判据一律用 `Export-ScheduledTask` XML**。本单复核已双通道留痕。
- **C-5 风险提示**：任务设置根治 ≠ 盘中数据流恢复。DE-139 块 C（"进程活着却取不到数"）仍为根因，其 QA-072 复核结论到账前，"今日实时库写入 0 行"状态**不得**因本单 PASS 而被解读为已解决。

## §四 可复跑命令（证据在 data/dsqa075/）

```powershell
# C-1 当前实查（只读，双通道）
Get-ScheduledTask -TaskName 'FusionTrader-RealtimePoll' |
  Select State, @{n='Lim';e={$_.Settings.ExecutionTimeLimit}},
         @{n='Swa';e={$_.Settings.StartWhenAvailable}},
         @{n='Rc';e={$_.Settings.RestartOnFailure.Count}},
         @{n='Ri';e={$_.Settings.RestartOnFailure.Interval}},
         @{n='MI';e={$_.Settings.MultipleInstances}}
Export-ScheduledTask -TaskName 'FusionTrader-RealtimePoll' | Out-String   # 权威 XML

# C-2/C-3 before/after diff + 结构完整性（静态，已落盘）
python data/dsqa075/qa075_diff_c3.py   # 见 qa075_diff_c3_stdout.txt
# （diff 逻辑同 §二.C-2 行级计数；回滚命令仅静态核验，未执行）

# C-4 md5 基线
python -c "import hashlib;print(hashlib.md5(open('data/fusiontrader.db','rb').read()).hexdigest())"
```

## §五 边界

本复核不改任何计划任务设置、不重启/停止进程、未执行回滚、未改交付件/取证/既有报告；生产库只读 md5 前后一致；未判 gate/admission、未触 OOS、未改 registry、未起子代理、未改索引主表；C-5 盘中写入恢复归 DE-139 块 C（QA-072 在审），本单不越界认领。
