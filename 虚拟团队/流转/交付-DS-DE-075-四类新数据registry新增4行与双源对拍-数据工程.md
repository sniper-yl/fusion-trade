# 交付：DS-DE-075 · 四类新数据 registry 新增 8 行 + as-of 解析 + 策略线双源对拍（数据工程）

> **单号**：DS-DE-075（系统线数据工程段，前最大 DS-DE-074）
> **索引**：#216
> **台账回合**：DE-080（数据工程段，前最大 DE-079，独立递增；派单回合 PM-288）
> **承接角色**：数据工程
> **交付时间**：2026-11-18 10:5x
> **触发**：用户 2026-11-18 09:45 指令「给数据工程派发任务单」+「策略线 pending 需跟进、推动守门人执行」；三方签字已齐（PM-283 / SL-115 / 架构签字件 01:11）。
> **📌 提示词见派单会话正文（本件为执行交付，提示词未落盘）**
> **状态**：✅ **已交付·待 PM 粗评 + 附随独立复核**（本单有写库动作，按 R11 必须独立复核；复核报告未到账不结案）

---

## 一、执行摘要（核心结论）

**`data_source_registry` 新增 8 行**（DATA-050~053 四类 × 每类 2 行＝exhibit+validation，`DA-CMN-14~17`，`vendor=derived` 加工型 A 类），走 DS-DE-008 六步（写前备份 + 写后指纹新锚点）。**as-of 四类已解析**（050=pubDate / 051=pub_date / 052=exec_date / 053=board_date 缺失取公告日）。**双源对拍**：股东人数（东财 vs 巨潮）一致率 **100.0%**、限售解禁（东财 vs 新浪，解禁日聚合+单位对齐后）一致率 **97.37%**，**差异率 0% / 2.63% 均 ≤5%**；**业绩预告、回购明细第二数值源未检索到**（同花顺/新浪/巨潮均无数值接口，PM-083 检索证据链）→ 维持单源 pending。

| 派单任务 | 结果 | 证据 |
|---|---|---|
| ① registry 新增 8 行 | ✅ 19→**27 行**；编号 DA-CMN-14~17（13 预留分钟线库未占用）；每类 2 行（exhibit+validation）；vendor=derived；admission 用 quality_status 表达 | 生产库 `data_source_registry` 27 行、副本试插 27 行 |
| ② as-of 解析 | ✅ 050=pubDate / 051=pub_date / 052=exec_date / 053=board_date（缺失取公告日） | 各源字段实测（详见 §2.2） |
| ③ 双源对拍 | ✅ 股东户数 100.0% / 限售解禁 97.37%（差异率 0% / 2.63% ≤5%）；业绩预告/回购单源（检索证据链） | `data/de075/verify_dual_source.json` |
| ④ 写前备份 + 写后指纹 + 新锚点 | ✅ 备份 `data/backup_fusiontrader_de075_20261118_103723.db`（3.77GB）；指纹 `data/de075/fingerprint_after_de075.json`（33 表，registry 27 行） | §2.4 |
| ⑤ SL-009 组 4 回写 + R7 合规 | ✅ 行下追加注记（四行正文未改）；R7 追加写 | `SL-009` 106-109 行后注记 |
| ⑥ 零越界自证 | ✅ 未判 gate/admission、未改 DDL/因子/阈值、未动 DA-CMN-13/A族DATA-048、未代写复核报告 | §四 |

---

## 二、逐任务明细

### 2.1 任务①：registry 新增 8 行

- **写入对象**：生产库 `data/fusiontrader.db` 表 `data_source_registry`（`name TEXT PRIMARY KEY, kind, cover_start, cover_end, frequency, quality_status, notes`）；写前 19 行。
- **编号映射**（架构签字件 §一 1.2）：DATA-050=`DA-CMN-14` / DATA-051=`DA-CMN-15` / DATA-052=`DA-CMN-16` / DATA-053=`DA-CMN-17`。**`DA-CMN-13` 预留分钟线库，未占用**（架构签字件 §〇 编号更正）。
- **分层登记**（level_tag 单值原则 R5）：每类 2 行——
  - **系统线展示行**：`DA-CMN-XX-exhibit`，`quality_status=admission: system_only`（展示层已归类，单源/双源如实标）；
  - **策略线验证行**：`DA-CMN-XX-validation`，`quality_status=admission: pending`（双源对拍达标前/复签前维持）。
