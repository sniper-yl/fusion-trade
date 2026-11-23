# 交付 · DS-DE-019 · `stock_st_period` 建表与灌库（数据工程，2026-11-10）

> **状态**：S1~S5 已执行；**已入库·`admission: system_only`**；**不称「已就绪」**；**未自行宣布放行**，最终判定归附随独立复核 + PM 采信。
> **唯一口径**：`交付-DS-AR-013` §五 Q5 十四项；冲突一律登记、不自行裁定、不发明第 15 项。
> **三标记齐全**：`level_tag=advice` / `admission: system_only` / `validation: blocked_pending_resume`。**落点**：`level_tag=advice` 与 `validation=blocked_pending_resume` 写进 `data_source_registry.notes`；`admission: system_only` 写进 `data_source_registry.quality_status`（核验时勿只查 `notes`）；三者同时登记于 SL-009 状态列与本文件。
> **执行时点**：2026-11-10 10:21~10:44 GMT+8；派单 mtime 10:14:56。

---

## 首屏 · 三个必答字段

### ① 数据口径声明

| 项 | 内容 |
|---|---|
| 列 | `code TEXT` / `start_date TEXT` / `end_date TEXT NULL` / `status TEXT` / `basis TEXT` / `source_tag TEXT NOT NULL` / `ann_date TEXT NULL` / `note TEXT`（`PRAGMA table_info` 逐列见 §S1） |
| 主键 | **选 `(code, start_date, status)` 三列**（Q5 给了二选一）。理由：`AR-012` R-ST-SAME-DAY #4 要求 `delisting` 与 `*ST` 同日写成两行，若用 `(code, start_date)` 会主键冲突；三列主键同时满足 Q5「一行一状态」的业务唯一。 |
| code 格式 | `sh.600000` / `sz.000525`（与 `stock_st_history`、`stock_daily` 现存格式一致；Q5 举例 `sz.000005`） |
| 写入范围 | **仅** 新增 `stock_st_period` + `data_source_registry` 一行状态回写。逐表指纹证明其余 22 表零变化（§S5） |
| 备份 | `data/backup_de019/fusiontrader_before_de019_20261110_102232.db`（3,242,110,976 B，10:22:32）；另有只读验证副本 `data/backup_de019/verify_copy.db` |
| 前后指纹 | `data/fingerprint_before_de019.json`（23 表，10:24:29）→ `data/fingerprint_after_create_de019.json`（24 表，10:39:28）→ `data/fingerprint_after_de019.json`（24 表，10:43:25，**新锚点**） |
| 副本验证 | 原始备份保持建表前状态可回滚；另复制 verify_copy 验证 S1+S3+指纹后再写生产 |

### ② 指标来源声明

- 未动任何因子、判据、权重、阈值、α、gate；未改 `src/factors/`、`src/indicators/`、`web/`；未把本表写进验证层、`level_tag=validation` 或 `st_at` 计算路径。
- 未改 `stock_st_history` 结构或数据、未动 `stock_daily` / `trade_calendar` / `market_cap`；未用当前 ST 状态回填历史区间、未插值、未推测。
- 策略线暂停令 `SL-005` 一字未动，零族解锁状态不变。

### ③ 未成交 / 未执行记录（逐条卡点）

