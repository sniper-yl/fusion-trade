# 复核单 · DS-DE-036 附随独立复核（测试/质量）

> **承接角色**：测试/质量（独立会话角色，`01-红线与约束.md` L115/L118——**独立产出、PM/开发/守门人/数据工程不得代写**）
> **发单**：PM（`PM-162`；触发＝用户 2026-11-13 16:1x「DS-DE-036 两融接入：已交付结案，请进行粗评」）
> **性质**：**附随独立复核**，**不占 `QA-0XX` 号**（附随已编号 DS 单的复核不占 QA 号，见 `PM-099`/`QA-004` 先例）
> **复核对象**：`DS-DE-036`（两融个股每日明细正式接入，索引 #146，台账 `DE-043`）
> **交付件**：`交付-DS-DE-036-两融个股每日明细正式接入-数据工程.md`（mtime 16:03）
> **派单件**：`派单-DS-DE-036-两融个股每日明细正式接入SL009双线准入-数据工程.md`（mtime 13:51）
> **边界**：只读；不改交付、不改码、不写库、不 ALTER、不判 gate、不判策略线准入、不恢复策略线

## 〇、PM 粗评前置结论（供复核参照，**不代替复核判定**）

PM 本回合已独立 `mode=ro` 实测，A1~A7、A9~A12 全部复现吻合（详见 §四）。**唯一不成立的是 A8**：

- 派单 A8 判据＝「SL-009 登记确认已走，不含准入判断」，交付自查打 ✅；
- 物理事实：`SL-009` 总表（`底座-双线数据需求总表与接入手续-守门人.md`）mtime **仍为 2026-11-11 10:35**，全文 grep 无 `sys_margin_stock_daily_hist` / `margin_rzrq_detail_em`；无 `登记单-DS-DE-036-*` 文件；`DATA-0XX` 编号未分配（交付 §六自认「编号待 SL-009 登记时由守门人分配，本单不自行占用」「`quality_status` 现为 `declared_unverified`，待守门人登记后更新」）；
- `sys_margin_stock_daily_hist` 全库仅出现在 3 处：台账、交付件、派单件——**从未进入 SL-009 总表**。

→ **A8 实测不成立**，交付自查的 ✅ 属自述过宽。按 `PM-FIX-008` 先例，登记手续（填《新增数据登记单》+ 回写 `SL-009` 总表）由**守门人**执行，数据工程不自填——故本项**不判数据工程越权**，但**整单不满足结案条件**。

## 一、复核依据

- `01-红线与约束.md`：**R1（禁造数/前向填充）**、**R5（禁口径漂移）**、**R7（禁删数据、禁以自述代替实测）**、**R11（禁越权代写、mtime 时序）**——逐条打勾。
- 约束 C1~C8 逐条核对（重点 C2 库分离、C7 标注三态）。
- 口径基准：`SL-009`（双线数据手续唯一权威）、`SL-010`（四件套：同底层 + as_of 切片 + 标记 + 校验）、`PM-088`（策略线单源标注、禁写「双源交叉验证通过」）、`P1-3`（北交所不纳入）、`DS-DE-008`（写库六步）。
- 基线锚点：`data/fingerprint_before_de036.json`（15:45）、`data/fingerprint_after_de036.json`（15:46，db md5 `0ec0ff18…1843`）、`data/de036/fingerprint_diff_de036.json`。

## 二、复核任务（逐项，独立重跑，**不采信交付自述**）

