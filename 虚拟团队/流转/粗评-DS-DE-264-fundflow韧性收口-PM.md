# 粗评：DS-DE-264 · fundflow 韧性收口

> **产出会话**：PM｜**性质**：PM 自查，**非独立复核**｜**回合**：PM-972

## 一、受理检查（③）

交付件 mtime 17:52 > 派单 16:30 ✅｜首行 `# 交付：DS-DE-264` ✅｜三必答齐（§四）✅｜DE 独立会话 ✅｜取证 33 文件 ~3.17MB 全非零（wc -c 复点）✅

## 二、粗评六字段（④，PM 独立实测）

| # | 项 | PM 实测 | 结论 |
|---|---|---|---|
| 1 | E1 动态缺口清单 | `backfill_watch.sh:33-46` 实读：trade_calendar MINUS 库内动态生成 ✅（原「两日硬编码」问题已修） | ✅ |
| 2 | E3 source 标记+东财零改动 | 只读查库：12-04=**5,220 行全 source='ths'**；11-23~27 东财五行行数与派单前基线一致 | ✅ |
| 3 | E4 切源链实测 | 日志实证 eastmoney FAIL(52)→sina FAIL→ths SUCCESS；候选序东财首位=R7「解封后自然高频候选」，探测决定实际源，**符合 R7 动态选源口径** | ✅ |
| 4 | E5 封禁指纹熔断 | 代码实读：RemoteDisconnected/ConnectionReset+push2 host→circuit_break 跳过重试；429/超时才退避【照搬 AkShare 口径落地】 | ✅ |
| 5 | E6 systemd 配置 | unit 文件实读：RestartPreventExitStatus=3 / RestartSec=1800 / StartLimit 在 [Unit] 段（作者注记证明知段位陷阱）/ ExecStopPost 告警分支——**文件正确，部署待 sudo** | ✅（实测挂 PM/用户） |
| 6 | E7 告警 | notify-send 退出码 0 实录（DS-DE-260 通道） | ✅ |
| 7 | R1~R4 反例 | 四条均有取证 JSON 在案，抽点 R3（RestartPreventExitStatus=3 实读）吻合 | ✅ |

## 三、CAVEAT 判定（2 项）

- **C-1 E2 新浪对拍 NOT_RUN——登记但附关键更正线索**：DE 用 `CN_Bill.getBillList` 本地空响应；**PM 16:20 实测 `MoneyFlow.ssl_qsfx_lscjfb`（单票按日历史）返回 opendate/netamount 有值**（台账 PM-970 §一在案）——**端点选错，非新浪无数据**。影响：11-30~12-03 四日历史缺口不必死等东财解封，可走该端点逐票回补（5,220 票×4 日≈20,880 请求，1.5s/票≈8.7h 长窗口，契合 #505 原「S6 独立长窗口」设计）。→ 转 R11 独立验证 + 用户决策。
- **C-2 同花顺排行型源限制**：仅净额有值、档位 NULL（派单允许「如实 NULL」）；历史回补能力=零（仅最新交易日）。登记。

## 四、结论：**PASS_WITH_CAVEAT**

核心 E1/E3~E8+R1~R4 全过；E2 如实登记（附端点更正线索）。**#505 收口条件未齐**（四日缺口在、unit 未部署）——本单可交，#505 保持执行中至缺口清零+unit 部署。

## 五、后续

派 R11 **DS-QA-197**（写库+代码实质改动必派）；PM/用户动作两项：①sudo 部署 unit（sudo_commands.md）②四日缺口路线拍板（新浪端点修正回补 vs 等东财解封）。

*PM · 2026-12-04 · PM-972 · DS-DE-264 粗评 PASS_WITH_CAVEAT（自查非独立复核）*
