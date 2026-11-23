# 交付 · DS-DE-135 · 免费源 L4 资金流探源（数据工程）

- 交付角色：数据工程
- 线别：系统线
- 单号：DS-DE-135
- 交付时间：2026-11-22T22:20+08:00
- 对照基准日：2026-11-20（最新交易日）

---

## 一、任务与边界冲突声明（必读）

派单原文要求：「抽样 50 票对比盘后 `post_close_daily_factors` 误差≤5%」。

**该要求不可执行，原因如下（实测坐实，非推测）：**

`post_close_daily_factors`（位于 `data/store_sys_realtime.db`）的 schema 为
`[code, trade_date, factor_json, price_caliber, factor_source, hist_rows, as_of,
ingested_at, audit_note, caliber_version]`，其中 `factor_json` 内 23 个因子全部为
价量因子：`ma_5/10/20/60, ma_bias_20, macd_dif/dea/hist, rsi_14,
boll_mid/upper/lower/width/pctb, dollar_volume_proxy, amount_ma5, amount_ratio,
vol_ma5, vol_ratio, flow_proxy, limit_up_flag, turnover_anomaly, limit_streak`。

**该表无任何资金流字段**（无 main_net_inflow / super_large_net_inflow /
large_net_inflow / medium / small 等）。唯一带 "flow" 字样的 `flow_proxy` 是价量
代理因子，不是真实资金流。

→ 「vs 盘后库误差≤5%」无盘后真值可对。**若强行以跨源对拍冒充「vs 盘后库≤5%达标」
即为 R1 造数。** 处置：改做「neodata vs westock」跨源对拍作为可行性佐证，并如实
标注边界冲突，**禁写「双源交叉验证通过」**（见禁写条款）。

---

## 二、逐源探测结果

### 源 A · akshare（上游=东财 push2his.eastmoney.com）

| 接口 | 状态 | 说明 |
| --- | --- | --- |
| `stock_individual_fund_flow` | **间歇不可达** | 本会话早段实测成功（600000 单票返回 120 日×13 字段）；本轮脚本连调 50 票全部 `ProxyError`，3 次重试均失败。上游 push2his 在本环境被针对性封锁 |
| `stock_fund_flow_big_deal` | 可用 | 返回沪深两市当日大单明细 5000 行×9 字段，但为全市场明细、非按票查询，覆盖有限 |
| `stock_main_fund_flow` | 不可达 | 上游同为 push2his，连调失败 |

### 源 B · 东财直连（push2.eastmoney.com）

| 接口 | 状态 | 说明 |
| --- | --- | --- |
| `/api/qt/stock/fflow/kline/get` | **不可达** | 裸连与走代理均 `RemoteDisconnected`，3 票全部失败 |

### 源 C · 新浪（hq.sinajs.cn）

| 接口 | 状态 | 说明 |
| --- | --- | --- |
| `hq.sinajs.cn/list=` | 可达但**无资金流** | 仅 33 字段 L1 报价（名称/开高低/最新/量额/五档），无主力/超大单/大单净流入等资金流字段，**不可作资金流源** |

### 源 D · MCP · neodata.fund_flow（腾讯金融科技 NeoData，上游=东财系）

- **状态：稳定可用**。50 票分 5 批全部成功，零失败。
- 字段：`main_net_inflow, main_inflow, main_outflow, main_outflow_ratio,
  retail_net_inflow/retail_inflow/retail_outflow, super_large_net_inflow,
  large_net_inflow`（另有大单/中单/小单明细、近 5/10/20 日累计等，按 output_fields 取）。
- 支持历史区间（start_date/end_date）、批量（≤10 票/批）。

### 源 E · MCP · westock.data_fund_flow（腾讯自选股，上游=东财系）

- **状态：稳定可用**。50 票单批全部成功，零失败。
- 字段：`MainNetFlow, JumboNetFlow(超大单), BlockNetFlow(大单), MidNetFlow(中单),
  SmallNetFlow(小单), MainInFlow, MainOutFlow, MainInflowCircRate,
  MainNetFlow5D/10D/20D, MainInflowRank` 等。

---

## 三、字段映射表

三方（akshare / neodata / westock）上游同为东财，字段语义一一对应：

| 项目字段（语义） | akshare 列名 | neodata 字段 | westock 字段 | 单位 |
| --- | --- | --- | --- | --- |
| 主力净流入 | 主力净流入-净额 | main_net_inflow | MainNetFlow | 元 |
| 主力净占比 | 主力净流入-净占比 | main_outflow_ratio* | MainInflowCircRate | % / 比率 |
| 超大单净流入 | 超大单净流入-净额 | super_large_net_inflow | JumboNetFlow | 元 |
| 大单净流入 | 大单净流入-净额 | large_net_inflow | BlockNetFlow | 元 |
| 中单净流入 | 中单净流入-净额 | (简化返回未含) | MidNetFlow | 元 |
| 小单净流入 | 小单净流入-净额 | (简化返回未含) | SmallNetFlow | 元 |
| 散户净流入 | (由主力反推) | retail_net_inflow | (由主力反推) | 元 |

注：akshare 当轮因封锁未取到 50 票，字段映射经会话早段 600000 单票成功返回确认。
\* neodata 主占比字段口径需实装时与架构核对（流出占比 vs 净占比）。

---

## 四、跨源对拍（可行性佐证，非 vs 盘后库）