| # | 项 | 卡点 | 处置 |
|---|---|---|---|
| U-1 | `st_unknown` 段 | 十四项内部冲突（见 C-1）：Q1/AR-012 要求写 `status='st_unknown'` 段，Q5「`unknown` 不入库」+ S3 验收「七值外零行」相斥 | **未写**（入库 0 行）；按可机械验收的一条收口，814 条「全撤且未提其他类型」公告列入待裁定队列，提请架构/PM |
| U-2 | 完整历史 ST 区间 | CNINFO 标题检索（`searchkey=风险警示`）只覆盖含该词的公告；合成后出现 **193 个长 GAP 断点**、**229 条无起点证据** | 已逐条解释并落 `continuity_report.json` / `pending_queue.json`；**不宣称「2010 起完整历史已补齐」** |
| U-3 | 未覆盖措辞 | 127 条标题未解析出受支持动作（含「撤消」异体、「触发」「债券风险警示」等） | 登记《未覆盖措辞清单》，不猜归类（闸 3） |
| U-4 | `normal` / `SST` / `S*ST` / `PT` / `delisting` | 主脊无两端公告证伪、无对应措辞（`退市整理`=0、`特别转让`=0、`股改`=0） | 未生成，值域检查显示实际仅 `ST`/`*ST` 两值 |
| U-5 | 日度缓存 11-02~11-06 | Q5 把 `stock_st_history` 升级（加 `status`/`basis`）明确归**后续单** | 本单未动 legacy 表；canonical 层覆盖实测见 §五缺口表，但**不等于日度缓存已补** |
| U-6 | 副本验证时序 | 派单要求「在副本上验证 S1~S4 通过后再写生产」；S2/S4 为只读取数与对拍，副本仅验证 S1/S3/指纹 | S4 最终报告于 10:35 落盘（副本验证 10:33 后、生产写入期间）；**S4 不写库**，不影响库内容，如实登记 |
| U-7 | 五源首测 | 新浪曾用名首测 `code=` 报 TypeError | 按 `AR-012` G4-T5 试 `symbol=` 变体后可达，已纠正，**未写成「源不可达」** |
| 越界动作 | — | — | **无**。新增脚本与产物均属派单授权范围；仅改 SL-009 状态列一格 |

---

## 一、S1 建表

**定义 / 依据**：Q5「列」「主键」两项。`scripts/create_stock_st_period_table.py`（幂等 `CREATE TABLE IF NOT EXISTS`）。

**验证方法 / 实测输出**：

```
PRAGMA table_info(stock_st_period):
   (0,'code','TEXT',1,None,1)  (1,'start_date','TEXT',1,None,2)
   (2,'end_date','TEXT',0,None,0)  (3,'status','TEXT',1,None,3)
   (4,'basis','TEXT',1,None,0)  (5,'source_tag','TEXT',1,None,0)
   (6,'ann_date','TEXT',0,None,0)  (7,'note','TEXT',0,None,0)
PRAGMA index_list:
   (0,'sqlite_autoindex_stock_st_period_1',1,'pk',0)
建表后初始行数: 0
```

**建表前后指纹（证除新表外零变化）**：

```
python scripts/db_fingerprint.py data/fusiontrader.db > data/fingerprint_after_create_de019.json
新增表: ['stock_st_period']  消失表: []  既有表变化: []
STEP_CHECK: PASS
```

**副本先行**：`verify_copy.db` 上跑同一建表 → `PRAGMA` 一致 → 灌库 1,295 行 → `fingerprint_verify_copy.json` 24 表 → 与建表前对比：`新增表 ['stock_st_period']`、`既有表变化 ['data_source_registry']`、`结论 PASS`。

---

## 二、S2 主脊取数（CNINFO）

**定义 / 依据**：`AR-012` G1 重裁——`/new/fulltextSearch/full`，参数**必须 `sdate`/`edate`**（非 `sDate`/`seDate`），`searchkey=风险警示&isTitle=true&isfulltext=false&pageSize=100`，按年切窗 2010~2026，逐年分页抓全量。

**脚本**：`scripts/fetch_cninfo_st.py`（`requests`，无 cookie，UA + Referer；单页最多重试 2 次，符合闸 2「不第 3 次重试同一参数」）。

**逐年 `total` 留痕（含每年首条原始片段）**：

