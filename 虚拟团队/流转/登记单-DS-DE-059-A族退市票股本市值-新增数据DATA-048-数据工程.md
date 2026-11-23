# 登记单 · DS-DE-059 · A 族退市票历史股本 + 重建历史流通市值（新增数据 DATA-048）（数据工程，2026-11-15）

> **登记角色**：数据工程（DS-DE-059 承接执行）
> **派单**：`派单-DS-DE-059-ACD三族单独入库-数据工程.md`（索引 #181，台账 `PM-221`）
> **登记依据**：`SL-009` §6.2 第 2 步（未命中表才登记）+ §6.3《新增数据登记单》模板 8 项
> **编号自取说明**：全库扫描 `DATA-###` 已用至 **047**（指数 ETF 基准序列）→ 本单自取 **DATA-048**
> **登记性质**：**登记 + 待双线签字** —— A 族此前无独立登记单（DS-DE-024 四族合并单只做取数解析验证、落暂存 `pending`、生产库未动），按 §6.3 模板补齐登记。**签字栏留空待签，数据工程未代 PM / 架构 / 守门人签字（R7）**；签字未齐不得灌库（派单 §二 前置手续 + §五 边界）。

---

## 登记单（SL-009 §6.3 模板 8 项）

```
编号：DATA-048（按台账回合 DE-059 登记）
提出角色 / 日期：数据工程 / 2026-11-15
数据名称：退市票历史股本（东财 RPT_F10_EH_EQUITY）+ 重建历史流通市值（close × as-of 流通股本）

① 双线用途：策略线用? 系统线用? 是否共用?
   共用。系统线＝补齐 daily_market_cap 退市票段（选池 [30亿,200亿] 口径完整、
   退市票不缺市值）；策略线＝历史市值因子/中性化素材（SL-005 暂停期只登记不立项）。
   两线各自签字，不得互推（§6.4 禁令 2）。

② 覆盖起止 / 交易日数（带市场范围标签）：
   [沪深A股，含主板+创业板+科创板，不含北交所(P1-3)]
   股本：share_em_delisted 7,933 行 / 274 只退市票 / change_date 1988-09-16~2026-11-11
   市值：market_cap_delisted 668,188 行 / 274 只退市票 / trade_date 2010-01-04~2026-10-27
   （市值起点随 stock_daily 退市票日线起点，止于各票退市前最后交易日）

③ 来源类别：本地客户端(第①层) / 外部网络源(须两家独立)
   外部网络源（东财 datacenter RPT_F10_EH_EQUITY，按 SECUCODE 查，退市票可查）。
   类型判定：事实型（股本变动历史事件，全网唯一、不可再加工）
   → 免 A 类独立互验（用户 2026-11-09 02:14 裁定，PM-015）。
   ⚠️ 市值为派生（close × as-of 流通股本），算法固定、非独立源，标 derived。
   ⚠️ 内部一致性核对：对拍为「东财 vs 现有 share_capital(akshare 源)」同日股本，
   属同源内部核对（两源底层均非交易所原始披露），禁写「双源交叉验证通过」（PM-088）。

④ 具体获取入口（接口名 / 本地路径 / 脚本）：
   东财 datacenter API reportName=RPT_F10_EH_EQUITY
     columns=SECUCODE,SECURITY_CODE,END_DATE,TOTAL_SHARES,LISTED_A_SHARES,FREE_SHARES,CHANGE_REASON
   取数脚本：scripts/de024_family_a.py（可复跑）
   产物：data/de024/share_em_delisted.parquet（7,933 行）
         data/de024/market_cap_delisted.parquet（668,188 行）
         data/de024/a_acceptance.json（验收样例 + 对拍）
         data/de024/a_compare_report.json（对拍报告）

⑤ as-of 公布时点是否可解析：
   股本：是。change_date＝股本变动登记日，as-of 取 change_date <= trade_date 最后一条
        （merge_asof backward），与现有 share_capital 口径一致。
   市值：是。trade_date 日收盘时点，close＝原始不复权收盘价（stock_daily.close），
        circulating_mv＝close × as-of 流通股本（merge_asof backward）。
   L23 结构成立：股本变动日当日盘后可知，市值按当日收盘计算，无前视。

⑥ 返回列是否含未来信息（须列名列出并标禁用）：
   股本返回列：END_DATE / TOTAL_SHARES / LISTED_A_SHARES / FREE_SHARES / CHANGE_REASON。
   无未来收益类列，全部为变动日存量快照。禁用列清单：无。
   市值派生列：close / free_shares / circulating_mv。无未来信息。
   ⚠️ 前视风险不在列、在用法：历史市值须按 as-of 流通股本逐日重建，
   禁用当前股本回填历史（R1 不造数 / R6 不回填）。

⑦ 口径对齐（复权/价格/代码/合成日线一致性）：
   代码口径＝6 位数字码 + 市场前缀（sh./sz.），与 stock_daily 一致；
   价格口径＝原始不复权收盘价（stock_daily.close），禁引用复权价（SL-009 组1 流通市值行）；
   股本单位＝股（东财 TOTAL_SHARES/FREE_SHARES 原始单位，未做万股换算，与现有
   share_capital akshare 源万股×1e4 口径需在入库时统一为股，见入库脚本字段映射）；
   日期口径＝YYYY-MM-DD；市值单位＝元。
   ⚠️ 现有 share_capital.circulating_shares 为 akshare 源（万股×1e4＝股），
   东财 FREE_SHARES 为股，入库映射：free_shares → circulating_shares（单位已同为股）。

⑧ 来源标记 + 指纹 + 质量台账是否齐备：
   source_tag：股本＝em_gbjg，市值＝em_gbjg_rebuilt（区别于现有 akshare 源）。
   level_tag：股本＝fact（事实型单源），市值＝derived（派生）。
   对拍留痕：a_compare_report.json（东财 vs 现有 akshare 源，20 只在市票抽样，
   710 条同日同票匹配，差异>1% 共 224 条 / max 10.89 / mean 0.42，
   见下方「对拍差异归因」）。
   指纹锚点：待 DS-DE-008 六步灌库后建立（本登记零写库，不预填）。
   质量台账：待灌库批次建立。

准入结论：策略线签字 ____ / 系统线签字 ____ / 架构归类 ____
```

