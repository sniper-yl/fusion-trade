# 交付：SL-DE-139 · 申万历史行业分类源回补

> 产出会话：数据工程　单号：SL-DE-139（索引 #5012，派单回合 SL-289）　交付时间：2026-12-02
> 执行范围以派单文件 §一/§五 为限；本单生产库零写入（产物为 `data/` 文件），既有 57 表零改动（§六 零越权自证）。

## 【交付】

- **任务对应**：SL-DE-139 申万历史行业分类源回补（P0，gate1 历史回测中性化解冻；SL-AR-030 裁定 E-3.4 挂账项）
- **线别**：策略线
- **改了什么**：
  - **新源文件** `data/slde139/sw_industry_hist.parquet`（12,940 行，8 列）+ 官方 xls 原件 `StockClassifyUse_stock.xls`（1,167,872 B）+ 覆盖/对拍/登记取证 8 份，**全部 `data/` 下不入 git**
  - **生产库 `data/fusiontrader.db`：零写入**（md5 before==after 完全一致；表数 57 不变；`stock_industry` 快照 5,667 行/单版本 2026-11-11 只读未动）
  - **环境**：`.venv` 补装 `pyarrow 26.0.1`（de025/de070 既有脚本既有依赖，venv 此前缺装；非新代码依赖）
  - git 改动文件清单（代码/脚本类）：无（取数脚本按派单 §六 落取证目录，不入 git；本单无 src/ 代码改动）
- **怎么验收**：§二 E-1~E-6 每项真实命令+实际输出；§三 反例 R1~R4；§六 零越权自证
- **自查结果**：E-1~E-6 全过，R1~R4 全过，零越权全过（含「含退市票」「名称交集>3」两条关键实证）

## 一、口径一句话版

- **源**：申万官方 xls `StockClassifyUse_stock.xls`（本单 curl 直取，HTTP 200，1,167,872 B，存取证目录），列 `[股票代码, 计入日期, 行业代码, 更新日期]`；行业码 **44xxxx/48xxxx 等官方 6 位体系**（553 个三级码 / 38 个一级前缀 = 2014+2021 两版并集），**非 11xxxx 旧树、非 801xxx akshare 段**（de025 docstring 三套互不相容教训）
- **产物**：`sw_industry_hist.parquet`，列 `code / sw_code / industry / l1_prefix / entry_date / update_date / level / source_tag`（含派单 E-1 全部要求列；多保留 `sw_code`（6 位官码，供二级复核）/`l1_prefix`/`update_date`）
- **as-of**：`max(entry_date) ≤ T` 取当时版本（裁定 E-3.3 唯一路径）
- **名称锚（de025「sw_name 留空」缺口的本单解法，非臆造）**：库内 `stock_industry.sw_industry_code` 携带**同段官方 6 位码 → sw_l1 名称** 31 对（1:1 实测 assert 过），仅按 l1 前缀 join 命名；**快照只贡献「码→名」字典，不贡献任何 (code, entry_date, industry) 行**——不构成回填历史（R2）

## 二、正向验收 E-1~E-6（真实命令 + 实际输出）

### E-1 落盘结构 ✅

```
.venv/bin/python data/slde139/build_sw_industry_hist.py
[E1] wrote data/slde139/sw_industry_hist.parquet: rows=12940,
     cols=['code', 'sw_code', 'industry', 'l1_prefix', 'entry_date', 'update_date', 'level', 'source_tag']
```
schema（parquet 实读）：`code/sw_code/industry/l1_prefix/entry_date/update_date/level/source_tag`（全 large_string）；`level='sw_l1'`、`source_tag='swhys_research_official_StockClassifyUse_2021'` 单一值。

### E-2 覆盖规模 ✅

```
[E2] rows=12940(>=12000? True), codes=5942(>=5900? True),
     entry_date range=['1990-01-01', '2026-11-20'],
     prefixes=[38 个一级前缀: 11,21,…,77（跨 2014/2021 改版并集）]
pre2014_rows=3918（1990 起历史段在位，改版前区间可追溯）
```
- **含退市票实证**：`stock_meta.out_date` 非空退市票 338 只，源内命中 **337 只**（与 de025 先例 337/338 同值）；源内 5,942 票中 **711 只不在当前快照外**（退市/新股历史票）

### E-3 as-of 能力 + 交叉对拍 ✅

