# 派单 · DS-DE-024 · 四族数据补源合并单（退市票股本市值 / 财报公告日 / 行业分类 / 概念属性）

> **派单号**：`DS-DE-024`
> **承接**：数据工程
> **类型**：**取数 + 解析 + 入库前暂存**（准入判定不在本单；入库须另走准入签字）
> **线别**：跨线（策略线消费为主；系统线按 `admission: system_only` 复用）
> **派发依据**：用户 2026-11-11 01:0x「合并成一张派单 / 概念属性也要找到源 / 现在所有数据都有源了吗，还有没有获取不到的 / 我们不是在创新，只要去找都能找到，不要让问题成为阻碍」
> **前置探测**：`scripts/probe_pm082_data_sources.py` + `scripts/probe_pm083_sources.py`（PM-082 / PM-083 实测，产物 `data/probe_pm082/` `data/probe_pm083/`）
> **禁改**：不得改 `src/` 逻辑（除本单明确授权的 ETL 新增函数）、不得改阈值/判据/gate、不得写因子验证层、不得恢复策略线

---

## 零、人话版

**这四件事原来都被判成"没源"，实测下来全部有现成免费源。本单就是去把它们拉回来。** 不需要发明任何东西，都是成熟接口 + 本地现成文件。

---

## 一、任务总览（四族，一张单）

| 族 | 内容 | 源（已实测） | 产物落点 | 优先级 |
|---|---|---|---|---|
| **A** | 退市票历史股本 + 重建历史流通市值 | 东财 `RPT_F10_EH_EQUITY`（退市票 100% 可查）| `data/de024/` 暂存 → 待准入 | **P0**（成分股池硬前置）|
| **B** | 财报**真实公告日** + 季频股本序列 | baostock `query_profit_data.pubDate`（2010 起实测有）| `data/de024/` 暂存 | **P0**（解锁 L23 财务族）|
| **C** | 行业分类（申万/证监会/通达信新行业）+ 每票映射 | **本地** `incon.dat` + `tdxhy.cfg` | `data/tdx_parsed/C_industry/` | **P1**（补 `DA-CMN-09`）|
| **D** | 概念属性（概念板块 + 成分名单）| **本地** `tdx_blocks.json`（269 板块 / 46,631 成分）+ 东财 `stock_board_concept_*`（531 板块）双源 | `data/tdx_parsed/D_concept/` | **P1** |

---

## 二、A 族 · 退市票历史股本 + 市值重建

### A1 事实（PM 已实测，不复测）

东财 `RPT_F10_EH_EQUITY`（=`akshare stock_zh_a_gbjg_em` 底层）**按 SECUCODE 查，不区分在市/退市**：

| 票 | 状态 | 股本记录条数 | 时间跨度 |
|---|---|---|---|
| `600003.SH` ST东北高 | **2010-02-26 退市** | 8 条 | 1999-07-05 ~ 2010-02-10 |
| `600005.SH` 武钢股份 | **2017-02-14 退市** | 13 条 | 1999-07-02 ~ 2011-04-07 |
| `600068.SH` 葛洲坝 | **2021-09-13 退市** | 22 条 | — |
| `600000.SH` 浦发银行 | 在市 | 69 条 | 1999-09-23 ~ 2025-10-27 |

返回字段（实测）：`SECUCODE` / `SECURITY_CODE` / `END_DATE`（变更日）/ `TOTAL_SHARES`（总股本）/ `LISTED_A_SHARES`（已上市流通 A 股）/ `FREE_SHARES`（已流通股份）/ `CHANGE_REASON`（变动原因）。

### A2 做什么

1. **建"待补清单"**：从生产库取 `SELECT DISTINCT code FROM stock_daily EXCEPT SELECT DISTINCT code FROM share_capital`
   - 预期 274 只（PM-081 实测），全部为退市票（`stock_meta.status='0'`）
   - **执行前须实查现值并记录**，不得直接引用 274