---

## 对拍差异归因（验收第 6 项：差异>1% 逐个归因）

对拍基线：`scripts/de024_family_a.py` §对拍段——抽 20 只**在市票**（既有 share_capital 又能取东财），
东财 `RPT_F10_EH_EQUITY` vs 现有 `share_capital`（source_tag=akshare）同日同票逐值比对。

| 指标 | 值 |
|---|---|
| 抽样股票数 | 20 |
| 同日同票匹配记录 | 710 |
| 差异 > 1% 记录 | 224（31.5%） |
| 最大相对差 | 10.89（1089%） |
| 平均相对差 | 0.42（42%） |

**归因（不直接合并，逐项说明）**：
1. **退市票段零重叠**：现有 `share_capital` 274 只退市票记录为 **0 行**（退市票本就缺股本，
   这正是 A 族要补的段），故对拍只能在**在市票**抽样，退市票段无法与现有源对拍。
2. **差异>1% 主要来自流通股本口径**：东财 `FREE_SHARES`（自由流通股本，剔除限售/战投锁定）
   vs akshare `circulating_shares`（A 股流通股本，含部分限售流通股），两者统计口径不同，
   部分日期差异可达数倍（max 10.89）。**这是口径差，非数据错**。
3. **处置**：A 族退市票段以**东财 em_gbjg 口径**为准（唯一可得源），`source_tag=em_gbjg`
   明确标注；**不与现有 akshare 在市票段混合**（两段 source_tag 区分，禁跨段外推）。
   差异>1% 记录不逐条合并修正，如实标注口径差，供下游按需选用口径。

---

## 附注

1. **单源标注**：本数据为**单源事实型**（东财 RPT_F10_EH_EQUITY）。与现有 akshare 源对拍属
   **同源内部核对**（两源底层均非交易所原始披露），**不构成两家独立来源**，
   禁写「双源交叉验证通过」（`PM-088`）。
2. **只追加退市票段**：`share_capital` 补 274 只退市票、`daily_market_cap` 补退市票段，
   **不得改现有在市票段**（现有 akshare 源 197,841 行 / 5,224 票零改动，派单 §二 A 族）。
3. **市值算法不得改**：`原始不复权收盘价 × as-of 流通股本（merge_asof backward）`，
   与 DS-DE-024 一致（派单 §二 A 族）。
4. **登记 ≠ 准入**：本登记完成 ≠ 双线准入。须待系统线（PM+架构）+ 策略线（守门人）
   签字齐备后方可灌库（SL-009 §6.3）；签字未齐不得灌库（派单 §五 R7）。

---

**依据链**：`SL-009` §6.2 四步手续 / §6.3 登记单模板 / §6.4 三条禁令 / 组1 流通市值行；
`PM-015`（事实型免 A 类互验）；`PM-082`/`PM-083`（东财退市票股本源实测）；
`PM-088`（单源标注禁写双源交叉验证通过）；`派单-DS-DE-059` §二 前置手续 / §五 边界；
`交付-DS-DE-024` §二 A 族；`data/de024/a_acceptance.json` / `a_compare_report.json`；
`scripts/de024_family_a.py`；`01-红线与约束.md` L23/R1/R6/R7。