| 年 | total | 页数 | 抓取行 | HTTP | 首条（代码/公告日/标题节选） |
|---|---|---|---|---|---|
| 2010 | 151 | 2 | 151 | 200 | 000561 / 2010-12-07 / `*ST烽火：关于撤销公司股票交易退市风险警示及股票简称变更为"烽火电子"的公告` |
| 2011 | 157 | 2 | 157 | 200 | 600617 / 2011-12-21 / `*ST联华：关于股票撤销退市风险警示并实施其他特别处理的公告` |
| 2012 | 192 | 2 | 192 | 200 | 002145 / 2012-12-26 / `*ST钛白：关于撤销退市风险警示的提示性公告` |
| 2013 | 277 | 3 | 277 | 200 | 000815 / 2013-12-30 / `*ST美利：关于撤销退市风险警示的公告` |
| 2014 | 259 | 3 | 259 | 200 | 002167,112110 / 2014-12-26 / `东方锆业：关于2012年公司债券（12东锆债）实行风险警示的公告` |
| 2015 | 312 | 4 | 312 | 200 | 000691 / 2015-12-31 / `亚太实业：股票存在被实施退市风险警示及暂停上市风险的提示性公告` |
| 2016 | 290 | 3 | 290 | 200 | 000617 / 2016-12-30 / `*ST济柴：关于申请撤销公司股票退市风险警示的公告` |
| 2017 | 306 | 4 | 306 | 200 | 600074 / 2017-12-28 / `保千里：关于实施其他风险警示的公告` |
| 2018 | 300 | 3 | 300 | 200 | 002102 / 2018-12-15 / `ST冠福：关于争取撤销其他风险警示所采取的措施及有关工作进展情况的公告` |
| 2019 | 344 | 4 | 344 | 200 | 002086 / 2019-12-31 / `ST东海洋：关于公司股票被实行其他风险警示相关事项进展公告` |
| 2020 | 632 | 7 | 632 | 200 | 300064 / 2020-12-31 / `ST金刚：关于公司股票被实施其他风险警示相关事项的进展公告` |
| 2021 | 1075 | 11 | 1075 | 200 | 300446 / 2021-12-31 / `*ST乐材：关于公司股票被实施其他风险警示相关事项进展公告` |
| 2022 | 1027 | 11 | 1027 | 200 | 603007 / 2022-12-31 / `ST花王：关于公司股票实施其他风险警示相关事项进展情况的提示性公告` |
| 2023 | 866 | 9 | 866 | 200 | 002086 / 2023-12-30 / `*ST东洋：关于公司股票被实行其他风险警示相关事项的进展公告` |
| 2024 | 888 | 9 | 888 | 200 | 002217 / 2024-12-31 / `*ST合泰：关于申请撤销…暨继续被实施退市风险警示及其他风险警示的公告` |
| 2025 | 1142 | 12 | 1142 | 200 | 002055 / 2025-12-31 / `得润电子：关于公司股票交易将被实施其他风险警示暨股票停复牌的提示性公告` |
| 2026 | 1248 | 13 | 1248 | 200 | 688053 / 2026-11-10 / `ST思科瑞：…关于撤销其他风险警示暨停牌的公告` |

```
DONE unique=9441 sum_totals=9466 failed_years=[]
```

- 逐年原始返回合并：`data/cninfo_st/raw_<year>.json`；逐年 total/HTTP/重试/首条原始片段：`fetch_log.json`；全量去重流水：`announcements_all.json`（9,441 条，2010-01-05~2026-11-10，剥离 `<em>` 高亮、派生 `ann_date` 东八区）。
- **失败年 = 0**（17 年全部 HTTP 200、无页级错误）。
- **对照偏差登记**：派单写「2010→2026 为 151→1247 单调递增」。实测 2010=151 与 `AR-012` 一致、2024=888 与 `AR-012` 一致；但 **2026=1248**（差 1，当日新公告）、且序列**非单调**（2014<2013、2022<2021、2023<2022、2024>2023）。按实测登记，不改写派单描述。

---

## 三、S3 区间合成与入库

**定义 / 依据**：Q5「区间语义 / 枚举集 / 叠加态写法 / 同日双向切分 / `st_unknown` 处置」+ Q1 决策树 + `AR-012` R-ST-SAME-DAY #1~#5。脚本 `scripts/build_stock_st_period.py`（`INSERT OR REPLACE` + `DELETE WHERE source_tag='cninfo_fulltext'`，幂等）。

**口径内部冲突登记（不自行裁定，均按可机械验收的一条保守收口）**：