2. **逐票抓取**东财 `RPT_F10_EH_EQUITY`，落 `data/de024/share_em_delisted.parquet`
   - 列：`code` / `change_date` / `total_shares` / `free_shares` / `listed_a_shares` / `change_reason` / `source_tag='em_gbjg'`
   - **须分页**（`pageSize=500`，老票可能多页）
3. **对拍校验**：对已在 `share_capital` 里的票抽样 ≥20 只，东财 vs 巨潮两源同日股本比对，**差异率与差异分布须写入交付**
   - 若差异 >1%，须逐个归因（口径/单位/时点），不得直接合并
4. **重建历史流通市值**：`daily_market_cap` 补退市票段
   - 算法**不得改**：`原始收盘价（不复权） × as-of 流通股本`
   - as-of 规则：取 `change_date <= trade_date` 的最后一条股本记录（`merge_asof` 方向 backward）
   - 输出 `data/de024/market_cap_delisted.parquet`，列与 `daily_market_cap` 一致 + `source_tag`
5. **验收样例（硬性）**：任取 3 个历史期（2010-06-30 / 2015-12-31 / 2020-06-30），对 5 只当时在市、后已退市的票，输出「当日流通股本 / 收盘价 / 计算市值 / 是否在 30~200 亿带」，逐行可核对

### A3 禁止

- ❌ 不得用当前股本回填历史（R1）
- ❌ 不得插值补缺口；股本变动日之间的段用「前一条 backward 填充」是**正常 as-of 语义**，不是插值，但须标 `filled:false`（因为它是真实存在的历史值，不是补的）
- ❌ 不得改 `daily_market_cap` 现有在市票段（只追加退市票段）
- ❌ 不得直接写生产库（本单只到暂存 parquet；入库须另走准入单）

---

## 三、B 族 · 财报真实公告日 + 季频股本

### B1 事实（PM 已实测）

baostock `query_profit_data(code, year, quarter)` 返回字段：
```
['code','pubDate','statDate','roeAvg','npMargin','gpMargin','netProfit',
 'epsTTM','MBRevenue','totalShare','liqaShare']
```

实测值（`sh.600000`）：

| 报告期 | `pubDate`（**实际公布日**） | `statDate`（报告期） | `totalShare` | `liqaShare` |
|---|---|---|---|---|
| 2010Q4 | **2011-03-30** | 2010-12-31 | 14,348,824,165 | 11,479,059,332 |
| 2015Q2 | **2015-08-20** | 2015-06-30 | 18,653,471,415 | 14,922,777,132 |
| 2016Q4 | **2017-04-01** | 2016-12-31 | 21,618,279,922 | 20,518,818,557 |
| 2020Q3 | **2020-10-31** | 2020-09-30 | 29,352,134,127 | 29,352,134,127 |

**关键**：`pubDate ≠ statDate`。这就是 L23 缺的那个「什么时候能合法看到」。

### B2 做什么

1. **取数范围**：`stock_meta` 全部票（含退市票）× 年份 2010~2026 × 4 个季度
   - 规模估算：5,563 票 × 17 年 × 4 季 ≈ 37.8 万次调用 —— **须分批 + 断点续跑 + 进度落盘**（`data/de024/progress_b.json`）
   - 若全量过慢，**优先取在 30~200 亿带可能出现的票**（用 A 族市值结果反推），并在交付中写明覆盖口径
2. **产物**：`data/de024/fin_pubdate.parquet`
   - 列：`code` / `report_date`（statDate）/ `pub_date`（**pubDate，非空校验**）/ `total_shares` / `liqa_shares` / `source_tag='baostock_profit'`
   - **`pub_date` 为空的行必须单列** `data/de024/fin_pubdate_missing.csv`，不得静默丢弃
3. **对拍**：B 族 `total_shares`/`liqa_shares` 与 A 族东财股本、与现有 `share_capital` 三方比对，差异写交付
   - 注意：baostock 是**季频**（4 点/年），东财是**变动日频**（不规则），对拍须按「同季末 as-of」对齐，不得直接 join
4. **验收样例（硬性）**：任取 5 只票 × 3 个报告期，输出 `report_date / pub_date / 两者间隔天数`，并验证 `pub_date > report_date` 恒成立（否则说明字段错位，须停手回报）

