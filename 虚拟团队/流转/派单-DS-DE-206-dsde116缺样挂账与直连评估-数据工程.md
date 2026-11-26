# 派单：DS-DE-206 · dsde116 缺样挂账 + 数据源直连评估（MCP 断链 B+C 落地）

> **单号**：DS-DE-206　**索引**：#430　**台账回合**：PM-589
> **派发角色**：PM　**承接角色**：**数据工程**
> **任务性质**：台账挂账 + 技术评估（不实施改造）（协调线 PM 结案）
> **立单时间**：2026-11-26　**优先级**：P1 · 开盘首日实锤（PM-588）
>
> **背景**：2026-11-26 开盘巡检实锤——dsde116 的 neodata MCP 网关三条 fallback 全断（systemd 无 `CODEBUDDY_MCP_CONFIG` / 11583 代理在 Windows / `config/*_connector.json` 未迁移）。09:30 首触发准时但采不到数（无今日样本），13:00 轮同样。用户拍板 **B+C**：今日缺样如实挂账 + 数据源直连根治评估。

---

## §一 任务 A（B 项）：11-26 缺样日挂质量台账

1. `quality_ledger`（列：id/ts/code/trade_date/issue_type/detail/resolved/level_tag）写入缺样记录：
   - `issue_type='sampler_mcp_gateway_missing'`，`trade_date='2026-11-26'`，`code` 用采样池票（603235 等 3 只）或池级单条（数据工程定，detail 说清口径）
   - detail 含：`rounds=09:30/13:00 both empty; cause=neodata gateway undiscoverable on Ubuntu (env/port/config 3 fallbacks all dead, PM-588 evidence)`
   - `resolved=0`（根治单落地后回销）
2. **写入时机：今日盘后 15:05 之后**（避开盘中）、20:00 dsde155 之前；单条 INSERT + busy_timeout
3. **DS-DE-205 §四卫生项照做**：若做库写，先 `wal_checkpoint(TRUNCATE)` 再取 sha 指纹留痕
4. 13:00 轮跑完后核验仍无样本（补一条证据即可，别提前挂）

## §二 任务 B（C 项）：dsde116 数据源直连评估（只评估不实施）

**目标**：摆脱 MCP 通道依赖，给出可拍板的切换方案。对照现 sampler 输出字段逐项映射候选源：

1. **候选源清单**（akshare 已锁 1.20.45，注意该版接口名与新版不同、`stock_individual_fund_flow` 已消失的教训）：
   - akshare 实时行情（如 `stock_zh_a_spot_em`，1.20.45 实测名 + 字段/频率/体积实测）
   - 东财 push2 裸接口（requests 直连，项目已有先例）
   - pytdx 实时五档（rt_realtime_poll 已在用——**评估 sampler 能否复用同通道**，最省事）
2. **对照现 neodata 字段**：`market_status`/价量字段/批次时间戳的等价物与缺口（`market_status` 打点滞后教训 DS-DE-149 要在新源下重估）
3. **限频与稳定性**：各候选源实测（开盘时段抽测 3-5 次，记录延迟/成功率）
4. **结论**：推荐一源 + 切换工作量估计 + 风险表，交 PM→用户拍板后另立实施单
5. `dsde122`（12-01 月检）同依赖，在评估内一并给处置（换源或改期）

## §三 硬边界

- ❌ 本单**不实施任何代码切换**（评估归评估，实施另立单）
- ❌ 不动 Windows 侧、不搭临时 MCP 通道（选项 A 已被否决）
- ❌ 不改 4 只科创50 NULL 状态、不碰 dsde205 对拍链
- ❌ 不判 gate、不触 OOS、不起子代理；库写仅 §一 quality_ledger 一处

## §四 交付物

| # | 文件 | 内容 |
|---|---|---|
| 1 | `data/dsde206/ledger_record.json` | 挂账前后查询 + ledger id + fp_diff（行级）|
| 2 | `data/dsde206/source_eval_report.md` | 候选源字段映射/实测/推荐结论 |
| 3 | `虚拟团队/流转/交付-DS-DE-206-dsde116缺样挂账与直连评估-数据工程.md` | 交付报告 |

交付后 PM 亲验（查 ledger 行存在 + 抽测候选源一次复跑）→ 纯文档+1 行台账，**免 R11**（不涉及业务代码/批量数据），向用户说明即可。

---

*PM 派单 · 2026-11-26 · DS-DE-206*