- **来源标记**：8 行均 `kind=derived`（vendor=derived 加工型 A 类）；notes 如实标单源/双源 + **禁写「双源交叉验证通过」**（PM-088）；全字段禁「交易所下发」虚假主张（登记单 §⑧）。
- **覆盖区间**（实测）：业绩预告 2007-10-30~2026-11-18（公告日期）/ 股东户数 2013-02-21~2026-11-10（统计截止日）/ 限售解禁 2010-02-01~2028-10-11（解禁时间，含未来排期）/ 回购 2006-03-02~2026-11-18（公告日期）。
- **写库**：副本验证（19→27 行、唯一键同名拦截 OK）→ 生产库事务内 INSERT 8 行提交 → 写后 27 行。

### 2.2 任务②：as-of 解析（证据）

| 类 | DATA# | as-of 口径 | 实测字段（源） | 证据 |
|---|---|---|---|---|
| 业绩预告 | 050 | pubDate | `stock_yjyg_em`「公告日期」（20081231 期 918 行 / 20241231 期 7448 行） | 字段实测 |
| 股东人数 | 051 | pub_date | `stock_zh_a_gdhs_detail_em`「股东户数公告日期」（如 600000 2024-04-30/08-20/10-31） | 字段实测 |
| 限售解禁 | 052 | exec_date | `stock_restricted_release_queue_em`「解禁时间」/ 新浪「解禁日期」 | 字段实测 |
| 回购明细 | 053 | board_date（缺失取公告日） | `stock_repurchase_em`「最新公告日期」（源无决议日字段，取公告日，L23 无前视） | 字段实测 |

- 系统线展示按**最新值**、不涉历史回填（L23 无前视）；策略线用**历史逐期** as-of。

### 2.3 任务③：策略线双源对拍

**数据源可用性全量盘点**（akshare 1.18.97，`dir(ak)` + docstring 逐接口核实）：

| 类 | 东财 | 同花顺 | 新浪 | 巨潮 |
|---|---|---|---|---|
| 业绩预告 | ✅ `stock_yjyg_em` | ❌ `stock_yjgg_ths` 不存在 | ❌ 无接口 | ❌ 公告检索仅元数据（标题/时间/链接），无数值 |
| 股东人数 | ✅ `stock_zh_a_gdhs_detail_em` | ❌ `stock_gdfx_ths` 不存在 | ❌ 无接口 | ✅ `stock_hold_num_cninfo`（数值，20170331 起） |
| 限售解禁 | ✅ `stock_restricted_release_queue_em` | ❌ `stock_xjjj_ths` 不存在 | ✅ `stock_restricted_release_queue_sina` | ❌ 公告仅元数据 |
| 回购明细 | ✅ `stock_repurchase_em` | ❌ `stock_buyback_ths` 不存在 | ❌ 无接口 | ❌ 公告仅元数据 |

**对拍结果**（`data/de075/verify_dual_source.json`，只登记实测一致率，禁写「双源交叉验证通过」）：

| 类 | 双源 | 样本 | 一致率 | 差异率 | ≤5% |
|---|---|---|---|---|---|
| 股东人数 | 东财 `stock_zh_a_gdhs_detail_em` vs 巨潮 `stock_hold_num_cninfo` | 20 票 × 3 期（2024Q1-Q3，60 匹配对） | **100.0%**（户数精确一致） | **0%** | ✅ |
| 限售解禁 | 东财 `stock_restricted_release_queue_em` vs 新浪 `stock_restricted_release_queue_sina` | 20 票（76 解禁日对） | **97.37%**（解禁日聚合+单位对齐） | **2.63%** | ✅ |