### B3 禁止

- ❌ **不得用东财 `stock_yjbb` 的 `report_date`**：外部实测该字段滞后中位数 **476 天**（存的是「最近一次披露行为日」非原公告日）
- ❌ 不得把 `pubDate` 缺失的票用 `statDate + 固定天数` 推算（R1 造数）
- ❌ 不得声称「财务族已可入库」——本单只到公告日取得，入库须架构/守门人另判

---

## 四、C 族 · 行业分类（补 `DA-CMN-09`）

### C1 事实（PM 已实测文件在本地）

```
D:/new_tdx/incon.dat                       67,543 B   ✅
D:/new_tdx/T0002/hq_cache/tdxhy.cfg       150,584 B   ✅
D:/new_tdx/T0002/hq_cache/tdxzs.cfg        18,272 B   ✅
D:/new_tdx/T0002/hq_cache/tdxzsbase.cfg   235,518 B   ✅
```

### C2 做什么

1. **解 `incon.dat`** → 三段行业分类树
   - `#ZJHHY`（证监会行业，A~M 三级）/ `#SWHY`（**申万行业**，990000 三级）/ `#TDXNHY`（通达信新行业，T99 三级）
   - 行格式：`代码|名称`，段以 `######` 结束
   - 产物 `data/tdx_parsed/C_industry/incon_tree.parquet`：`taxonomy`（ZJHHY/SWHY/TDXNHY）/ `level`（1/2/3）/ `code` / `name`
2. **解 `tdxhy.cfg`** → 每票行业映射
   - 行格式：`市场|股票代码|通达信新行业代码|申万行业代码`（实测 6 列，后两列可为空）
   - 产物 `data/tdx_parsed/C_industry/stock_industry.parquet`：`code` / `tdx_industry_code` / `sw_industry_code`
   - **须 join `incon_tree` 补出行业名称**（一级/二级/三级全名）
3. **解 `tdxzs.cfg` / `tdxzsbase.cfg`** → 板块指数定义（6 字段：名称|代码|类别|未知|未知|行业或板块代码）
   - 类别枚举：2=通达信行业 / 3=地区 / 4=概念 / 5=风格 / 8=申万行业
   - 产物 `data/tdx_parsed/C_industry/zs_index.parquet`
4. **验收（硬性）**：
   - `incon_tree` 三段各有多少条（一级/二级/三级分别计数）
   - `stock_industry` 覆盖率 = 有行业代码的票数 / `stock_meta` 总票数，须 ≥95%
   - 抽 5 只票人工核对行业是否合理（如 `600519` 应为白酒/食品饮料）

### C3 口径声明（必须写进交付）

- **这是"当前快照"行业分类，不是历史 as-of** —— `tdxhy.cfg` 只有最新一份，无历史版本
- 因此：**只能用于当前展示/筛选，不得用于历史回测的行业中性化**（否则前视）
- 若后续需要历史行业，须另找源（登记为缺口，不在本单）

---

## 五、D 族 · 概念属性

### D1 事实（PM 已实测，双源）

**源 1 · 本地通达信** `D:/new_tdx/T0002/hq_cache/tdx_blocks.json`（1.49 MB，通达信自己导出）
```json
{"concept": {...269 个板块，46,631 条成分...},
 "industry": {...111 个板块，5,586 条...},
 "stock_to_hy": {...5,586 票...},
 "zs_map": {...604 条...}}
```
样例板块：通达信88 / 海峡西岸 / 海南自贸 / 一带一路 / 上海自贸 / 雄安新区 / 粤港澳 / ST板块 / 次新股 / 含H股 / 含B股 / 含GDR / 含可转债 / 国防军工 / 军民融合 / 大飞机 / 稀缺资源 / 5G概念 / 碳中和 / 黄金概念

**源 2 · 东财**（实测可用）
- `ak.stock_board_concept_name_em()` → **531 个概念板块**
- `ak.stock_board_concept_cons_em(symbol='人工智能')` → **758 只成分**
- 同花顺 `stock_board_concept_name_ths()` 本会话网络权限拒绝，**未实测**（如实登记，不写成结论）