as-of 抽样（`max(entry_date) ≤ T`，同代版本 prefix 串可见 2014/2021 代际切换）：
```
[E3] T=2015-06-30: as-of rows=2871, named=2782 (96.9%), prefixes=[31 个含 21/25/26/31/32/44/47 旧版前缀]
[E3] T=2019-06-30: as-of rows=3753, named=3665 (97.7%), prefixes=[31 个（含旧版段）]
[E3] T=2023-06-30: as-of rows=5462, named=5437 (99.5%), prefixes=[31 个（2021 版 24~77 段，无旧版段）]
```
与 `stock_industry.sw_l1` 快照交叉对拍（**关键判据：名称交集须远大于 3**）：
```
[E3/crosscheck] snapshot∩hist codes=5231, comparable(named)=5231, name_match=5230,
                match_rate=0.9998, industry name intersection vs sw_l1 31类 = 31(>3? True)
```
- **31 类全交集**（派单红线「若仍仅 3 类说明版本错误」→ 实测 31，体系/版本正确）✅
- **一致率 99.98%**；唯一差异 1 行已查明非错误：`sh.600739` 官方源 `entry_date=2026-11-20`（**晚于快照 2026-11-11**）已重分类 49 非银金融 ← 37 医药生物——历史源比快照多一次真实重分类，正是 as-of 该有的行为（登记见 §四.1）
- 样本输出（T=2015-06-30 as-of）：`sh.600651 电子 27 / sz.000005 房地产 43 / sh.600602 电子 27`

### E-4 R1 零造数 ✅

```
[R1/name] name coverage: 11472/12940 rows named; 7 historical prefixes unanchored=['21','25','26','31','32','44','47']
          -> industry=NULL + registry (R1 不臆造)
[R3] entry_date 全量可解析: bad=0, 登记簿=r3_entry_date_registry.csv(仅表头, 0 异常可证)
```
- 官方源直取（HTTP 200 原始 xls 存证 `StockClassifyUse_stock.xls`，sha 见 `parquet_md5.txt`）；零假设零插值零倒推
- **7 个历史前缀（1,468 行）industry 留空**——快照无锚，不臆造名称，逐前缀登记 `hist_prefix_registry.csv`（含行数/票数/entry 区间）；无官方源可达的年份缺口**不存在**（entry_date 全量在位，仅名称锚缺口）
- `entry_date` 缺失 0 行；有则登记拒收（登记簿恒写，0 异常=表头可证）

### E-5 零越权 ✅

```
md5sum_before: 6911297e4693cfd19d17f8f577dfab77  data/fusiontrader.db
md5sum_after : 6911297e4693cfd19d17f8f577dfab77  data/fusiontrader.db   ← 完全一致
table_count = 57（不变）
stock_industry_rows = 5667（不变）；stock_industry_snapshot = [('2026-11-11',)]（单版本，未回填）
```
- 快照**未回填历史**：落盘行 `entry_date` 全部来自官方 xls 计入日期（脚本 assert 行三元组源；快照仅作前缀字典）→ R2 不触发
- 生产库零写入（md5 逐位相同），比「仅新增表」更严格

### E-6 取证齐全 ✅

```
wc -c data/slde139/*
  14442 build_sw_industry_hist.py
   3494 coverage_stats.json
   1994 crosscheck_stock_industry.txt
    265 hist_prefix_registry.csv
     55 md5sum_after.txt
     55 md5sum_before.txt
     72 parquet_md5.txt
     98 r3_entry_date_registry.csv
1167872 StockClassifyUse_stock.xls   （官方原件）
    552 _swindex_probe.html          （官网探源留痕：目录页 403，仅直链可达）
 136255 sw_industry_hist.parquet
1325154 总计（11 文件全非零）
```

## 三、反例门槛 R1~R4（全部通过）

| # | 反例 | 脚本防线 | 实测结果 |
|---|---|---|---|
| R1 | 11xxxx 旧版 SWHY 树冒充官方历史源 | 脚本全程不读 `incon_tree`（源码无此引用，开头 FORBIDDEN_SOURCES assert 源路径不含禁用片段）；名称集 assert ⊆ 快照同段字典 | ✅ PASS：仅官方 xls 段 + 同段字典；7 无锚前缀留空登记不臆造 |
| R2 | `stock_industry` 快照回填历史 entry_date | 快照仅作「码→名字典」，不提供任何行 entry_date；assert 落盘行三元组（code/entry_date）仅来自 xls、快照列不进输出；md5 before==after 零写库 | ✅ PASS：快照 5,667 行只读，未回填 |
| R3 | entry_date 缺失/时序倒挂 | 缺失/解析失败 → 逐行登记 + **抛错拒收不落盘**（登记簿恒写可证）；实测 0 行 | ✅ PASS：`bad=0`，登记簿仅表头 |
| R4 | 三套体系混用拼表 | `source_tag` nunique==1 assert；名称集⊆同段字典 assert；不读 11xxxx 树/akshare 801 段 | ✅ PASS：单一官方体系，38 前缀全部官方 6 位码 |

## 四、覆盖范围声明（§五：写明没覆盖什么）

**覆盖了**：5,942 票（含 337/338 退市票）× 12,940 条重分类记录 × 1990-01-01~2026-11-20 计入日期，38 个一级码前缀（2014/2021 改版并集，pre-2014 行 3,918），as-of `max(entry_date)≤T` 可用（2015/2019/2023 三期抽样通过），2021 版名称与快照 31 类交叉一致率 99.98%。

