# 复核报告 · SL-QA-051 · 独立复核 SL-DE-121（iFinD 抽查机制制度化·追溯补派）（测试/质量真独立会话）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/数据工程自兼、非子代理、非代笔）
> **复核对象**：`交付-DS-DE-122-iFinD抽查机制制度化落地-数据工程.md`（台账 DE-146，正式编号经用户拍板更正为 **SL-DE-121**，mtime 2026-11-21 23:28:xx，原交付 23:11:17）+ `派单-SL-DE-121-iFinD抽查机制制度化落地-数据工程.md`（追溯补派，mtime 23:27）+ `data/dsde122/` 全量证据
> **任务性质**：追溯补派复核——原 DS-DE-122 成果已到账不重做，本复核验「编号更正合规性 + 已完成成果真实性」
> **取证隔离**：`data/slqa051/`（qa_verify.py + qa_evidence.json + ifind_live_20261122.json + task_xml.txt + task_info.json + baseline_md5.txt + baseline_mtime.txt；全程 mode=ro，未重跑原写入路径脚本——原脚本 L222/L322-336 会写 `data/dsde122/`，派单明令禁改，故 V3 复跑采取「取证独立复算 + 本地库重读 + 选样确定性复现 + iFinD live 抽验」四路，同 DS-QA-052 先例）
> **结论定级**：**PASS_WITH_CAVEAT**

---

## 一、R11 三机械校验（全过）

1. **mtime 正序**：脚本 mtime 11-21 23:04:27 → pyc 编译 23:03:26（源戳字段，早于 run 生成）→ run/audit 23:05:44 → 手动触发 error 23:10:46 → 原交付 23:11:17 → 追溯补派单 23:27 → 交付件 R7 注记追加 23:28 → 守门人粗评 11-22 02:10 → 本复核派单 09:1x → 本报告 > 全部前件 ✅
2. **首屏署名**：本文件首屏即「测试/质量真独立会话」✅
3. **证据可复跑**：`data/slqa051/qa_verify.py` 独立可跑（不写库、不改 dsde122 产物），本次运行判定 V1~V8+R11 全 true；`data/dsde122/` 全部产物 md5 复核前后逐位一致（`baseline_md5.txt` 与 `R11_self.被复核产物 md5 零改动` 双自证）✅

---

## 二、V1~V8 逐项定级