| 编号 | 冲突 | 收口 |
|---|---|---|
| C-1 | Q1 表格/AR-012 #3 要求 `status='st_unknown'` 段 ↔ Q5「`unknown` 不入库」+ S3「七值外零行」 | 不写 `st_unknown` 行；相关公告进待裁定队列（U-1） |
| C-2 | Q1 表格「X 段 `end_date`=生效日」↔ Q5「`end_date`=最后生效交易日(含)，下一区间 `start=end+1 交易日`」 | 采用 Q5 闭区间语义（可机械验收） |
| C-3 | 十四项未给「实施/被实施/实行」到枚举值的逐条映射 | 仅按 Q5 枚举集 `ST`=其他风险警示 / `*ST`=退市风险警示 直接映射；其余措辞登记「未覆盖」，不发明规则 |
| C-4 | 首个事件为「撤销」而此前无戴帽公告 | 无区间起点证据，按 R1 不推测、不入库（229 条） |
| C-5 | 状态清空后是否写 `normal` | Q5 要求「两端公告证伪」，主脊不足以证明 → 不写 `normal`（C-5 亦为 193 个 GAP 断点成因） |

**分类统计（9,441 条）**：`NON_EFFECTIVE=6,675`（申请/拟/可能/提示/进展/措施等非生效）、`EFFECTIVE=2,639`、`UNMAPPED=127`；非 A 股码（债券/B 股/北交所，首位 1/2/8/9）清洗 79 条有效事件；最终生效事件 2,560 条。

**抽样 ≥10 条真实公告「原文标题 → 落到哪一行」**（完整 13 条见 `data/cninfo_st/sample_mapping.json`）：

| # | 公告日 / 代码 | 标题（节选） | 解析动作 | 落库行 |
|---|---|---|---|---|
| 1★ | 2024-12-17 / 000525 | `*ST红阳：关于撤销退市风险警示及部分其他风险警示情形暨继续被实施其他风险警示暨停复牌安排的公告` | `delist=REVOKE_FULL`, `other=KEEP` | `sz.000525 / 2024-12-18 / 2025-06-12 / ST / ann_date=2024-12-17` |
| 2 | 2010-02-05 / 000430 | `ST张家界：实施退市风险警示公告` | `delist=IMPLEMENT` | `sz.000430 / 2010-02-08 / 2011-04-12 / *ST` |
| 3 | 2010-02-11 / 000908 | `天一科技：关于实行退市风险警示的公告` | `delist=IMPLEMENT` | `sz.000908 / 2010-02-12 / 2011-04-29 / *ST` |
| 4 | 2010-02-11 / 600185 | `*ST海星：关于撤销退市风险警示及特别处理和变更股票简称的公告` | `delist=REVOKE_FULL` | **无行**（C-4 无在先戴帽公告） |
| 5 | 2010-02-23 / 600562 | `高淳陶瓷：关于股票交易实行退市风险警示特别处理的公告` | `delist=IMPLEMENT` | `sh.600562 / 2010-02-24 / 2011-08-24 / *ST` |
| 6 | 2010-03-05 / 000703 | `世纪光华：关于实行退市风险警示的公告` | `delist=IMPLEMENT` | `sz.000703 / 2010-03-08 / 2011-04-18 / *ST` |
| 7 | 2010-03-05 / 000902 | `中国服装：关于公司股票被实行退市风险警示的公告` | `delist=IMPLEMENT` | `sz.000902 / 2010-03-08 / 2011-04-11 / *ST` |
| 8 | 2010-03-09 / 000598 | `蓝星清洗：关于股票交易实行退市风险警示特别处理公告` | `delist=IMPLEMENT` | `sz.000598 / 2010-03-10 / 2010-06-07 / *ST` |
| 9 | 2010-03-10 / 600084 | `ST中葡：实施退市风险警示公告` | `delist=IMPLEMENT` | `sh.600084 / 2010-03-11 / 2011-12-21 / *ST` |
| 10 | 2010-03-15 / 000415 | `汇通集团：关于实行退市风险警示的公告` | `delist=IMPLEMENT` | `sz.000415 / 2010-03-16 / 2011-04-07 / *ST` |
| 11 | 2010-03-15 / 600773 | `*ST雅砻：关于撤销退市风险警示及其他特别处理的公告` | `delist=REVOKE_FULL` | **无行**（C-4） |

> 生效日 = 公告日 +1 交易日，均按 `trade_calendar` 实算（如 2010-02-05 周五 → 2010-02-08 周一；2024-12-17 → 2024-12-18），**无 `start_date = ann_date` 行**。

**★ 必测样例 `*ST红阳` 2024-12-17**（`validation_report.json.must_case`）：