| # | 复核点 | 判据 | 独立重跑方法 |
|---|---|---|---|
| **B1** | hist 表存在 + 列结构 | `sys_margin_stock_daily_hist` 存在，**13 列**，含 `name` / 三标注 / `ingest_ts`，PK `(trade_date, code)` | `PRAGMA table_info(sys_margin_stock_daily_hist)` + 读 `sqlite_master.sql` 核 PK |
| **B2** | 行数 | **932,500**（实测确定，非写死） | `SELECT COUNT(*)` |
| **B3** | 覆盖期 | **2010-04-20 ~ 2026-10-29，597 个交易日** | `SELECT MIN(trade_date),MAX(trade_date),COUNT(DISTINCT trade_date)` |
| **B4** | **与源逐值一致性（本单核心）** | 库内数值与 `data/sl-dev005/margin_em_daily.parquet`（932,500 行/597 天/零缺失）**逐值相等**；至少取首/中/末三个交易日全票比对，round(4) 后零差异 | 读 parquet 按 `trade_date` 分组，与库内同日全量 `code,rzye,rzmre,rqyl,rqye,rzrqye` 排序后逐值比对 |
| **B5** | 主键重复 | **0** | `GROUP BY trade_date,code HAVING COUNT(*)>1` |
| **B6** | 市场分布 | SSE 474,948 / SZSE 457,552（合计 932,500，可加性成立） | `GROUP BY market` |
| **B7** | 既有 4 表零污染 | `sys_margin_account_daily=5` / `sys_margin_market_daily=10` / `sys_margin_stock_daily=10595` / `sys_margin_stock_pool_daily=10595`；前后指纹 `changed={}`、`unchanged_count=4`、`removed=[]` | 逐表 `COUNT(*)` + 读 `fingerprint_diff_de036.json` + 自行重算 4 表 md5 与 `fingerprint_before` 对比 |
| **B8** | 标注三态 | `source_tag='margin_rzrq_detail_em'`、`level_tag='advice'`、`validation='blocked_pending_resume'` **各为唯一值**（无变体/无空） | `SELECT DISTINCT` ×3 + 空值计数 |
| **B9** | 禁写「双源交叉验证通过」 | 交付件与库内标注**全文无**「双源交叉验证通过」「两家完全独立」 | grep 交付件 + `SELECT` 三标注列全值扫描 |
| **B10** | 零造数 / 零填充（R1） | 源 parquet 缺失总数 = 0；库内 `rzye`/`code`/`ingest_ts` 空值 = 0；**无前向填充/插值/倒推痕迹**（`ingest_ts` 应为落库时点单一区间，非逐日伪造） | `isna().sum()` + 空值计数 + `SELECT MIN(ingest_ts),MAX(ingest_ts),COUNT(DISTINCT ingest_ts)` 核合理性 |
| **B11** | 生产库未被碰 | `data/fusiontrader.db` mtime **仍为 2026-11-13 10:17**；生产库表数未增 | `ls -l` + 生产库 `mode=ro` 只读表清单 |
| **B12** | `src/` 零改动（R11） | `find src -newermt "2026-11-13 13:51"` **空** | 同左命令 |
| **B13** | 北交所零残留（P1-3） | `code` 无 `bj.` / `BJ` 前缀 | `WHERE code GLOB 'bj.*' OR code GLOB 'BJ*'` |
| **B14** | 写库六步证据齐全 | 备份存在且 md5 双测一致（`data/backup_de036/`）；`replica_validation_de036.json` **10 项全 PASS**；`main_validation_de036.json` 全 PASS；前后指纹 + diff + 新锚点齐备 | 读 4 份 JSON 逐项核 PASS 值 + 重算备份 md5 |
| **B15** | **A8 登记确认（PM 已判不成立，请独立确认）** | 派单 A8 要求「SL-009 登记确认已走」：应能在 `SL-009` 总表找到本表登记行 + DATA 编号；**实测应找不到** | `grep -n "sys_margin_stock_daily_hist\|margin_rzrq_detail_em" 虚拟团队/流转/底座-双线数据需求总表与接入手续-守门人.md` + `ls 虚拟团队/流转/登记单-*DE-036*` |
| **B16** | R11 时序 | 交付 mtime 16:03 > 派单 13:51 > 台账 `DE-043` 15:5x；复核报告 mtime 须晚于本复核单 | `stat` 对比 |
| **B17** | 准入边界未被越过 | `validation='blocked_pending_resume'`；**未**出现准入签字、`quality_status` 未被标为可用、未进验证层、未参与任何因子/回测 | 查交付声明 + 库内标注 + grep 验证层目录无引用 |

## 三、纪律

- **独立产出** `复核报告-DS-DE-036附随独立复核-DS-DE-036-测试质量.md`；R1/R5/R7/R11 逐条打勾 + C1~C8 逐条核对 + 数据抽查结论。
- 报告**分列「功能缺陷」与「红线触碰」**两类结论，不得合并叙述。
- 交付自述**仅作线索**；B2/B3/B4/B7 四项关键数字与一致性**必须自行重跑**，不得引用交付件数字。
- **B4 为否决项**：若库内数值与源 parquet 存在任何非零差异，直接判不通过并登记差异样本。
- **B15 只做核实、不做补登**：登记手续归守门人，测试/质量**不得代填登记单、不得代回写 `SL-009`**。
- 不写库、不 ALTER、不改交付原文、不判 gate、不判策略线准入。

## 四、PM 已实测事实（供参照，复核须独立复现，不得直接引用）

| 项 | PM 实测值 |
|---|---|
| 表清单 | 5 表：`sys_margin_account_daily` / `_market_daily` / `_stock_daily` / `_stock_daily_hist` / `_stock_pool_daily` |
| hist 列数 | 13 |
| hist 行数 | 932,500 |
| 覆盖期 | 2010-04-20 ~ 2026-10-29 / 597 交易日 |
| PK 重复 | 0 |
| 市场分布 | SSE 474,948 / SZSE 457,552 |
| 既有 4 表 | 5 / 10 / 10,595 / 10,595 |
| 标注 | 三值各唯一 |
| 空值 | rzye=0 / code=0 / ingest_ts=0 |
| parquet ↔ 库逐值 | 2010-04-20(84 票) / 2018-07-27(952 票) / 2026-10-29(3,538 票) **三日全票逐值 True** |
| 生产库 mtime | 2026-11-13 10:17（未碰） |
| src 今日改动 | 无 |
| A8 | **不成立**（SL-009 总表无本表登记行、无登记单、无 DATA 号） |

## 五、附：判据口径提示

- 本单是**纯物理落库**（源 parquet 已由 `SL-DEV-005` 抓取校验），故 R1 的核查重点是「**有没有偷偷做填充/插值/改造**」，不是「源数据本身对不对」。
- 「`SL-DEV-005` 与上交所直连 474,948 组逐值 100% 相等」是**上游单的结论**，本单复核**不重做该验证**，只在报告中注明「沿用上游结论、本单未复核」。
- 单源标注合规性按 `PM-088`：策略线单源可入但须标 `source_tag` 且**禁写「双源交叉验证通过」**；B9 即核此项。

## 六、交付

`虚拟团队/流转/复核报告-DS-DE-036附随独立复核-DS-DE-036-测试质量.md`

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