| # | 关注点 | 定级 | 关键实测（独立复跑/实查，不采信自述） |
|---|---|---|---|
| **V1 编号更正合规** | **PASS** | 追溯补派声明+成果已到账不重做在派单件明示；交付件末尾 R7 注记四要素齐（正式编号 SL-DE-121／不物理改名／工作成果不变／依据 PM-425）；脚本 `scripts/dsde122_monthly_spotcheck.py`、目录 `data/dsde122/`、计划任务 `FusionTrader-DSDE122-MonthlySpotcheck` 物理名全部沿用旧号未改（证据链连续性保全）；台账 DE-146 R7 注记、PM-425 撞号裁定、SL-221 追溯补派回合、SL-220 §六·一注记（§五正文「DS-DE-119」行原样保留=只增不改）四处落盘互洽 ✅ |
| **V2 脚本/凭证/计划任务真实性** | **PASS** | 计划任务 XML 实查（`task_xml.txt`）：State=Ready、CalendarTrigger DaysInterval=30、StartBoundary 2026-11-21T17:30+08:00、ExecutionTimeLimit=PT2H、StartWhenAvailable=true、SYSTEM 账户（S-1-5-18）、动作=项目解释器全路径+本脚本——与交付声明逐项吻合；`config/ifind_connector.json` 在位（url/headers/Authorization 结构实测，值未落日志）、`.gitignore` L9 保护在位、导出脚本 `dsde122_export_ifind_creds.py` 在位、三级凭证加载（config_file→env→FATAL exit 2）代码实存在位 ✅ |
| **V3 实跑取证真实性** | **PASS（附缺陷 C-1）** | 四路独立复算：①run 文件 12 条逐项 rel 公式独立复算 12/12 与留痕一致；②`share_capital.circulating_shares` mode=ro 重读 ≤as_of 最近时点 12/12 逐位一致；③选样复现——按 SL-DE-116 v2 同口径逻辑复跑（2728 池×流通市值升序三等分各档等距 4 只），12 只代码序与交付逐位一致、确定性可复现；④iFinD live 抽验——本会话 MCP 实查 3 只（sh.688237 超卓航科 89,962,169 股/49.85、sz.001400 江顺科技 32,214,000 股/60.6、sz.002881 美格智能 223,880,000 股/33.63）与交付值逐位一致（AUDIT 票与 2 只 COMPARED 票均覆盖）；pyc 源戳 23:03:26 ≤ run 生成 23:05:44 时间链独立成立。**缺陷**：run 汇总字段 `counts.COMPARED=0` 与逐条实际 11 自相矛盾（脚本 L297 硬编码 0 bug），详见 C-1 |
| **V4 NeoData 裁撤零引用** | **PASS** | 脚本 grep neodata 命中 5 行（L2/5/6/18/19）**全部位于模块 docstring 裁撤声明区**，无任何可执行调用行/url/凭证读取；`config/neodata_connector.json` 不被本脚本引用属实；旧任务 `FusionTrader-DSDE116-Sampler` 未裁撤已在交付件如实声明归 SL-DE-116 裁撤单范围（非本单越权）✅ |
| **V5 R7 注记准确性** | **PASS** | 注记位于「§七 依据」之后追加、正文 §一~§七 一字未动；交付件全文首次出现「SL-DE-121」即在注记区内（正文仍称 DS-DE-122，符合「不改交付件原文」拍板口径）；注记内容与台账 PM-425/SL-221/DE-146 注记、SL-220 §六·一四处交叉核对无矛盾 ✅ |
| **V6 R1 不造数** | **PASS** | 代码区无 random/numpy 导入、无 simulate 调用（仅 L318 合规声明字符串含该词）；NOT_RUN 三分支（本地缺/iFinD 缺/全批失败汇总）代码在位；阈值 `FLAG_THRESH = 0.001` 硬编码未放宽；本轮 NOT_RUN=0 与逐条实态一致（如实，非填充）✅ |
| **V7 PM-088 禁语** | **PASS** | 「双源交叉验证通过」全文出现 1 次且处于「未写『…』」否定声明语境；run 文件 compliance.phrasing 同为禁写声明；无任何互验通过表述 ✅ |
| **V8 零越权** | **PASS** | 脚本双保险 `mode=ro` + `PRAGMA query_only=ON`，SQL 语句仅 SELECT（`.update(` 全部为 dict 方法非 SQL）；交付边界声明齐（未判 gate 0/23、未触 OOS、未改 src/、未起子代理、未写复核报告）；生产库 mtime=11-22 00:24:40 归因并发单 DS-DE-125 回填链（PM-432/DE-151 已复核在案），非本单写入；admission 未触碰（交付明言「≠ DA-CMN-06 admission 变更」）✅ |

---

## 三、Caveat 三条（均不阻断，需后续处置）

