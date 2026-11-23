# 交付 · DS-DE-142 · RealtimePoll 计划任务设置根治（数据工程）

**产出会话：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）**

- 单号：DS-DE-142
- 台账回合号：DE-170
- 交付时间：2026-11-23 10:32 CST
- 承接来源：PM-476 实查纠错 + PM-477 拉起止血 + PM-478 本单

---

## 一、任务

修改 Windows 计划任务 `FusionTrader-RealtimePoll` 三项设置（时限/重启/补跑），不碰任何脚本源码、不写任何业务库。盘中写入未恢复的根因归 DS-DE-139 块 C，本单不重复排查。

---

## 二、三项逐项结论

### 项 1 · 取消 6 小时时限

| | 改前 | 改后 |
|---|---|---|
| `ExecutionTimeLimit` | `PT6H` | **`PT0S`**（无限制）|

**选型理由**：`PT0S`（零秒 = 无时限限制）优于 `PT23H`。理由：①该任务是 `--loop` 常驻轮询进程，设计上持续运行整个交易时段（09:25~15:05），任何固定时限都可能在未来因窗口调整而被截断；②`PT0S` 是 Windows 任务计划程序取消时限的标准做法，语义清晰（"永不终止"）；③`PT23H` 虽也能覆盖当天，但如遇节假日后首日延迟启动等边缘场景仍有截断风险。

### 项 2 · 加失败自动重启

| | 改前 | 改后 |
|---|---|---|
| `RestartCount` | `0` | **`3`** |
| `RestartInterval` | 空 | **`PT5M`** |

**生效依据**：Windows 任务计划程序官方语义——当任务因异常退出（非正常 exit 0）时，系统在`RestartInterval` 间隔后自动重新启动任务，最多重试 `RestartCount` 次。适用于脚本崩溃、进程被外部信号终止等场景。`MultipleInstances=IgnoreNew` 保留不动，确保重启时不叠出多个轮询进程。

### 项 3 · 开启漏跑补跑

| | 改前 | 改后 |
|---|---|---|
| `StartWhenAvailable` | `False` | **`True`** |

**效果**：若机器在 09:25 关机/休眠导致错过触发时间，系统将在机器恢复后尽快补跑该任务（而非跳过等到次日）。

### 不改项确认

| 设置项 | 改前 | 改后 | 状态 |
|---|---|---|---|
| 触发器 | 每天 09:25 | 每天 09:25 | ✅ 未改 |
| 动作命令行 | python.exe ... --loop | python.exe ... --loop | ✅ 未改 |
| `MultipleInstances` | `IgnoreNew` | `IgnoreNew` | ✅ 保留不动 |

---

## 三、边界自证

- 零写生产业务库（md5 `4c3164482ca10697ed6edaf883afd650` 锚点不变）✅
- 不碰 `scripts/rt_realtime_poll.py` 一行源码 ✅
- 不写任何业务库/实时库 ✅
- R7：改前已留 `before.xml` 备份（可回滚）✅
- R1 不造数 ✅ | N-5/B62-02 告警不上用户页面 ✅ | 免费源原则 ✅
- 不判 gate（0/23）、不触 OOS、不升 admission、不改 registry、DA-SYS-03/07 归守门人、不起子代理、不改索引主表 ✅
- 盘中写入未恢复的根因归 DS-DE-139 块 C，本单不重复排查 ✅

---

## 四、回滚方法

```powershell
# 从before.xml 恢复
Unregister-ScheduledTask -TaskName 'FusionTrader-RealtimePoll' -Confirm:$false
Register-ScheduledTask -TaskName 'FusionTrader-RealtimePoll' -Xml (Get-Content 'D:\文档\WorkBuddy\FusionTrader\data\dsde142\before.xml' | Out-String)
```

---

## 五、交付物

1. `data/dsde142/before.xml`（改前备份，可回滚）
2. `data/dsde142/after.xml`（改后快照）
3. `data/dsde142/before_settings.json`（改前设置实查）
4. `data/dsde142/after_settings.json`（改后设置实查）
5. `虚拟团队/流转/交付-DS-DE-142-RealtimePoll计划任务设置根治-数据工程.md`（本文件）
6. 台账 DE-170 追加回合

---

**依据**：派单-DS-DE-142、PM-476/477/478、Windows 任务计划程序官方文档、01-红线与约束.md R1/R7/N-5/B62-02。