### D2 做什么

1. **本地源解析**：`tdx_blocks.json` → `data/tdx_parsed/D_concept/tdx_concept.parquet`
   - 列：`block_name` / `block_code`（若有）/ `code` / `source_tag='tdx_local'`
   - 同时解 `industry` 键 → 与 C 族行业交叉校验（两处行业应一致，不一致须列差异）
2. **东财源抓取**：
   - 概念列表 → `data/tdx_parsed/D_concept/em_concept_list.parquet`（531 行）
   - 概念成分 → 逐板块抓取（531 次调用，须限速 + 断点续跑）→ `em_concept_cons.parquet`
3. **双源对拍**：本地 269 板块 vs 东财 531 板块
   - 板块名称做**模糊匹配**（两平台命名不同），列出：两边都有 / 只本地有 / 只东财有
   - 对匹配上的板块，抽样比对成分重合度
   - **交付须写清"以哪个源为准"的建议**（但不代判，交 PM/守门人）
4. **验收（硬性）**：
   - 本地概念板块数、成分记录数（预期 269 / 46,631，须实查现值）
   - 东财概念板块数（预期 531，须实查）
   - 任取 3 个概念（如"人工智能"/"5G概念"/"碳中和"），列两边成分数差异

### D3 口径声明（必须写进交付）

- **概念板块是"当前快照"，无历史成分** —— 今天的"5G概念"成分和 2015 年不同，但本地只有最新一份
- 因此：**不得用于历史回测的"当时是否属于某概念"判定**（否则前视）
- 若要历史概念成分，须逐日快照累积（本单不做，登记为缺口）

---

## 六、全族共同硬约束（违反即退回）

1. **只到暂存，不写生产库**：所有产物落 `data/de024/` 或 `data/tdx_parsed/`，`admission: pending`
2. **as-of 不造假**：`pubDate`/`change_date` 均取自源，缺失留空并单列，**禁推算/插值/回填**
3. **单位统一**：股本一律「股」，市值一律「元」；源若给万股须 ×1e4 并在 `source_tag` 注明
4. **断点续跑**：A/B/D 三族均须支持中断重跑，进度落盘，不得从头再来
5. **限速**：外部接口调用 ≥0.3s/次，东财/baostock 均不得并发轰炸
6. **不改代码逻辑**：如需在 `universe_etl.py` 新增函数，只允许**新增**，不得改现有函数
7. **交付须含**：
   - 各族行数/覆盖率/时间跨度**实测值**（不得写"约"）
   - 双源对拍结果 + 差异归因
   - 明确列出「未取得」的部分及原因（如实，不掩饰）
   - 台账回合 `DE-028`（落盘前 `grep -c "^## 回合 DE-028"` 须 = 0）

---

## 七、验收清单（PM 将逐条独立复跑）

- [ ] A：退市票股本 parquet 行数 ≥ 预期；3 期 × 5 票的市值样例可核对；`share_capital` 未变
- [ ] B：`pub_date` 非空率 ≥90%；`pub_date > report_date` 100% 成立；缺失单列存在
- [ ] C：`incon_tree` 三段计数；`stock_industry` 覆盖率 ≥95%；5 票人工核对通过
- [ ] D：本地概念 269 板块 / 46,631 成分（或实查现值）；东财 531 板块；3 概念差异已列
- [ ] 共性：三处 `admission: pending` 齐全；生产库未写（前后逐表指纹一致）；`src/` 除新增外零改动

---

## 八、依据链

`scripts/probe_pm082_data_sources.py` / `scripts/probe_pm083_sources.py`、`data/probe_pm082/result.json`、`data/probe_pm083/result_*.json`；台账 `PM-081`/`PM-082`/`PM-083`；`SL-009` L54/L57/L58/L59/L62、§五 P1/P5；`SL-010` §3.3 / §五；`DS-AR-008` C1；`DS-AR-012`（CNINFO 主脊）；`DS-DE-009`（F10 无公告日）；`01-红线与约束.md` L23/R1/R5；用户 2026-11-11 01:0x 指令。