1. **C-1（中等·脚本真实缺陷，建议另立小单修复）：run 汇总字段 `counts.COMPARED` 恒为 0**。脚本 L297 `counts = {"COMPARED": 0, "AUDIT": len(audits), "NOT_RUN": ...}` 把 COMPARED 硬编码为 0（应为 `sum(1 for x in results if x["status"]=="COMPARED")`），致本次留痕 `counts={COMPARED:0, AUDIT:1, NOT_RUN:0}` 与逐条 11 COMPARED 自相矛盾。逐条明细、rel、audit 留痕均真实无误（四路独立复算实证），**数据真实性不受影响**；但月度自动告警若有人/程序只读 counts 汇总，会把 11/12 正常误读为 0 比对——留痕机能的汇总字段实质失效。本复核不修脚本（边界），**建议守门人/PM 另立修复单**（一行改动+复跑一个交易日取证即可，修复后重取基线 run）。
2. **C-2（轻微·自述失实两处）**：①交付件 L81 自述手动触发「LastTaskResult=0」，实测 `Get-ScheduledTaskInfo` LastTaskResult=**1**（闸门 fail() 路径 `sys.exit(1)` 所致）——闸门功能真实有效（error_*.json 正确落盘、trace_id/mtime 23:10:46 与 LastRunTime 23:10:14 吻合），但退出码自述不准；②交付件 L44 自述 as-of 打点「本轮 20261121」，实测 run 仅 3/12 只带日期值、9 只为 null（iFinD 未返回日期列时打不到），覆盖率表述偏乐观。两处均不影响成果实质，修复单落地时一并勘误注记即可（R7 只增不改）。
3. **C-3（程序瑕疵·如实标注）：复核单-SL-QA-051 文件未落盘**。派单必读第 1 项所指 `复核单-SL-QA-051-….md` 在流转目录不存在（同批 SL-QA-049/050 复核单 mtime 02:11 在位；台账 SL-222 声明三份「已落盘」，实际缺本份）；守门人粗评件内复核对象路径亦写成不存在的 `交付-SL-DE-121-iFinD…` 文件名（实际交付件仍名 DS-DE-122）。本复核依据会话正文派单五要素（身份/路径/性质/必读/交付）执行，实质无损；建议守门人补落盘复核单或台账注记澄清。

**非阻断提示**：002881 美格智能本轮入样 rel=5.2e-05 COMPARED，与 SL-QA-050 结论自洽（登记流通口径两侧同型，17.97% 差异仅存在于 circulating_mv 自由流通反推路径）——抽查口径选对了可比字段。

---

## 四、边界自证

只出本报告 + `data/slqa051/` 取证七件套。未改索引主表；未改任何角色产出（被复核交付/派单/脚本/`data/dsde122/` 产物 md5+mtime 复核前后逐位一致，基线留存 `baseline_md5.txt`）；未重跑原写入路径脚本（避免污染取证目录）；未写库（全程 mode=ro + query_only）；未判 gate（0/23）；未触 OOS；未升 admission；未起子代理；未造数（R1）；未写「双源交叉验证通过」（PM-088）。**复核放行 ≠ 抽查机制实质达标（C-1 汇总字段失效待修）≠ R5 闭环 ≠ 口径分歧终裁（688237 AUDIT 转人工）≠ 升 admission**。

---

## 五、依据

`派单-SL-QA-051`（会话正文）；`交付-DS-DE-122-iFinD抽查机制制度化落地`（DE-146 + R7 注记）；`派单-SL-DE-121`（追溯补派）；`粗评-SL-DE-121-守门人`；台账 DE-146/PM-425/SL-221/SL-222；`裁定-SL-220` §五/§六·一 R7 注记；`裁定-SL-AR-021` Q2；`复核报告-SL-QA-048` L-1/L-2/L-4；`scripts/dsde122_monthly_spotcheck.py`（全文审读）；`data/dsde122/` run/audit/error 三份取证；`config/ifind_connector.json`；Windows 计划任务实查（Get-ScheduledTask/Export-ScheduledTask/Get-ScheduledTaskInfo）；生产库 mode=ro 重读（share_capital 12/12、universe_snapshot×daily_market_cap 选样复现）；本会话 iFinD MCP live 实查 3 票（留存 `data/slqa051/ifind_live_20261122.json`）；`01-红线与约束.md` R1/R5/R7/R11 + PM-088。

---

*测试/质量真独立会话 · SL-QA-051 · 2026-11-22 09:3x · SL-DE-121（原 DS-DE-122）iFinD 抽查机制制度化·追溯补派 R11 独立复核 · V1~V8 全 PASS · 结论 PASS_WITH_CAVEAT（C-1 counts 汇总硬编码缺陷建议另立修复单；C-2 自述失实两处；C-3 复核单缺件落盘）*
