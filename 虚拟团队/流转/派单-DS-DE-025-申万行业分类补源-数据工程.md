# 派单 · DS-DE-025 · 申万行业分类补源（补 DS-DE-024 C 族缺口）

> 承接：数据工程 ｜ 类型：取数 + 解析 + 入库前暂存（admission: pending）｜ 线别：跨线
> 派发：PM（`PM-090`，用户 2026-11-11 01:5x「推进吧」） ｜ 台账回合预计：`DE-029`

## 一、背景（缺口溯源，不重开）

`DS-DE-024` C 族（行业分类）交付审查（`PM-089`）登记缺口：**`tdxhy.cfg` 申万列（col3）全空，`sw_code_covered=0`——本批本地源未取得申万个股级分类**。申万行业分类是业界标准（2021 版），须补。

**PM 已实测（R11，本回合，非转述）**：
- 申万官方 `https://www.swsresearch.com/swindex/pdf/SwClass2021/StockClassifyUse_stock.xls` → **HTTP 200，12,933 行**，列 `[股票代码, 计入日期, 行业代码, 更新日期]`（`verify=False` 绕过 SSL 证书链，证书问题非不可达）；样例 `000001` 1991-04-03 `440101` / 2014-02-21 `480101`。
- 该源为**个股行业分类变动历史**（含计入日期/更新日期），**非当前快照**——可作历史中性化（`DS-DE-024` C 族口径声明「行业为当前快照禁历史回测」在此族**解除**，若取此源）。
- **baostock `query_stock_industry` 仅证监会行业（5,562 票，`industryClassification=证监会行业分类`），不含申万**——此路不通，不作为候选。
- **akshare `stock_industry_clf_hist_sw` 同源同 SSL 证书失败**（须 `verify=False` 等价处理，脚本内处理）。

## 二、范围与产物（只到暂存，不写生产库）

| 项 | 内容 |
|---|---|
| 取数 | 申万官方 xls（`verify=False`）+ 解析 `[股票代码, 计入日期, 行业代码, 更新日期]` |
| 产物 | `data/tdx_parsed/C_industry/sw_industry_hist.parquet`（12,933 行 / 约 5,000+ 票，含申万行业代码 + 计入日期）|
| 归一化 | 股票代码归一（`000001`→`sz.000001`）、行业代码→申万三级名称（join 本地 `incon_tree.parquet` 申万段 `SWHY` 23/85/205，或申万代码表）|
| 覆盖率核验 | 与 `stock_meta` 5,563 票对拍覆盖率；与 `stock_industry.parquet`（C 族）交叉核对 |
| 暂存 | 全部标 `admission: pending`，不写生产库 |
| 脚本 | `scripts/de025_sw_industry.py`（新增，`src/` 零改动）|

## 三、硬约束

1. **只到暂存**，不写生产库（`stock_meta`/`stock_industry` 仅只读探查）。
2. **as-of 不造假**：行业归属按 `计入日期`（as-of），不把最新行业回填历史（禁前视/回填）。
3. **与 `DS-DE-024` C 族口径衔接**：C 族 `stock_industry.parquet`（通达信行业）保留；本单补**申万个股映射**（历史），两者并存、线别归属由守门人定。
4. **`verify=False` 仅限本官方源**（证书链问题，已实测 HTTP 200）；不得扩大到其他非既定渠道。
5. **断点/失败**：全量单文件，失败即报不静默。
6. 不改 `src/`；不判 gate；不恢复策略线；不自行宣布放行。

## 四、交付（四件）

1. `交付-DS-DE-025-…md`（mtime 晚于本派单，R11）；
2. 台账 `## 回合 DE-029`（落盘前 `grep -c "^## 回合 DE-029"`=0 查重）；
3. 指纹/行数逐表 + 覆盖率核验；
4. `admission: pending` 标记齐全。

## 五、PM 提示词（会话内，不落盘文件）

> 按派单取申万官方 xls（verify=False），解析 12,933 行个股行业分类历史；代码归一、申万行业码 join 本地申万树补全称；产物标 pending 落 data/tdx_parsed/C_industry/sw_industry_hist.parquet；as-of 按计入日期不回填；覆盖率与 stock_meta 对拍；交付四件（交付文件+DE-029+核验+pending）。