```json
{
  "found_announcement": true,
  "actions": {"delist": "REVOKE_FULL", "other": "KEEP"},
  "q1_transition": "*ST → ST",
  "rows_for_code": [
    {"code":"sz.000525","start_date":"2022-05-05","end_date":"2024-12-17","status":"ST","ann_date":"2022-04-30"},
    {"code":"sz.000525","start_date":"2024-12-18","end_date":"2025-06-12","status":"ST",
     "ann_date":"2024-12-17",
     "note":"同日：撤销退市风险警示(全撤,段end) + 部分撤销其他风险警示(其他段延续)；综合状态由*ST降为ST"}
  ]
}
```

- 动作解析与 Q1 §1.2 三类措辞逐项对应；`note` 采用 Q1 §1.3 指定原文；迁移判定 **`*ST → ST`**（非 `normal`、非 `st_unknown`）✓
- **如实登记的缺口**：CNINFO 检索未返回该票在先戴帽公告，库中在先段记为 `ST` 而非 `*ST`（起点证据缺失，C-4），**未伪造 `*ST` 段**。Q1 判定的「降为 ST」在库里表现为同状态强制切分；是否允许用五源补在先 `*ST` 段，提请架构/PM 裁定。

**验收脚本输出**（`data/cninfo_st/validation_report.json`）：

```
periods=1295  codes=773  status_distribution={*ST:900, ST:395}
status_out_of_enum=0   source_tag_empty=0
open_periods=203  closed_by_delisting=200（stock_meta.out_date 闭区间 + note='已退市闭区间'）
continuity_breaks=193  continuity_break_types={GAP:193}
pending_no_start_evidence=229
```

- **区间连续性**：193 个断点**全部为 GAP 型**，逐条含 `code / prev_end / expected_next / next_start / explain`，完整清单 `data/cninfo_st/continuity_report.json`；成因统一为 C-5（撤销后至再次实施之间不写 `normal` 段）+ CNINFO 标题检索盲区。样例：`sz.000430 prev_end=2011-04-12 → expected_next=2011-04-13 / next_start=2025-11-05`。**这些长间隔是覆盖完整性实质缺口，不掩饰、不宣称已补齐。**
- **值域**：除七值外 0 行；`source_tag` 空值 0 行。
- **未覆盖措辞清单**（`unmapped_title_patterns_top20`）：「关于2012年公司债券停牌暨实行风险警示的公告」×4、「股票实施风险警示公告」×3、「关于撤消公司股票交易退市风险警示的公告」×2（「撤消」异体）、「关于公司主要银行账户被冻结事项触发了其他风险警示」×2 等共 127 条 → 提请架构补口径，本单不猜归类。

---

## 四、S4 校验层五源对拍 + legacy 决策树

**定义 / 依据**：Q5「数据源（现行）」「249 万 legacy 决策树」；`AR-012` §二.2 五源降为校验层。脚本 `scripts/validate_st_period_sources.py`。

**五源实测**（`data/cninfo_st/s4_sources_report.json`，10:35:28）：

| 源 | 状态 | 实测覆盖 / 结果 |
|---|---|---|
| 深市简称变更 `ak.stock_info_sz_change_name('简称变更')` | OK | 7,503 行（含 ST 775 行），`变更日期` 1994-01-03~2026-11-10 |
| baostock `isST` | OK | login/query error_code=0；样本 `sh.600000` 2024-11-04~12-31 共 42 行、`isST=1` 0 行 → **稀疏**，仅校验层 |
| 新浪曾用名 `ak.stock_info_change_name(symbol='000001')` | OK | 3 行曾用名；**无日期**，仅序列校验。首测 `code=` TypeError → 按 G4-T5 改 `symbol=` 复测可达（证据 `s4_sina_variant_probe.json`），**未写成「源不可达」** |
| 本地日线反推（`stock_daily` 只读） | OK | 2010-01-04~2026-11-06、5,498 码；仅登记窗口，不用其 inferred 结果生成 canonical |
| 交易所风险警示板 `ak.stock_zh_a_st_em` | OK | 386 行当前快照（无历史日期），仅判「目前」 |

> 五源**仅作对拍与盲区填补，不作区间主源**；本单**没有**把校验层写成「双源交叉验证通过」。