- **股东户数对拍口径说明**：户数精确一致（60/60）；户均持股数量 1% 容差一致率 95.0%（中位差 0.001%）。**A+H/B 股口径差已知**（中国平安/招商银行/中芯国际/京东方 户数差 0.4%~4.7%，因境外股本口径）——数据用途=沪深小盘股（无 H/B 股），样本用纯 A 股 20 票，A+H/B 差异不作剔除掩盖、如实登记。
- **限售解禁对拍口径说明**：①单位对齐（东财=股 / 新浪=万股 ×10000）；②按解禁日聚合（新浪按上市批次拆多行，东财按解禁日聚合——如 601012 2018-12-03 新浪 152.60+384.48=537.08 万股=东财 537.0785 万股；2018-01-08 新浪 69.00+234.31+625.32=928.63 万股=东财 928.634 万股）；③残余差异为「计划 vs 实际解禁」业务口径（股权激励批次），中位差 0.0%。
- **业绩预告 / 回购明细第二数值源未检索到**（PM-083 检索证据链）：
  1. 同花顺：`stock_yjgg_ths`/`stock_buyback_ths` 不存在；替代接口 `stock_profit_forecast_ths`（机构盈利预测，非业绩预告）/`stock_shareholder_change_ths`（股东增减持，非户数）/`stock_xgsr_ths`（新股上市，非解禁）均**非目标数据**；
  2. 新浪：无业绩预告/回购接口（限售解禁有 `queue_sina`）；
  3. 巨潮：`stock_zh_a_disclosure_report_cninfo` 公告检索仅返回**公告元数据**（代码/简称/标题/时间/链接），无数值；巨潮 webapi 专题统计候选 code（`p_stock2301xx`/`p_stock2302`/`p_stock2216/17`）均 404 或无 records；
  4. **结论**：业绩预告/回购为「成熟领域、免费 akshare 生态仅东财 1 家数值接口」——**维持单源，策略线 validation 行 `admission: pending`（宁缺毋滥，不凑）**。
- **准入复签权归守门人**（另单 PM-FIX-011，按准入 8 问）：本单仅提供证据，**不代签**。股东户数/限售解禁对拍达标仅登记实测一致率，validation 行维持 `admission: pending` 待守门人复签。

### 2.4 任务④：写库六步（DS-DE-008）

| 步 | 动作 | 结果 |
|---|---|---|
| 1 写前完整备份 | 在线 backup API → `data/backup_fusiontrader_de075_20261118_103723.db` | ✅ 3.77GB，19.0s，registry=19 行可读 |
| 2 副本验证 | 备份副本事务内 INSERT 8 行 → 27 行；唯一键同名拦截 OK | ✅ |
| 3 ETL 入口写入 | 生产库事务内 INSERT 8 行提交 → registry 27 行 | ✅ |
| 4 写后指纹新锚点 | `data/de075/fingerprint_after_de075.json`（33 表；registry 27 行 md5=eb9998691460ffa18b9c7b0fd1fa6210） | ✅ 基准时点 2026-11-18 10:3x |
| 5 内部一致性抽查 | 8 新行 kind=derived / quality_status 正确（exhibit=system_only、validation=pending）/ as-of 到位 / 无虚假双源主张（排除禁令语境） | ✅ |
| 6 SL-009 回写 | 组 4 状态行下追加注记（R7 追加写，四行正文未改） | ✅ |

**新锚点声明**（AR-002）：当前唯一指纹锚点＝`data/de075/fingerprint_after_de075.json`（2026-11-18 10:3x 重取），引用须带基准时点；后续任何入库/写库后重取、本声明自动失效。写前基线见 `data/de075/fingerprint_before_de075.json`（备份实测）。

---

## 三、验收六项自检