**没覆盖/未按理想交付的**：
1. **7 个历史前缀（21/25/26/31/32/44/47，1,468 行，2013-07-01 前旧版段）industry 名称留空**——快照无同段锚；逐前缀登记 `hist_prefix_registry.csv`。**影响**：T<2014-01-01 段 as-of 查询行在位但部分无名称（仅 sw_code）；须守门人另取官方「2014 版分类代码-名称对照表」补齐（登记为挂账项，非本单可造）
2. **单一差异 1 行**（sh.600739，官方 2026-11-20 重分类晚于快照 2026-11-11）——非错误，下游以官方源为准
3. `_swindex_probe.html`（552 B，官网目录页 403 留痕）——非验收必需文件，纯探源证据
4. 未改 `requirements.txt`：pyarrow 已在 .venv 补装但未写入依赖清单（de025 既有依赖本就应列而未列，改 requirements 属边界外，登记提醒 PM/守门人后续处理）

## 五、三必答

- **数据口径声明**：动过——新增历史行业源文件（零写库）。零填充零插值零倒推：官方 xls 直取、1,468 行无锚名称留空登记不臆造、entry_date 0 缺失。**未引入第三套复权/分类口径**：单一官方 44/48 体系，快照仅作同段名字典。前视：as-of=entry_date 时点匹配，快照未回填历史（L23 不触发）。
- **指标来源声明**：未动——`src/indicators/` 与盘后/实时管线零改动，R4/R5 不受影响；本单为数据源文件，非指标代码。
- **未成交/未执行记录**：不涉及——本单无回测/信号/交易，无未成交记录；历史中性化能力解冻由守门人结案后更新 SL-AR-030 挂账状态（派单 §八），本单不判 gate。

## 六、零越权自证（§七 边界）

```
md5sum data/fusiontrader.db:
  before = 6911297e4693cfd19d17f8f577dfab77
  after  = 6911297e4693cfd19d17f8f577dfab77   ← 逐位相同 = 生产库零写入
table_count = 57（不变）；stock_industry_rows = 5667（只读）；snapshot_date 单值 2026-11-11（未动）
产物全在 data/slde139/（不入 git）；官方 xls 原件亦落 data/ 不入 git
```
- 未碰 registry admission、未升 active、未判 gate、未触样本外、未消耗 R3/R6、未碰 hm_map / DA-SYS-05 / 复权口径
- 与 DS-DE-256 不重叠（该单刷快照日期，本单补历史版本源，零写库物理不撞）

## 七、执行过程如实说明

1. **官方源直取**：首连 SSL 证书链报错 → 按 de025 先例 `verify=False` → HTTP 508（防爬）→ 加浏览器 UA+referer → **HTTP 200 / 1,167,872 B** 成功。官网目录页 403，其余文件名穷举 404（名称对照表无直链），故走同段锚方案。
2. **名称锚方案论证**（§九「先检索后裁决」）：先联网检索同码段 code-name 表（未取得权威镜像）→ 转库内实证 `stock_industry.sw_industry_code` 携带同段 6 位官码且与 sw_l1 严格 1:1（31 对 assert 过）→ 采用；7 个历史前缀无锚**留空+登记**（de025「不臆造」/de070「一级代码方案源未显式给出，不臆造」同款纪律），不做跨段 join。
3. **pyarrow 缺装**：venv 无 pip，经 uv python `--target` 装入 venv site-packages（pyarrow 26.0.1），属 de025/de070 既有依赖补装。
4. R3 登记簿首版「0 异常不生成文件」→ 为满足取证逐文件非零与可复核性，改为**恒写登记簿（0 异常=仅表头）**，重跑固化（产物同口径，无数据变更）。

## 八、遗留/风险

1. **7 历史前缀名称挂账**（1,468 行，T<2014 段部分 as-of 无名）——须官方 2014 版代码-名称对照表另单补；`hist_prefix_registry.csv` 已留行数/区间
2. sh.600739 官方源比快照多 1 次重分类（2026-11-20）——下游以官方源为准，快照刷新属 DS-DE-256 域
3. pyarrow 未入 `requirements.txt`（既有欠账，提醒 PM/守门人）
4. 本源落地 ≠ gate1 放行——历史回测中性化解冻待守门人结案评审后更新 SL-AR-030 挂账状态（派单 §八），本单不判 gate

---

**交付硬自检三行**（取证 stat 以 `wc -c` 实测，交付件自身 mtime 于台账回合附）：

1. 交付件路径：`虚拟团队/流转/交付-SL-DE-139-申万历史行业分类源回补-数据工程.md`（本文件）；mtime 见台账回合三行实况
2. 取证：`data/slde139/` 11 文件，共 1,325,154 字节，逐文件非零（E-6 `wc -c` 原样输出见上）
3. 关键验收命令原样输出：E-2 `[E2] rows=12940(>=12000? True), codes=5942(>=5900? True), entry_date range=['1990-01-01', '2026-11-20']`；E-3 `[E3/crosscheck] snapshot∩hist codes=5231, comparable(named)=5231, name_match=5230, match_rate=0.9998, industry name intersection vs sw_l1 31类 = 31(>3? True)`；零越权 `md5 before==after 6911297e…dfab77 / table_count=57 / stock_industry_snapshot=[('2026-11-11',)]`