**《legacy 决策树统计表》**（`data/cninfo_st/s4_legacy_decision.json`；`T1=0.95`、`T2=0.98`，分母 = `stock_st_history` 483 个交易日）：

| 判定 | 码数 |
|---|---|
| legacy 总码数 | 5,275 |
| `coverage_rate ≥ T1` | 5,068 |
| `< T1`（不并入，仅主脊重建） | 207 |
| 其中 `agreement ≥ T2` → `basis='baostock_legacy'`（校验层，非 canonical） | 245 |
| 其中 `< T2` → 人工复核队列 | 21 |
| 其中 legacy 无 `is_st=1` 日（无法算重叠） | 4,746 |
| 其中 canonical 与 legacy 窗口无重叠 | 56 |

**结论（原文）**：「整表废弃重建（canonical 仅 CNINFO 主脊）；legacy 仅校验层，未混入 canonical」。`stock_st_history` 2,496,693 行**一字未改**（前后指纹 `907817725bfd…` 全等）。

---

## 五、S5 指纹重取 + 三处回写

**建表前 / 灌库后指纹并排**（`fingerprint_before_de019.json` vs `fingerprint_after_de019.json`；完整 md5 见两份 JSON）：

| 表 | 建表前 | 灌库后 |
|---|---|---|
| `stock_st_period` | 不存在 | **1,295 行 / md5 `9f90452013a3…`** |
| `data_source_registry` | 15 行 / `1dbf8f6fd9e9…` | **16 行 / `fa0dbfa7ff25…`**（预期回写） |
| 其余 22 表（含 `stock_daily` 14,196,628 / `6ee29237f8fa…`、`stock_st_history` 2,496,693 / `907817725bfd…`、`daily_market_cap` 13,263,075、`trade_calendar` 4,128、`factor_validation_results` 1,265 等） | — | **逐表行数 + md5 全等** |

```
建表阶段: 新增表 ['stock_st_period'] 消失表 [] 既有表变化 []                      -> STEP_CHECK PASS
灌库阶段: 新增表 [] 消失表 [] 既有表变化 ['data_source_registry','stock_st_period'] -> STEP_CHECK PASS
```

**生产终态**：

```
stock_st_period: rows=1295 codes=773 start_min=2010-02-08 start_max=2026-11-04 open=203
status: {'*ST': 900, 'ST': 395}
registry: ('stock_st_period','2010-02-08','2026-11-04','admission: system_only')
表数: 24
```

**三处回写**：

1. **SL-009 状态列**（`底座-双线数据需求总表与接入手续-守门人.md` 第 61 行）：`🆕 待准入` → `✅ 已入库·admission: system_only`，写明三标记与「不称已就绪」。**仅改状态列一格**，第 4 列原「表外新增，未建表」为手续前置状态描述，未改动、不代守门人改正文。
2. **`data_source_registry`**：新增 `stock_st_period` 行，`cover_start=2010-02-08`、`cover_end=2026-11-04`、`quality_status='admission: system_only'`、notes 含 `level_tag=advice` / `validation=blocked_pending_resume` / 区间数票数 / legacy 仅校验层。改动前后逐表指纹已贴。
3. **台账回合**：`## 回合 DE-021`（落盘前 `grep -c "^## 回合 DE-021"` = 0，DE 段实查最大 `DE-020` → +1）。

**新「当前唯一指纹锚点」书面声明（按 `AR-002`）**：

> **`data/fingerprint_after_de019.json`，基准时点 2026-11-10T10:43:25+08:00**，24 表逐表行数 + md5，为本单入库后当前唯一基线。旧锚点 `data/registry_refresh_fingerprint_after.json` 及 `data/fingerprint_after_dsde018.json` 的「当前唯一基线」声明自本单入库起**自动失效**，仅作历史留痕；任何引用必须携带基准时点，补库入库后须重取、声明自动失效。

**《缺口表》**：