| # | 验收项 | 结果 | 依据 |
|---|---|---|---|
| 1 | registry 新增行数与编号映射 | ✅ 新增 8 行（每类 2 行 exhibit+validation）；DA-CMN-14~17（13 未占用） | 生产库 27 行 |
| 2 | as-of 解析证据 | ✅ 050=pubDate/051=pub_date/052=exec_date/053=board_date（缺失取公告日）；展示层最新值 | §2.2 |
| 3 | 双源对拍证据 | ✅ 股东户数 100.0%（0%）/ 限售解禁 97.37%（2.63%），均 20 票×3 期、≤5%；业绩预告/回购单源（检索证据链）；verify_dual_source.json 只登记实测一致率 | §2.3 |
| 4 | 写前备份 + 写后指纹 + 新锚点 | ✅ 备份 3.77GB + 指纹 33 表 + 新锚点声明 | §2.4 |
| 5 | SL-009 组 4 回写 + R7 合规 | ✅ 行下追加注记、原文未改 | SL-009 106-109 行后注记 |
| 6 | 零越界自证 | ✅ 见 §四 | §四 |

---

## 四、零越界自证

- **未判 gate / 未授权策略线 admission**：本单只做登记 + 对拍取证 + 写库，策略线 admission 复签权归守门人（另单 PM-FIX-011），validation 行维持 `admission: pending`。
- **未改 DDL / 因子 / 判据 / 阈值 / 权重**：`data_source_registry` 结构未动；零因子改动。
- **未占用 DA-CMN-13**（分钟线库预留）：四类用 14~17。
- **未动 A 族 DATA-048**（退市票股本，11-15 已入库）：`daily_market_cap`/`share_capital` 本次零改动（写后指纹行数与既有基线一致：daily_market_cap 14,155,022 / share_capital 205,774）。
- **未创建/修改任何 `复核报告-*.md`**（R11）：本单零复核报告产出；附随独立复核归测试/质量（PM 另派）。
- **零写库外文件污染**：写库对象仅 `data_source_registry`；其余 32 表行数与写前一致（指纹对比）。

---

## 五、依据链

用户 2026-11-18 09:45 指令；`PM-288`（派单）；`派单-DS-DE-075-四类新数据registry新增4行与双源对拍-数据工程.md`（#216）；`架构签字-DATA050-053四类新数据系统线架构栏-架构.md`（§一编号 14~17 / §二 level_tag 分层 / §3.3 对拍 / §四回写）；`PM-283`（系统线有条件）；`SL-115`（策略线）；4 份登记单 `登记单-DS-{业绩预告,股东人数,限售解禁,回购明细}-新增数据DATA-050~053-守门人.md`；`PM-FIX-010`（改号 R7）；`PM-088`（双源按线分层、单源≠已验证、禁写双源验证）；`PM-083`（找不到源禁令）；`DS-DE-008` 六步；`01-红线与约束.md` R1/R5/R7/R11；`scripts/de075_dual_source_check.py`；`data/de075/verify_dual_source.json`、`fingerprint_after_de075.json`、`fingerprint_before_de075.json`、`de075_holdnum_samples.json`、`de075_restrict_samples.json`；`data/backup_fusiontrader_de075_20261118_103723.db`；`SL-009` §6.2/§6.3/§6.6；`流转/台账回合编号规则.md`（唯一权威）。

---

## 六、跟踪 / 遗留

1. **策略线 admission 复签**：股东户数（差异率 0%）、限售解禁（差异率 2.63%）双源对拍达标，提供证据 `verify_dual_source.json`；**准入复签权归守门人**（按准入 8 问，另单 PM-FIX-011）——本单不代签，待守门人复签后更新 `DA-CMN-15-validation`/`DA-CMN-16-validation` 的 quality_status。
2. **业绩预告 / 回购明细单源**：第二数值源未检索到（检索证据链 §2.3），`DA-CMN-14-validation`/`DA-CMN-17-validation` 维持 `admission: pending`；若日后获付费源（同花顺 iFind / Tushare 权限）或自建采集，可另立单补双源（PM-083 保留自补通道）。
3. **本单有写库动作 → 附随独立复核**：按 R11，PM 粗评后派测试/质量独立复核（复核报告未到账不结案）。