抽样 50 票（来源：`stock_daily` 最新交易日 2026-11-20 实际成交，sh.600000~sh.600067），
对每个标的 3 个核心字段（主力/超大单/大单净流入）做 neodata vs westock 对拍。

- 总对拍项：150（50 票 × 3 字段）
- **PASS = 150（含 PASS_ZERO 4 项，即两源同为 0，如 600007/600051/600053/600054 超大单）**
- **MISMATCH = 0**
- 通过率 = 100.00%（相对误差阈值 5%）

三方吻合锚点（sh.600000，三源同上游）：主力净流入 akshare=130,613,536.69 /
neodata=130,613,536.69 / westock=130,613,537.00，相对误差 ~2.4e-9（仅取整差）。

> **R7 追加注记（DS-DE-137 · 2026-11-22）**：akshare=130,613,536.69 的来源时点说明——
> 该值系**会话早段 600000 单票成功返回**，当轮 50 票连调 0 成功（上游 push2his.eastmoney.com
> 被针对性封锁），当前**无法真实复现**。该值**非对拍主证据**（对拍为 neodata vs westock 150 项，
> 已独立复跑吻合）；DS-QA-066 §四 W-1 定性为**证据留痕瑕疵（非造假、不阻断）**，§八.4 建议注明
> 来源时点。已按 R1 不造数，仅作来源注记、未编造取证。详见 `cross_source_anchors.json` 的
> `akshare_provenance` 字段。

明细落盘：
- `data/dsde135/compare_neodata_vs_westock_50.csv`（150 行逐项）
- `data/dsde135/compare_summary.json`（汇总）
- `data/dsde135/cross_source_anchors.json`（三方锚点）
- `data/dsde135/dsde135_evidence.json`（探测原始记录）

**⚠️ 禁写声明**：本对拍两侧上游同为东财系，属**同源互证**，**不构成独立双源交叉验证**。
通过率 100% 仅证明「两个东财系通道返回一致」，不能证明数据真实性，也不满足派单
「vs 盘后库≤5%」的字面要求（后者因盘后库无资金流字段不可执行）。

---

## 五、可行性结论表（实装 / 盘后 / 放弃）

| 源 | 结论 | 依据 |
| --- | --- | --- |
| akshare.stock_individual_fund_flow | **放弃（作主源）/ 备用** | 上游 push2his 在本环境间歇封锁，50 票连调 0 成功；不可作稳定依赖。若封锁解除可作离线盘后批量补源 |
| akshare.stock_fund_flow_big_deal | **放弃** | 仅全市场大单明细、非按票、覆盖有限，无法支撑逐票资金流 |
| 东财直连 fflow.kline | **放弃** | 本环境直连被封锁，0 成功 |
| 新浪 hq.sinajs.cn | **放弃** | 无资金流字段，物理不可用 |
| MCP neodata.fund_flow | **实装（主源）** | 50 票零失败、字段完整、支持历史区间与批量、经 connector 通道不受本机代理封锁影响 |
| MCP westock.data_fund_flow | **实装（校验源/降级源）** | 50 票零失败、字段最全（含中/小单、5/10/20 日累计）；与 neodata 同上游，仅作一致性校验与降级，不作独立真理源 |

**推荐路径**：以 MCP neodata 为主源实装；westock 作校验/降级；akshare 与东财直连
待封锁解除后重新评估。**注意**：neodata 与 westock 同为东财上游，实装后对生产库的
价值取决于「是否引入真正的第二独立上游（非东财系）」——当前免费源探源未找到可用
的非东财系资金流源，此为**实质性缺口**，如实上报。

---

## 六、口径 / 指标 / 遗留声明（三必答）

- **数据口径声明**：本轮未改动任何数据清洗/填充逻辑，未写任何库。生产库业务表全程
  `mode=ro`；`store_sys_realtime.db` 只读；未改 `data_source_registry`。抽样 50 票数据
  仅落 `data/dsde135/` 证据目录，未入库。
- **指标来源声明**：本轮未动指标计算，未触发盘后/实时同步。`post_close_daily_factors`
  表结构未改。
- **未成交/未执行记录**：本轮为纯探源，无信号、无回测、无成交。
- **限速合规**：akshare 连调 sleep 0.6s；MCP 批量按每批≤10 票合规调用。
- **遗留/风险**：
  1. 派单「vs post_close_daily_factors≤5%」字面要求不可执行（该表无资金流字段），
     已如实标注并以跨源对拍替代，**未满足字面验收**，请 PM/架构裁定是否改写验收口径。
  2. 当前免费资金流源**全部东财系**（akshare/东财直连/neodata/westock），无独立第二上游；
     东财封锁时全链路失效。建议后续探源引入非东财系（如同花顺 iFinD 经 ifind-mcp、
     或交易所官方渠道），归后续单。
  3. 验收要求的 5% 误差在「vs 盘后库」口径下**未验证**（缺盘后真值）；跨源对拍的
     100% 仅同源互证，不得据此声称达标。
  4. neodata 主占比字段口径（流出占比 vs 净占比）待实装时与架构确认。

---

## 七、零写库证据

- 本轮所有写操作仅限 `data/dsde135/` 目录与 `scripts/dsde135_*.py`（3 个脚本）。
- 生产库 `data/fusiontrader.db`、实时库 `data/store_sys_realtime.db` 均以 `mode=ro` 访问。
- `data_source_registry` 未增行、未改 cover。
- 未写 `复核报告-*.md`（独立复核归测试/质量会话，R11）。