| 缺口 | 原因 | 是否可补 | 谁裁定 |
|---|---|---|---|
| CNINFO 不可达年 | 0（17 年全 HTTP 200、零失败页） | 已闭合 | — |
| `stock_st_history` 11-02~11-06 | legacy 5 天 `is_st=1` 全 0 行（缺口坐实）；canonical 实测覆盖 204/204/205/205/204 票/日，但**日度缓存未升级** | 可补，需另立升级单 | PM |
| 五源不可达项 | 0（新浪参数名错误已按 T5 复测纠正） | 已闭合 | — |
| `st_unknown` 触发量 | 814 条「全撤且未提其他类型」公告（代理统计）；按 C-1 **入库 0 行** | 需先裁定 C-1 枚举冲突 | 架构 / PM |
| 193 个长 GAP 断点 | CNINFO 标题检索盲区 + C-5 不写 `normal` 段 | 需补源或裁定是否允许闭合 | 架构 / PM |
| 229 条无起点证据 | 首事件为撤销、无在先戴帽公告 | 需裁定是否允许五源补起点 | 架构 / PM |
| 127 条未覆盖措辞 | 十四项未给映射 | 需补口径 | 架构 |
| 非 A 股码（债券/B 股/北交所，首位 1/2/8/9）：**189 次 `secCode` 出现**，其中 **79 条**被判 `EFFECTIVE` 但因码不合规未入库 | 清洗规则：仅首位 0/3/6 入 `sh.`/`sz.` | 需裁定是否纳入 | PM |

---

## 六、新增文件清单（派单 §二.4）

| 文件 | 作用 |
|---|---|
| `scripts/fetch_cninfo_st.py` | S2 逐年 CNINFO 取数（`sdate`/`edate`）、留痕、去重合并 |
| `scripts/create_stock_st_period_table.py` | S1 幂等建表 + `PRAGMA` 打印 |
| `scripts/build_stock_st_period.py` | S3 分类/区间合成/校验/幂等灌库 + registry 回写 |
| `scripts/validate_st_period_sources.py` | S4 五源可达性 + legacy T1/T2 决策树 |
| `data/cninfo_st/*.json` / `*.log` | 逐年原始返回、流水、分类日志、抽样映射、断点报告、待裁定队列、校验报告、指纹步进校验脚本 |
| `data/backup_de019/*` | 建表前完整备份 + 只读验证副本 + `BACKUP_PATH.txt` |
| `data/fingerprint_before_de019.json` / `_after_create_` / `_after_de019.json` | 三份指纹（新锚点） |

**可复跑命令**：

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
$PY scripts/fetch_cninfo_st.py
$PY scripts/create_stock_st_period_table.py --db data/backup_de019/verify_copy.db --check
$PY scripts/build_stock_st_period.py --dry-run
$PY scripts/validate_st_period_sources.py
$PY scripts/db_fingerprint.py data/fusiontrader.db
```

---

## 七、边界声明 + 提请

- 本单**不自行宣布放行**（R11）；PM 粗评 ≠ 放行，须测试/质量附随独立复核（不占 `DS-QA-###`）后结案。
- **不称「已就绪」**（§6.4 禁令 1）：下载/抓公告/建表/灌库完成 ≠ 数据可用；覆盖完整性缺口见《缺口表》。
- **不把「数据看起来全了」当成因子变强**、不据此判 gate1、不建议恢复策略线；`SL-005` 暂停令维持，唯一恢复触发仍是用户明确说「恢复策略线」。
- 未改 `src/` / `web/` / 验证层；`src/indicators/` 仍未建，S9 维持不可派；架构归类栏仍待架构补签。
- **提请 PM**：① 更新 `00-任务闭环索引.md` #36 状态（本单**不自行改索引**）；② 裁定 C-1 枚举冲突与 814 条待裁定公告；③ 裁定 193 断点 / 229 无起点证据 / 127 未覆盖措辞是否另立补源单；④ 派附随独立复核；⑤ 知悉派单中 `data/FusionTrader.db` 为大小写笔误（根目录同名文件为 0 字节占位，实际生产库 `data/fusiontrader.db`，与 `DS-DE-018` 指纹链一致）。
- 依据链：`派单-DS-DE-019`、`交付-DS-AR-013` §五、`交付-DS-AR-012`、`交付-DS-AR-011`、`SL-009` §6.2/§6.4、`SL-010` A 块、`01-红线与约束.md` L23/R1/R4/R5/R7/R11、AD-023/AD-025/AD-026。
