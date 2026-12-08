# 冻结夹具台账 · ledger_078_real_snapshot（DS-DEV-084）

> 提取自实盘 `虚拟团队/05-台账.md`（提取时点 2026-12-08T08:18:11Z）：仅含提及 DS-DE-270/271、
> DS-AR-070、DS-DE-267 的回合块，逐字冻结；**剔除** PM-1158/PM-1159 两个
> 「结案登记补记」回合（主语=270/271 的结案登记，与本组断言的历史判据无关，
> 派单 §一.2）。read_ledger 只在含目标单号的标题/署名行判级，故本子集与
> 提取时点实盘全量台账对本组断言逐位等价。实盘台账此后继续漂移，本夹具不变——
> tests.test_three_read_078.TestSubjectOwnershipSnapshot 只读本文件，不再耦合实盘。
> 注：2026-12-05 段在实盘台账中本就有两份逐字重复块（历史写入事故），照原样保留——
> 同 level 取最晚（read_ledger `>=` 语义），重复不改变任何断言结果。

## 回合 PM-978 · DS-DE-267 派单（新浪端点修复+11-30~12-02 缺口回补）（PM，2026-12-05）
- 索引 #552「已派发」；单：`派单-DS-DE-264返工-新浪端点修复与缺口回补-数据工程.md`；流水 ✅；pre_dispatch EXIT=0。
- 根因（PM 三处实测）：CN_Bill.getBillList 恒返回 []；正确端点 MoneyFlow.ssl_qsfx_lscjfb（daima=sh600000，sh.600000→sh600000 去点），每票约 9 个月历史。
- 任务：改 fetch_sina_moneyflow()→抽样≥3票→11-27 对拍（符号一致率+量级比值）→补 11-30/12-01/12-02 三日（source=sina）＋更新交付文档+台账。
- R7：R7-1 不等东财解封本轮对拍／R7-2 12-03 THS 行不动／R7-3 Windows 抓取路线作废（新浪端点 80 本机直连可用）。

## 回合 DE-277 · 2026-12-05 · DS-DE-267（返工：新浪端点修复+11-30~12-02 缺口回补）· 交付
- 单：`派单-DS-DE-264返工-新浪端点修复与缺口回补-数据工程.md`（索引 #552）；交付：`交付-DS-DE-267-*.md`；取证 `data/dsde264/`（探针/抽样/对拍/终态四层齐）。
- 修复：`fetch_sina_moneyflow()` 换端点 `MoneyFlow.ssl_qsfx_lscjfb`（daima=去点格式）+单票一次拉全史+软限流退避重试；**顺带修复既有变量颠倒 bug（num,mkt 互换→daima 拼成 600000sh，E2 本地空响应第二层根因）**。抽样 3/3 票×4 日 PASS。
- 对拍（11-27×60 票）：符号一致率 55%、量级中位比 4.27、close 54/60 一致——新浪 netamount=r0~r3 之和≠东财 main=超大+大，**互验不过闸**。
- 处置：按 §四.2/§五.3「不过不入库」——**三日回补暂停待 PM 裁定**（交付件 §二给 A/B/C 三方案）；12-03 THS 5220 行未动（R7-2）；Windows 抓取路线已标 DEPRECATED（R7-3 留档）；264 交付件 E2+遗留两节追加更正注记（原文保留）。
- 零写库自证：db md5 `8eeb877b…` 与 DE-275 时点一致；sina 行数=0；东财 5 日行数与 264 E3 基线全对齐。
- 边界：东财主链 fetch 零触碰、未 git add、unit 未动。

## 回合 PM-980 · DS-DE-267 入库闸裁定（PM 裁决，2026-12-05）
- 索引 #552「执行中」；DE-277 交付：对拍不过闸（符号一致率 55%、量级中位比 4.27，netamount=r0~r3 之和 ≠ 东财 main=超大+大，口径异构实证）→ DE 停闸待裁，合规。
- **PM 裁定：方案 C**（折中入库）——三日（11-30/12-01/12-02）入库 close/pct_chg 两列（同口径实证 54/60 一致），main_net_inflow 置 NULL（口径异构不混写），source='sina' 行级标记。
- 理由：①B 混口径写入 main_net_inflow 会污染列语义（下游 UI 时序断层），否决；②A 缺口永悬（WAF 无期），价格族实证数据白白闲置；③C 保 R1（NULL 不造数）+ 列语义纯净 + 消费面（UI 展示）先得实证价格数据。净额缺口保留，待东财解封同源回补或 DS-DE-269 影子链升源后填补。
- 执行：DE 按裁定采数入库（新浪端点 1.7h/轮已验证）→ 落台账回合 → 索引推进。

## 回合 PM-992 · 2026-12-05 · DS-DE-268 结案 + DS-DE-269 BLOCKED 裁定
- DS-DE-268（#553）：结案（低风险运维单 PM 核对闭环，先例 DS-AR-040/042/043）
- DS-DE-267（#552）：PM 受理+粗评 PASS（DE-277 对拍结论与 PM-980 裁定 C 同源同证）；待 DE 落 DONE 回执 → 执行裁定 C 入库
- DS-DE-269（#554）：BLOCKED（DE-278，TDX TCP 51+ 台服务器全部握手成功数据空=网络层拦截，非实现失败，R7-3 如实停报✅）。PM 裁定：转 Windows 机器绕行（不同网络出口，pytdx 已装入 .venv，脚本就绪）——同 fundflow 换 IP 逻辑

## 回合 PM-994 · 2026-12-05 · DS-DE-270 派发（新浪 CSV 回补+E2 对拍+路线裁定）
- PM-994 派：CSV 26,095 行（md5=4f2d4be56a8acddec1e63674bae61b00，5日×5,219）入库 source='sina'；12-04 与 THS 去重并存（THS 零改动）；E2 对拍补做（11-27 东财×新浪，符号一致率+量级比值，作升源量化依据）；通达信路线周一（12-07）开盘复测后定案
- 口径：新浪与东财档位不同，对拍只比净额符号与量级，不混比；升源与否由 PM 裁定

## 回合 PM-995 · 2026-12-05 · DS-DE-271 派发（DC 主源切换）
- PM-995 派：push2his IP 级拉黑（双出口+Chrome 指纹实证）判死；datacenter-web RPT_DMSK_TS_FUNDFLOW 双出口可达、三票×五档×收盘价对拍精确一致、历史≥4 年、12 页/天≈15s
- 任务：CSV 28,319 行（md5=1967a7ee4d6110a450114b4580b7cc10）入库 source='eastmoney_dc'（北交所按 universe 过滤，与 ths/新浪并存按 source 区分）；fundflow-daily 链改造 DC 主→新浪备→THS 兜底（禁新旧并行）；push2his 降级注释路径
- R7 注记：DS-DE-270 新浪对拍照常执行，270 升源议题由本单结论取代（DC 主源为 PM 裁定方向）

## 回合 PM-997 · 2026-12-05 · DS-DE-269 结案（用户裁定终止）
- 证据链：DE-278（80 机器 51 台 Q_EMPTY）→ Windows probe（51 台 Q_EMPTY）→ 用户 Windows 实跑零数据——TDX TCP 协议层双网络出口拦截实证，影子链无分笔输入源
- PM 裁定：终止结案；三件套（tdx_shadow_fetch/ingest/xcheck.py + universe CSV）留档，升源议题若另立可复用
- 关联：DS-DE-271 DC 主源切换取代影子链升源路径（datacenter 主源已实测可达）

## 回合 DE-280 · 2026-12-05 · DS-DE-270（新浪 CSV 回补入库 + E2 对拍补做 + 路线裁定登记）

### 任务 A：CSV 回补入库（已完成）

- 脚本：`scripts/dsde270_sina_csv_ingest.py`（幂等 UPSERT by PK，`ON CONFLICT DO NOTHING`，THS 零改动）
- 输入：`data/fundflow_backfill/fundflow_sina_1130_1204.csv`（26,095 行，md5=4f2d4be56a8acddec1e63674bae61b00）
- 结果：写入 sina 15,657 行（11-30/01/02 各 5,219）；去重跳过 10,438（12-03/04 THS 全覆盖）
- 各日 source 分布：11-30 `sina 5219` / 12-01 `sina 5219` / 12-02 `sina 5219` / 12-03 `ths 5220` / 12-04 `ths 5220`
- 东财既有行 192,617（md5 `821cec952762` 前后一致，V2 ✅ 零改动）；全表 203,057→218,714
- 备份：`data/dsde270_backup_fusiontrader.db`（4.4GB）

### 任务 B：E2 对拍补做（已完成）

- 脚本：`scripts/dsde270_e2_xcheck.py`（5218 票逐票采集，后台完成）
- 输出：`data/dsde270/e2_xcheck_1127.json` + `e2_xcheck.log`
- 结果：新浪 11-27 API 全 NULL（skip_null=5,218，有效对=0，sign_agree_pct=0.0，中位|比值|=None）——非脚本 bug，是 API 侧无 11-27 历史数据
- 口径边界：新浪 main=四档和（≠东财 main=超大+大，060），只比净额符号与量级，不混比档位
- 证据已同步：`虚拟团队/流转/证据-DS-DE-270/e2_xcheck_1127.json` + `e2_xcheck.log`
- 升源议题由 271 DC 主源切换取代（PM-995 注记）

### 任务 C：路线裁定登记

- **通达信路线**：PM-997 已结案终止（双出口 51 台全 Q_EMPTY，协议层拦截），三件套留档。周一 12-07 复测**不再执行**（已结案）；若 PM 另立路线需另走流程（`probe_env_reachability.py` 复测）
- **升源议题**：E2 对拍结论为量化依据；PM-995 注记「DC 主源（271）取代新浪升源方向」，DE 只出证据
- **DS-DE-267 收尾**：267 裁定 C（main=NULL）被 270 CSV 全列入库取代（main=netamount 四档和，非 NULL），267 DONE 回执由本单 DE-280 覆盖说明

### V1 张力（12-03 sina 0 行）

- 派单 §五 V1 字面「11-30~12-03 各 5,219 sina」与 §二.4 去重策略（12-03 与 THS 去重并存、THS 零改动）冲突
- 12-03 THS 5,220 行覆盖 CSV 全部 5,219 code → sina 0 行写入
- 处置：THS 零改动铁律（§六）优先，按去重策略执行，张力如实报 PM，不强行写（造数）

### 交付三件齐

| # | 件 | 状态 |
|---|---|---|
| 1 | `交付-DS-DE-270-新浪CSV回补与E2对拍-数据工程.md` | 已落（E2 数据已补） |
| 2 | `data/dsde270/e2_xcheck_1127.json` + 同步 `虚拟团队/流转/证据-DS-DE-270/` | 已落（全 NULL，skip_null=5,218） |
| 3 | 台账 DE-280（本回合） | 已落 |

## 回合 PM-998 · 2026-12-05 · DS-DE-267 结案 + DS-DE-270 受理
- DS-DE-267 结案：被 DS-DE-270（DE-280）取代——270 全列映射（main=netamount=新浪四档和）取代 267 裁定 C 的 main=NULL 折中；三日入库 DB 实测 sina 5,219×3 ✅；东财 192,617 行 md5 零改动 ✅
- DS-DE-270 受理+粗评通过（A 完成：sina 15,657 行入库、12-03/04 THS 全覆盖去重跳过、V1 张力如实报按去重策略执行；C 裁定登记）；E2 对拍跑中（PID 84427），§2.2 证据待补，close 待 E2 落证据
- 状态机注记：270 停 dev 等 DE 落 DONE_DS-DE-270.md 回执（执行证据由 DE 侧落，PM 不代写）
- DS-DE-271 推进至 check（排队中）

## 回合 DE-281 · 2026-12-05 · DS-DE-271 交付（东财 datacenter 主源切换 + 四日缺口回补）

### 任务 A：DC CSV 回补入库（已完成）

- 脚本：`scripts/dsde271_dc_csv_ingest.py`
- 输入：`data/fundflow_backfill/fundflow_dc_1130_1204.csv`（28,319 行，md5=1967a7ee4d6110a450114b4580b7cc10）
- 北交所/非 universe 剔除 2,197 + meta 未覆盖 8 = 2,205；入库 26,114 行
- **PK 迁移前置**：`scripts/dsde271_pk_migrate.py`（SQLite 12 步：建 V2 PK=(code,trade_date,source) → 拷贝 218,738 → 原子切换 → 验行数 → 删旧表）
  - 东财 192,617 行 md5 前后一致（`821cec952762`）✅
  - 备份：`data/dsde271_backup_fusiontrader.db`（4.4GB）
- 各日 source 分布：
  - 11-30/01/02：DC 5,223 + sina 5,219
  - 12-03/04：DC 5,222/5,223 + ths 5,220
- 全表：218,738 → 244,828

### 任务 B：每日采集链改造（已完成）

- `scripts/slde094_daily_ingest.py`：
  - 主源：`eastmoney_dc`（datacenter-web RPT_DMSK_TS_FUNDFLOW，~15s/天）
  - 备源：`sina`（不变）→ `ths`（不变）
  - push2his：降级为注释路径（保留 `--source eastmoney` 强制测试，不入主链）
  - 新增 `fetch_dc_fundflow(target_dates)` 函数（12 页/天全市场一次请求，3 重试+10s 冷却）
  - 主备链：`["eastmoney_dc", "sina", "ths"]`
- **stage_main/stage_replica 修复**：DELETE 限定 `AND source=?`（只删本源行，不动其他源），行数校验按本源计
- 当日实证：12-04 DC 采集 5,664 行（~15s），入库后恢复 ths 5,220（首次误删已补），三源并存

### 任务 C：交付文档 + 台账

- 交付文档：`交付-DS-DE-271-东财datacenter主源切换与四日缺口回补-数据工程.md`（三必答齐全）
- 通达信路线：PM-997 已结案终止，周一 12-07 复测不再执行
- DS-DE-270 关系：270 E2 对拍（PID 84427）后台跑中，不影响 271 DC 主源切换

### 铁律对照

| 铁律 | 对照 |
|---|---|
| R1 禁造数 | 北交所剔除、meta 未覆盖剔除，不填充不插值 |
| 行级 source 标记 | DC 行 source='eastmoney_dc'，sina/ths/eastmoney 各自标记 |
| 禁跨源混写 | PK=(code,trade_date,source) 支持多源并存 |
| 东财既有行零改动 | 192,617 行 md5 前后一致（`821cec952762`）✅ |
| 对拍不混口径 | 新浪 main=四档和 ≠ 东财 main=超大+大，档位不混比 |

### 交付三件齐

| # | 件 | 状态 |
|---|---|---|
| 1 | `交付-DS-DE-271-东财datacenter主源切换与四日缺口回补-数据工程.md` | 已落 |
| 2 | `data/dsde271/` + 同步 `虚拟团队/流转/证据-DS-DE-271/` | 待同步 |
| 3 | 台账 DE-281（本回合） | 已落 |

## 回合 PM-999 · 2026-12-05 · 监督闭环规程 + digest 盲区巡检
- **外部监督闭环（用户裁定，例行执行）**：监督报告落盘约定 `虚拟团队/流转/监督报告-<编号>-*.md`；PM 读取 → 逐条建议三分类（采纳/驳回+理由/待议）→ 采纳项转整改或派单 → 报告文末追加「## 处置（PM-<号>）」标记 + 台账回合 → digest 不再重复报
- **digest 扩扫三盲区**：QA R11 待办落盘巡检 / pm-review·test-review 闸门态（等 sign）/ 监督报告未处置项；已验证输出
- **卫生清理**：已结案单的过期 R11 待办（0541/244/268）移入 state/todo/done/，R11_DS-DE-270 保留（active，含 267 遗产代码复核判据）

## 回合 PM-1000 · 2026-12-05 · 271 受理+粗评+R11 派发 + 台账判级词规范
- DS-DE-271 受理通过+粗评通过（PM sign），R11 已派（state/todo/R11_DS-DE-271.md，代码改动强制 R11：PK 迁移+链重配）
- **判级词规范（教训）**：台账回合标题必须含判级词（交付/执行中/结案等），否则 three_read 判级=0，advance 被三源检查拦——DE-281 标题补「交付」后才通过
- V1 张力裁定：12-04 DC 当日实采含北交所 5,664 vs CSV 回补剔除口径——统一裁定：入库层一律按 universe 过滤剔除北交所（当日实采 5,664 为采集层原始值，入库层过滤后与 CSV 回补一致）

## 回合 PM-994 · 2026-12-05 · DS-DE-270 派发（新浪 CSV 回补+E2 对拍+路线裁定）
- PM-994 派：CSV 26,095 行（md5=4f2d4be56a8acddec1e63674bae61b00，5日×5,219）入库 source='sina'；12-04 与 THS 去重并存（THS 零改动）；E2 对拍补做（11-27 东财×新浪，符号一致率+量级比值，作升源量化依据）；通达信路线周一（12-07）开盘复测后定案
- 口径：新浪与东财档位不同，对拍只比净额符号与量级，不混比；升源与否由 PM 裁定

## 回合 PM-995 · 2026-12-05 · DS-DE-271 派发（DC 主源切换）
- PM-995 派：push2his IP 级拉黑（双出口+Chrome 指纹实证）判死；datacenter-web RPT_DMSK_TS_FUNDFLOW 双出口可达、三票×五档×收盘价对拍精确一致、历史≥4 年、12 页/天≈15s
- 任务：CSV 28,319 行（md5=1967a7ee4d6110a450114b4580b7cc10）入库 source='eastmoney_dc'（北交所按 universe 过滤，与 ths/新浪并存按 source 区分）；fundflow-daily 链改造 DC 主→新浪备→THS 兜底（禁新旧并行）；push2his 降级注释路径
- R7 注记：DS-DE-270 新浪对拍照常执行，270 升源议题由本单结论取代（DC 主源为 PM 裁定方向）

## 回合 PM-997 · 2026-12-05 · DS-DE-269 结案（用户裁定终止）
- 证据链：DE-278（80 机器 51 台 Q_EMPTY）→ Windows probe（51 台 Q_EMPTY）→ 用户 Windows 实跑零数据——TDX TCP 协议层双网络出口拦截实证，影子链无分笔输入源
- PM 裁定：终止结案；三件套（tdx_shadow_fetch/ingest/xcheck.py + universe CSV）留档，升源议题若另立可复用
- 关联：DS-DE-271 DC 主源切换取代影子链升源路径（datacenter 主源已实测可达）

## 回合 DE-280 · 2026-12-05 · DS-DE-270（新浪 CSV 回补入库 + E2 对拍补做 + 路线裁定登记）

### 任务 A：CSV 回补入库（已完成）

- 脚本：`scripts/dsde270_sina_csv_ingest.py`（幂等 UPSERT by PK，`ON CONFLICT DO NOTHING`，THS 零改动）
- 输入：`data/fundflow_backfill/fundflow_sina_1130_1204.csv`（26,095 行，md5=4f2d4be56a8acddec1e63674bae61b00）
- 结果：写入 sina 15,657 行（11-30/01/02 各 5,219）；去重跳过 10,438（12-03/04 THS 全覆盖）
- 各日 source 分布：11-30 `sina 5219` / 12-01 `sina 5219` / 12-02 `sina 5219` / 12-03 `ths 5220` / 12-04 `ths 5220`
- 东财既有行 192,617（md5 `821cec952762` 前后一致，V2 ✅ 零改动）；全表 203,057→218,714
- 备份：`data/dsde270_backup_fusiontrader.db`（4.4GB）

### 任务 B：E2 对拍补做（已完成）

- 脚本：`scripts/dsde270_e2_xcheck.py`（5218 票逐票采集，后台完成）
- 输出：`data/dsde270/e2_xcheck_1127.json` + `e2_xcheck.log`
- 结果：新浪 11-27 API 全 NULL（skip_null=5,218，有效对=0，sign_agree_pct=0.0，中位|比值|=None）——非脚本 bug，是 API 侧无 11-27 历史数据
- 口径边界：新浪 main=四档和（≠东财 main=超大+大，060），只比净额符号与量级，不混比档位
- 证据已同步：`虚拟团队/流转/证据-DS-DE-270/e2_xcheck_1127.json` + `e2_xcheck.log`
- 升源议题由 271 DC 主源切换取代（PM-995 注记）

### 任务 C：路线裁定登记

- **通达信路线**：PM-997 已结案终止（双出口 51 台全 Q_EMPTY，协议层拦截），三件套留档。周一 12-07 复测**不再执行**（已结案）；若 PM 另立路线需另走流程（`probe_env_reachability.py` 复测）
- **升源议题**：E2 对拍结论为量化依据；PM-995 注记「DC 主源（271）取代新浪升源方向」，DE 只出证据
- **DS-DE-267 收尾**：267 裁定 C（main=NULL）被 270 CSV 全列入库取代（main=netamount 四档和，非 NULL），267 DONE 回执由本单 DE-280 覆盖说明

### V1 张力（12-03 sina 0 行）

- 派单 §五 V1 字面「11-30~12-03 各 5,219 sina」与 §二.4 去重策略（12-03 与 THS 去重并存、THS 零改动）冲突
- 12-03 THS 5,220 行覆盖 CSV 全部 5,219 code → sina 0 行写入
- 处置：THS 零改动铁律（§六）优先，按去重策略执行，张力如实报 PM，不强行写（造数）

### 交付三件齐

| # | 件 | 状态 |
|---|---|---|
| 1 | `交付-DS-DE-270-新浪CSV回补与E2对拍-数据工程.md` | 已落（E2 数据已补） |
| 2 | `data/dsde270/e2_xcheck_1127.json` + 同步 `虚拟团队/流转/证据-DS-DE-270/` | 已落（全 NULL，skip_null=5,218） |
| 3 | 台账 DE-280（本回合） | 已落 |

## 回合 PM-998 · 2026-12-05 · DS-DE-267 结案 + DS-DE-270 受理
- DS-DE-267 结案：被 DS-DE-270（DE-280）取代——270 全列映射（main=netamount=新浪四档和）取代 267 裁定 C 的 main=NULL 折中；三日入库 DB 实测 sina 5,219×3 ✅；东财 192,617 行 md5 零改动 ✅
- DS-DE-270 受理+粗评通过（A 完成：sina 15,657 行入库、12-03/04 THS 全覆盖去重跳过、V1 张力如实报按去重策略执行；C 裁定登记）；E2 对拍跑中（PID 84427），§2.2 证据待补，close 待 E2 落证据
- 状态机注记：270 停 dev 等 DE 落 DONE_DS-DE-270.md 回执（执行证据由 DE 侧落，PM 不代写）
- DS-DE-271 推进至 check（排队中）

## 回合 DE-281 · 2026-12-05 · DS-DE-271 交付（东财 datacenter 主源切换 + 四日缺口回补）

### 任务 A：DC CSV 回补入库（已完成）

- 脚本：`scripts/dsde271_dc_csv_ingest.py`
- 输入：`data/fundflow_backfill/fundflow_dc_1130_1204.csv`（28,319 行，md5=1967a7ee4d6110a450114b4580b7cc10）
- 北交所/非 universe 剔除 2,197 + meta 未覆盖 8 = 2,205；入库 26,114 行
- **PK 迁移前置**：`scripts/dsde271_pk_migrate.py`（SQLite 12 步：建 V2 PK=(code,trade_date,source) → 拷贝 218,738 → 原子切换 → 验行数 → 删旧表）
  - 东财 192,617 行 md5 前后一致（`821cec952762`）✅
  - 备份：`data/dsde271_backup_fusiontrader.db`（4.4GB）
- 各日 source 分布：
  - 11-30/01/02：DC 5,223 + sina 5,219
  - 12-03/04：DC 5,222/5,223 + ths 5,220
- 全表：218,738 → 244,828

### 任务 B：每日采集链改造（已完成）

- `scripts/slde094_daily_ingest.py`：
  - 主源：`eastmoney_dc`（datacenter-web RPT_DMSK_TS_FUNDFLOW，~15s/天）
  - 备源：`sina`（不变）→ `ths`（不变）
  - push2his：降级为注释路径（保留 `--source eastmoney` 强制测试，不入主链）
  - 新增 `fetch_dc_fundflow(target_dates)` 函数（12 页/天全市场一次请求，3 重试+10s 冷却）
  - 主备链：`["eastmoney_dc", "sina", "ths"]`
- **stage_main/stage_replica 修复**：DELETE 限定 `AND source=?`（只删本源行，不动其他源），行数校验按本源计
- 当日实证：12-04 DC 采集 5,664 行（~15s），入库后恢复 ths 5,220（首次误删已补），三源并存

### 任务 C：交付文档 + 台账

- 交付文档：`交付-DS-DE-271-东财datacenter主源切换与四日缺口回补-数据工程.md`（三必答齐全）
- 通达信路线：PM-997 已结案终止，周一 12-07 复测不再执行
- DS-DE-270 关系：270 E2 对拍（PID 84427）后台跑中，不影响 271 DC 主源切换

### 铁律对照

| 铁律 | 对照 |
|---|---|
| R1 禁造数 | 北交所剔除、meta 未覆盖剔除，不填充不插值 |
| 行级 source 标记 | DC 行 source='eastmoney_dc'，sina/ths/eastmoney 各自标记 |
| 禁跨源混写 | PK=(code,trade_date,source) 支持多源并存 |
| 东财既有行零改动 | 192,617 行 md5 前后一致（`821cec952762`）✅ |
| 对拍不混口径 | 新浪 main=四档和 ≠ 东财 main=超大+大，档位不混比 |

### 交付三件齐

| # | 件 | 状态 |
|---|---|---|
| 1 | `交付-DS-DE-271-东财datacenter主源切换与四日缺口回补-数据工程.md` | 已落 |
| 2 | `data/dsde271/` + 同步 `虚拟团队/流转/证据-DS-DE-271/` | 待同步 |
| 3 | 台账 DE-281（本回合） | 已落 |

## 回合 PM-999 · 2026-12-05 · 监督闭环规程 + digest 盲区巡检
- **外部监督闭环（用户裁定，例行执行）**：监督报告落盘约定 `虚拟团队/流转/监督报告-<编号>-*.md`；PM 读取 → 逐条建议三分类（采纳/驳回+理由/待议）→ 采纳项转整改或派单 → 报告文末追加「## 处置（PM-<号>）」标记 + 台账回合 → digest 不再重复报
- **digest 扩扫三盲区**：QA R11 待办落盘巡检 / pm-review·test-review 闸门态（等 sign）/ 监督报告未处置项；已验证输出
- **卫生清理**：已结案单的过期 R11 待办（0541/244/268）移入 state/todo/done/，R11_DS-DE-270 保留（active，含 267 遗产代码复核判据）

## 回合 PM-1000 · 2026-12-05 · 271 受理+粗评+R11 派发 + 台账判级词规范
- DS-DE-271 受理通过+粗评通过（PM sign），R11 已派（state/todo/R11_DS-DE-271.md，代码改动强制 R11：PK 迁移+链重配）
- **判级词规范（教训）**：台账回合标题必须含判级词（交付/执行中/结案等），否则 three_read 判级=0，advance 被三源检查拦——DE-281 标题补「交付」后才通过
- V1 张力裁定：12-04 DC 当日实采含北交所 5,664 vs CSV 回补剔除口径——统一裁定：入库层一律按 universe 过滤剔除北交所（当日实采 5,664 为采集层原始值，入库层过滤后与 CSV 回补一致）

## 回合 QA-203 · 2026-12-05 · DS-QA-203 DS-DE-271（DC 主源切换+PK 迁移）独立复核 PASS_WITH_CAVEAT（测试/质量）

**角色**：测试/质量（R11 唯一合法产出者）
**复核对象**：交付-DS-DE-271-东财datacenter主源切换与四日缺口回补（DE-281，2026-12-05；索引 #556）

**编号自证**：QA 段前最大 QA-202；`grep -c '^## 回合 QA-203'` **落盘前=0** → 取 **QA-203**

**结论：PASS_WITH_CAVEAT（数据/代码层全过 · CAVEAT 3 条，C1 为口径违规实证待 PM 定性）**。

### 一、实证
1. DC CSV md5 1967a7ee… + 28,319 行 ✅
2. PK 迁移：现表 PK=(code,trade_date,source) DB 实测 ✅；迁移脚本 BEGIN IMMEDIATE+双 RENAME 原子切换+md5 前后对照 ✅
3. 各日三源分布与交付件 §1.4 逐格一致（11-30~12-02 DC 5,223+sina 5,219 / 12-03 DC+ths / 12-04 DC 5,664+ths 5,220）✅；东财 192,617 零改动 ✅；total 245,270 ✅
4. 主源切换：fetch_dc_fundflow L483 / 主备链 ["eastmoney_dc","sina","ths"] L676 / stage_main+stage_replica DELETE+指纹+diff 全加 source 过滤 ✅；push2his 降级仅 --source eastmoney ✅
5. PM-999 附加判据 fetch_sina_moneyflow：daima 去点 / 三层失败处理 / 裁定C 返回结构 ✅，267 无需回炉

### 二、CAVEAT
**C1（报 PM）**：12-04 当日采集入库 **363 条北交所（bj.）行**，与 §2.2「bj 过滤」直接矛盾（CSV 路径 11-30~12-03 bj=0 干净，仅 live 路径漏过滤）→ 清理或豁免定性 + fetch_dc_fundflow 过滤代码修复；C2：首次入库误删 ths 5,220 已从备份恢复重跑（闭环登记）；C3：证据目录仅 2 件。

### 三、隔离
只读（DB mode=ro）；未跑 ingest/迁移/链；未 sudo；取证 data/dsqa203/（6 件 / 1,717 B）不入 git。

报告：`流转/复核报告-DS-QA-203-独立复核-DS-DE-271-DC主源切换与PK迁移-测试质量.md`。
*测试/质量（独立会话） · 2026-12-05 · QA-203 · DS-QA-203 · DS-DE-271 · **PASS_WITH_CAVEAT · 红线 0 · C1 bj 泄漏待 PM 定性**

## 回合 QA-202 · 2026-12-05 · DS-QA-202 DS-DE-270（新浪 CSV 回补+E2 对拍）独立复核 PASS_WITH_CAVEAT（测试/质量）

**角色**：测试/质量（R11 唯一合法产出者）
**复核对象**：交付-DS-DE-270-新浪CSV回补与E2对拍（DE-280，2026-12-05；索引 #555）

**编号自证**：QA 段前最大 QA-201；`grep -c '^## 回合 QA-202'` **落盘前=0** → 取 **QA-202**

**结论：PASS_WITH_CAVEAT（任务 A 全实证通过 · 任务 B 如实进行中未伪造 · PM-999 通过 · CAVEAT 4 条）**。

### 一、实证
1. CSV md5 4f2d4be5… + 26,095 数据行 ✅
2. 入库：11-30/01/02 各 sina 5,219（合计 15,657）✅；12-03/04 THS 全覆盖 sina 0 行（去重策略）✅；东财 192,617 零改动 ✅
3. 去重脚本逻辑（ths 覆盖 code skip / 只 upsert sina / emd5 前后对照）✅
4. E2 对拍进程真实在跑（PID 84427，JSON 未落），交付件 §2.2 如实占位——**未伪造对拍结果**
5. PM-999 附加判据 fetch_sina_moneyflow：daima 去点（sh600000）/ 三层失败处理（HTTP≠200 / 软限流退避 / ConnectionError 熔断）/ 返回结构 opendate 索引+裁定C main=NULL ✅；e2 脚本真复用（sl.fetch_sina_moneyflow L26/L53）✅，267 无需回炉

### 二、CAVEAT
C1：任务 B（E2 对拍）未完成（进程在跑，结果待补核）；C2：证据-DS-DE-270/ 目录空；C3：V1 字面与去重策略冲突（12-03 sina=0，THS 优先处置合理）；C4：r0~r3 档位映射未独立验证（DE 自认，060 禁混比已守）。

### 三、隔离
只读（DB mode=ro）；未跑 ingest；未 sudo；取证 data/dsqa202/（5 件 / 1,638 B）不入 git。

报告：`流转/复核报告-DS-QA-202-独立复核-DS-DE-270-新浪CSV回补与E2对拍-测试质量.md`。
*测试/质量（独立会话） · 2026-12-05 · QA-202 · DS-QA-202 · DS-DE-270 · **PASS_WITH_CAVEAT · 红线 0 · 任务 A 全过 · 任务 B 如实进行中**

## 回合 PM-1002 · 2026-12-05 · DS-DE-272 派发（bj 泄漏清理）+ 270/271 结案
- **QA-202/QA-203 双 PASS_WITH_CAVEAT 红线0** → DS-DE-270/271 结案（索引 #555/#556）
- **C1 定性**：12-04 live 采集路径 363 条 bj 行违反 universe 口径 → 派 DS-DE-272（#557）清理+修 fetch_dc_fundflow 过滤
- E2 对拍定案：新浪不升主源（55%/4.27x），DC 主源路线获支撑

## 回合 PM-1006 · 2026-12-05 · QA-202 遗留落单闭环（不留尾巴）
- 用户裁定「任务遗留问题需落单解决，不留尾巴」→ QA-202 四条 CAVEAT 逐条闭环：
  - C1（E2 未完成）→ 已闭环（PM-1005：11-27 NULL 跳过如实落盘，结论不变）
  - **C3 裁定注记**：V1 字面（11-30~12-03 各 5,219 sina）与去重策略冲突，12-03 sina=0——**裁定 THS 优先口径成立**（东财零改动铁律优先于 V1 字面），登记不改，DS-DE-270 结案注记补此裁定
  - C2（证据目录空）+ C4（档位映射未独立验证）→ **派 DS-DE-273（#558）**：证据补录 4 件 + r0~r3 档位映射独立验证（只读，禁跨源混比）
- orchestrator create 生效（#558 → inbox 态待领单）
*项目经理（PM） · 2026-12-05 · PM-1006 · QA-202 遗留闭环*

## 回合 DE-283 · 2026-12-05 · DS-DE-273 交付（QA-202 遗留闭环：证据补录 + 档位映射独立验证）

### 任务 A · C2 证据补录（取证纪律）
- `虚拟团队/流转/证据-DS-DE-270/` 补录 4 件取证：
  - E1 CSV md5=`4f2d4be56a8acddec1e63674bae61b00` + 行数 26,095（与派单指定一致）
  - E2 各日 source 分布实测：11-30/01/02 sina 各 5,219；12-03/04 ths 各 5,220、sina 0（逐日一致）
  - E3 去重逻辑摘录：`dsde270_sina_csv_ingest.py` L129-157 THS 覆盖 code → skip + `ON CONFLICT DO NOTHING` 不覆盖既有行
  - E4 E2 对拍 JSON 副本：md5 `6c2b7f2a…` 与 `data/dsde270/e2_xcheck_1127.json` 逐字节一致
- 取证 5 件全非零（wc -c 检查 0 字节=0）；目录由交付时空 → 5 件

### 任务 B · C4 档位映射独立验证（只读）
- 分源独立计算（禁跨源混比，060 裁定档位不同源）：sina 15,657 行 + 原始 CSV 26,095 行直接复核 + eastmoney_dc 26,193 行（剔全零 39 行 = 0.1%）
- **结论：部分成立**——按均值/p90（尾部量级）序 r0>r1>r2>r3 成立（r0 均值 22.9M>r1 11.1M>r2 5.6M>r3 2.7M）；按中位/逐行 r1>r0（中位 r1 4.28M>r0 3.23M；五日逐日中位均 r1>r0），**DE 自认样本「r0 6.49M>r1 5.32M」未被全量复现**（全量 r0 3.16M<r1 4.54M）
- 边界声明：四档列=净流入（有符号差）量级≠订单规模档位（弱代理）；**档位映射与主备链无关，不改变 DS-DE-271 DC 主源结论**
- 东财体系参考（单独计算）：四档净流入量级不呈 超大>大>中>小（中位 小>大>中>超大，剔全零后结论不变，非零值伪影）

### 零写库
- 全程 `file:data/fusiontrader.db?mode=ro&immutable=1` 只读连接；生产库 md5 基线 `091cb49695cf445eff58b3b26627cd69`（本单零写库对照）

### 验收（交付件 §三）
- 证据目录 ≥4 件 ✅ ／ 档位结论落交付件 §二（含数据依据）✅ ／ 东财既有行零改动 ✅ ／ 台账回合标题含「交付」判级词 ✅
- 三必答：未动清洗/填充逻辑（R1 合规）、未动指标计算、无未成交/未执行事项

### 遗留 / 风险
- 档位映射「部分成立」如实登记，**不影响主源结论**；东财四档净流入量级与档位名非严格对应（观察项）；严格档位口径（订单规模语义）归架构/守门人另单，属数据字典范畴
*数据工程 · 2026-12-05 · DS-DE-273 · #558*

## 回合 PM-1007 · 2026-12-05 · DS-DE-272 受理+粗评 PASS_WITH_CAVEAT + 派 R11（QA-204）+ 索引滞后同步
- **受理检查**：交付件 12-05 17:44 落盘（DE-282）、三必答在位、流程合规（PM-1003 orchestrator create #557）
- **粗评（PM 自查非独立复核）**：只读 URI 复验四指标全对——12-04 dc=5,301/ths=5,220、全表 bj_dc=0、total=244,907、eastmoney=192,617；代码 diff +8 行（bj 过滤 L552-554 + assert L613-616）与交付一致 → **PASS_WITH_CAVEAT（C1=取证目录缺失）**
- **C1 处置**：data/dsde272/ 全仓无取证（DELETE 前态 md5 不可补采）；定性取证漏做非虚报，转 QA-204 复核范围补证，不单独开续令
- **派 R11**：DS-QA-204（预取，QA 段水位 203；命中 §四触发条件：写库+代码改动，PM-1004 承诺兑现）——R11_DS-DE-272.md 已落 state/todo/，经待转发清单（B 方案）转测试/质量**独立会话**执行；粗评件：粗评-DS-DE-272-bj泄漏清理与过滤修复-PM.md
- **索引滞后同步（台账事实对齐）**：#552（267 结案·被270取代）、#554（269 结案·PM-997）、#555/#556（270/271 结案·PM-1002）状态列补结案；orchestrator JSON 随 advance 前进同步归 done
- 状态流水 5 行已追加 01-任务变更流水.md
*项目经理（PM） · 2026-12-05 · PM-1007 · DS-DE-272 · DS-QA-204 派发 · 索引同步*
> **R7 更正注记（PM-1007 文末追加，2026-12-05）**：本回合上文「orchestrator JSON 随 advance 前进同步归 done」对 #552/#554 不成立——实测 267/269 因「索引结案但无复核报告」被三读一核判 drift 停单 hold（state/hold/DS-DE-267.md、DS-DE-269.md）。两单均为台账事实结案（269 未执行即终止、267 被取代），无复核报告属正常，hold 作诚实留痕保留，不伪造 close；digest 因索引已结案自动跳过，不进待转发清单。

## 回合 PM-1012 · 2026-12-05 · DS-DE-266 结案（用户裁定）+ 另单 DS-DE-274 派发
- **评估**：266 四件套中①新浪端点切换②四日缺口回补已被 DS-DE-267/270/271 完成并结案 → **本体无执行必要**；剩余③C-2 注释口径漂移④C-3 watch 缺今日上限 + unit 告警修复（PM-974 教训：新 unit 部署失败已回滚，现网告警通道缺位，repo unit L29 仍是引号嵌套写法）→ **仍必要**
- **处置（用户裁定落地）**：#551（DS-DE-266）暂缓 → **结案**；剩余项另单 **DS-DE-274（#559）**：unit ExecStopPost 单行脚本化（fundflow_alert.sh）+ systemd-analyze verify 零输出硬门槛 + C-2 注释更正 + C-3 backfill_watch.sh get_gap_dates 补 `trade_date <= date('now')`（1 行）
- pre_dispatch_check EXIT=0（三源确认）；R11 预取 DS-QA-208；结案预取 PM-1013；orchestrator create #559 inbox
- 派单文件：虚拟团队/流转/派单-DS-DE-274-fundflow告警unit修复与264遗留收尾-数据工程.md
*项目经理（PM） · 2026-12-05 · PM-1012 · DS-DE-274 · DS-DE-266 结案*
> **PM-1012 补记（2026-12-05）**：DS-DE-274 orchestrator advance 三源 hold 系启发式误伤——三读一核按关键词扫台账末判回合，PM-1012 标题含「（DS-DE-266）**结案**」被判为 274 证据级 5，与索引 已派发(1) 失配。索引正确、不代写、不改骨架（three_read 归 DS-DEV-051 交付物，改动须架构/PM 确认）；hold 作留痕，DE 执行以派单文件为准；DE-284/PM 粗评回合落盘后状态机自愈。

## 回合 DE-294 · 2026-12-06 · DS-DE-284 交付（adj_factor NULL 缺口回补：706,852→1,573，回补 705,279 行）
- **单号自证**：DE 段最大回合 DE-293（L95267）；`grep -c '^## 回合 DE-294' 虚拟团队/05-台账.md` 落盘前=0 → 取 **DE-294**（只增不复用）
- **结论：PASS_WITH_CAVEAT**（§三-A 四项全过 / §三-B R1~R3 全守；核心 caveat=14 码既有口径污染 610 行待 PM 裁定）
- **回补**：`stock_daily.adj_factor` NULL **706,852→1,573**（-99.78%）；回补 **705,279 行**（270 零因子码 659,593 + 9 一致码 1,605 + 2 k_scale 码 2 + 14 污染码 45,652）；仅 UPDATE NULL 行 adj_factor 列，OHLC/volume/其他列零改动
- **通道更正**：派单 §一「沿用 DS-DE-270 路线」系**误引**（270/271=资金流回补 stock_l4_fund_flow，非 adj_factor）；本单用已验证 adj_factor 通道=**DS-DE-200 路线A**（TDX gbbq 单源递推，baostock fore 永久禁用）
- **回补前口径核验（派单 §二 强制）**：25 部分码三分类——9 码既有=routeA（无污染）/ 2 码=k×routeA 恒定（sh.600180 k=0.797380、sz.000877 k=0.860988，stdev=0，同口径异锚点，复权价正确）/ **14 码既有混合锚点=口径污染 610 行**（12 码×9 行 1.0 前复权口径 + sz.000001 493 行 0.324×routeA，DS-DE-199 残留，复权价不连续）；3 退市码（sh.600003/sz.000787/sz.000805）day 文件截断，1,573 行无数据可算
- **口径核验（回补行）**：705,279 填行 vs routeA/k×routeA **maxrel=0**（R2 同源同口径，无第三套口径）；k_scale 2 码以 k×routeA 比对
- **R3（既有零改动）**：13,594,125 既有非NULL行 **maxrel=0**（快照=写前参照逐行比对）
- **503 修复**：`load_hfq` 活跃原 503 股全 OK（sz.000001 派单点名例 rows=4039 可读；sh.600082/600180/600185/sz.000877/sz.300150 均可读）；3 退市码仍 503（退市，UI 不展示，moot）
- **md5**：写前快照 `1d06c536…`（backup_dsde284_20261206_190942.db，quick_check=ok）→ 写后 `e8b93067…`（不等=写库生效）；二轮前快照 backup_dsde284_20261206_192027.db（quick_check=ok）；写后 checkpoint（-wal 0 B）
- **写库分段**：首轮 659,627 行（19:09 快照→19:12 完成，281 码）+ 二轮 45,652 行（19:21 快照→19:22 完成，14 码），逐码 commit+checkpoint，**主链窗 19:30 前全部完成**
- **caveat（报 PM 裁定）**：14 码既有 610 行口径污染未改写（R3 守），其 NULL 已补（503 可读）但复权价仍错（污染未除）——建议另单处置改写 610 行→routeA（需 R3 豁免）或确认可接受；3 退市码 phantom 行（退市后 stock_daily 仍存 1,573 行）另登记
- **取证**：`data/dsde284/`（verify_result.json / ratio_structure.json / alignment_check.json / caliber_check.json / fill_result.json / fill_run.log / fill_run_14.log / backup_dsde284_20261206_190942.db / backup_dsde284_20261206_192027.db，全非零，快照 quick_check=ok）
- **交付件**：`流转/交付-DS-DE-284-adj_factor缺口回补-数据工程.md`（首行 `# 交付：DS-DE-284`，三必答 + 口径核验 + §三-A 四项 + caveat）
- **待 PM**：核对交付件 → 粗评 → R11 必派（预取 **DS-QA-228**）→ 结案（预取 **PM-1084**）→ git；另就 14 码口径污染裁定 + 派单 §一「270」误引修订 + 3 退市码 phantom 行登记

*数据工程 · 2026-12-06 · DE-294 · DS-DE-284 · adj_factor NULL 回补 705,279 行（706,852→1,573，R3 守，口径核验 maxrel=0，PASS_WITH_CAVEAT：14 码既有污染 610 行待 PM 裁定）*
## 回合 PM-1100 · 2026-12-07 · 立单 DS-AR-070（UI 基线 7 条 B 类冲突裁定）
- 用户 2026-12-07 指令：导航结构（#1）为架构级主裁定项，其余 6 条随批同裁，避免基线碎片化修订
- 立单 DS-AR-070（#586，P0 裁定单）派架构：7 条 B 类冲突（导航结构/字号4档/断点1000px/侧栏168px/抽屉780px/涨跌色/抽屉页签）+ 1 附带项（dash:mkt 雷达图 vs 基线禁 Radar）逐条唯一结论禁两可；同批裁防中间态基线（R-A「文档↔CSS 逐字一致」判据失效）；裁定是基线修订依据、文件修订归 DS-DEV-072 落地批
- 关系：DS-DEV-072（#585）B 类项由本单裁定门控，裁果传导后落地；不派 R11（PM 核对闭环，同 DS-AR-067/068/069 惯例）；结案预取 PM-1101
- pre_dispatch EXIT=0；索引 #586 已派发；orchestrator 建单在案
*项目经理（PM） · 2026-12-07 · PM-1100 · DS-AR-070 · 立单（B 类冲突同批裁定）*


## 回合 PM-1102 · 2026-12-07 · 纲领 06 指纹不一致补登（VERSION 未随登，同回合闭环）
- 发现：开发会话（DS-AR-070 关联执行）开工自检第 8 步 sha256sum 比对发现 06-协议格式.md 现指纹 f759bc7c… ≠ VERSION 登记 a8f5df80…，其余 8 份一致，报用户与 PM（AGENTS §〇 第 8 步）
- PM 独立复核：不一致属实（doc_maintenance_check 第 5 项 WARN 确认）；根因=commit 0befe2d（PM-1079 立单批次，12-06 17:41）顺带改 06：复核/粗评模板 +1 行检查项「产品视角评审（产品定义符合性/业界最佳实现对照/易用性）」，变更前指纹=a8f5df80 与登记一致、现指纹 f759bc7c 与现文件一致——内容确系该笔、良性增补、无删改；漏登违反 08 §一动作3
- 处置（按 08 §一动作3 + VERSION 变更登记义务，同回合补登三处）：①登记头 2026-12-07/v2026-12-07.1 ②指纹清单 06 行 a8f5df80→f759bc7c ③本次变更表+变更历史新增 v2026-12-07.1 条（含漏登根因 0befe2d 与发现途径）；合计指纹重算 37dcf4de…
- 复核会话已按第 8 步以现文件为准执行（06 变更不涉 UI 裁定核心，DS-AR-070 继续）；重读与补登完成，自检第 5 项 WARN 归零验证见本回合命令输出
*项目经理（PM） · 2026-12-07 · PM-1102 · 纲领指纹补登*

## 回合 AR-076 · 2026-12-07 · DS-AR-070 交付（UI 基线 7 条 B 类冲突裁定 + 1 附带项）

### 一、裁定结论（逐条唯一，编号对齐判定表 #1~#7）

- **#1 导航结构（主裁定项）：采纳 to-be 两级导航**（侧栏 6 模块 + 顶部 16 子页），as-is TopBar 四页签 + Sidebar 标的池结构废止。依据：附件 §3.1/§3.2 v6 导航纠偏后 v6→v8 三版收敛 + 「顶部 Tab 替代侧栏」列入已推翻清单；MODULES 数据驱动契约防 key 不一致事故；实测 Sidebar.tsx:1 自证一级导航单套归 TopBar。生效路径 = **DS-DEV-072 直接落地不返工**（派单范围即 6模块16子页，裁定解除门控即执行）。
- **#2 字号：采纳 to-be 4 档**（13/12/11/16-20）。依据 §3.2 决策5 + 红线6（v7 13+ 档判「层级混乱」）。基线 §1.4 七档收敛。
- **#3 断点：采纳 to-be 1000px/900px**。与 #1/#4 联动（侧栏 168px 在 1000px 收 48px 图标轨）。基线 §1.6 修订。
- **#4 侧栏宽度：采纳 to-be 168px/48px**。基线 §1.5 修订。
- **#5 抽屉宽度：采纳 to-be min(780px,92vw)**。满足 §7 硬验收「1024 宽不盖满全屏」。基线 §1.5 修订。
- **#6 涨跌色：维持基线 #e5484d/#18a058**。理由：DS-AR-067 已审定「值本身通过」；改色无功能依据；6-token 连锁（--echarts-k-up/down + red/green-soft rgba 衍生）迁移风险大于收益（R-A2 换色非等值教训在案）。附件 §4.2 色值部分废弃，DS-DEV-072 该条转 D 类。
- **#7 抽屉页签：采纳 to-be 5 页签**（K线+模型分/概况/财务/资讯/资金流）。**R-C 单列意见**：「建议」页签移除系合规收紧方向（与 R-C「不引导用户」同向，非违规）；原条件命中事实卡信息不得静默丢失、并入「概况」仍按 C-4 口径；「模型分」守 R-C1（研究结论指标禁上前台）。
- **附带项 dash:mkt 雷达图：原型示意残留，实现中剔除**。基线 §3.2 禁 Radar（无数据资产支撑）；附件 §2.2 十六数据集无雷达所需资产；板块强度已由 dash:sec treemap 承载。

### 二、同批一致性

7 条修订集中于基线 §1.4/§1.5/§1.6/§2.1 四处，DS-DEV-072 单批落地，无中间态基线；#6 维持使涨跌色 6-token 族零迁移。

### 三、实测取证（data/dsar070/baseline_code_check.txt，非零）

基线七项在 web/src/ 实装全核到（TopBar nav-tabs/Sidebar 标的池/七档 token/1200-768 断点/264px 侧栏/520px 抽屉/#e5484d-#18a058/6 页签，均与 as-is 基线一致）。

### 四、登记（不阻断，报 PM）

- **D-1**：附件实测 md5=dfc79bb7… ≠ 派单登记 25d146e…（裁定以文件现文为依据不受影响，请 PM 核实登记）。
- **D-2**：styles.css 字号 token 被 DS-DEV-064 改值（--fs-11→12px/--fs-13→14px/--fs-15→16px），基线 §1.4 名义值未同步，属既成漂移，DS-DEV-072 落地 4 档时一并消除。

### 五、边界

零代码改动、未改基线文件、零写库、未判 gate、未写复核报告（本单不派 R11，PM 核对闭环）。交付件：`流转/裁定-DS-AR-070-UI基线七条冲突-架构.md`；纲领版本校验逐行 diff 一致。

*架构（本会话） · 2026-12-07 · AR-076 · DS-AR-070 · 交付（待 PM 核对，结案预取 PM-1101）*
## 回合 PM-1101 · 2026-12-07 · DS-AR-070 裁定核对通过 → 结案（PM 核对闭环，不派 R11）
- AR-076 裁定交付（13,349 B，00:48）核对：7+1 条逐条唯一结论（#1A 导航采纳to-be两级、#2A 字号4档、#3A 断点1000/900、#4A 侧栏168/48、#5A 抽屉min(780,92vw)、#6B 涨跌色维持基线#e5484d/#18a058、#7A 抽屉5页签、附带项雷达图剔除）——编号与判定表 #1~#7 对齐、无两可；主裁定 #1 含生效路径（DS-DEV-072 直接落地不返工）+ 四条边界指令；§二 一致性自检：修订集中 §1.4/1.5/1.6/2.1 五处由 DS-DEV-072 单批落地、无中间态基线；#7 R-C 单列意见齐（建议页签移除合规同向、条件命中事实卡并入概况不静默丢、K线+模型分守 R-C1）
- PM 核对（D-1 附件 MD5 不符）：附件派单后又更新，现文 20,698 B/MD5 dfc79bb7…（00:14，未跟踪未入库）；裁定人读现文交付、判定有效；已更正判定表与派单 §零 为现文 MD5（更正注记在案），附件随本批入库
- D-2 基线字号漂移（DS-DEV-064 改值 11→12/13→14/15→16px 与基线名义值不符）：既成漂移，随 DS-DEV-072 4 档收敛一并消除（裁定 §四在案）
- 结案评审通过；索引 #586 已派发 → 结案；零代码改动，裁定件+取证入库；**裁果传导：DS-DEV-072 B 类门控解除**（#6 转 D 类不改色值，其余 6 条采纳按裁定落地）
*项目经理（PM） · 2026-12-07 · PM-1101 · DS-AR-070 · 结案（核对闭环）*


## 回合 DEV-068 · 2026-12-07 · DS-DEV-072 交付（UI 层重构 as-is→to-be，DS-AR-070 裁定落地）

- **单号**：DS-DEV-072（系统线，索引 #585，PM 派单 PM-1099）
- **交付件**：`流转/交付-DS-DEV-072-UI层重构-开发.md`（首行 `# 交付：DS-DEV-072`，三必答齐全）
- **裁定落地**：DS-AR-070（2026-12-07 落盘）B 类 7 条——#1/#2/#3/#4/#5/#7 采纳 to-be、#6 涨跌色维持基线 #e5484d/#18a058（6-token 族零迁移）、附带项雷达图剔除；基线五处 R7 修订（§1.4/1.5/1.6/2.1/2.2）随本单批落地，无半新半旧
- **改了什么**（白名单内，13 文件 + 基线 1 修订）：
  - server.py 新增 `GET /api/nav/modules`（MODULES 6模块16子页 schema，前端禁写死红线2）；api.ts navModules
  - AppContext：NavState(activeModule/activeSub)+SET_NAV；DrawerTab 收敛 5 页签；legacy activeTab 映射
  - Sidebar.tsx 整体重写为 6 模块一级导航（168px/48px 图标轨@1000，不加分组标题）；TopBar NAV_TABS 删除→动态二级子页；LayoutShell.css `.side-modules` 规则
  - styles.css token 按裁定（fs 4 档 11/12/13/16、sidebar 168/48、drawer min(780px,92vw)、bp 1000/900、body min-width 1000、.ant-drawer-title 14→13）
  - TradingChart R6 删假周期选择器（5d/1w/1m 假切换，onResolutionChange 无接线）——只保留日K
  - StockDetailDrawer 9→5 页签（overview 并建议事实卡+板块；news 资讯并龙虎榜；lhb/sector/advice/trade 独立页签删除，066/068/069/070/071 成果全保留）
  - MainView ⑧ 子页骨架屏；WatchView ⑦ 列设置(localStorage)+首列 fixed+scroll x；DataView ⑫ 任务表 6 列+成功率柱同行 inline-flex+scroll x
- **14 条验收全过**（acceptance_14.txt+extra_07812.txt）：①6模块16子页0空白 ②5页签全切/资金流有数据 ③三档宽度无溢出 ④960→48px 图标轨可导航 ⑤1024 抽屉 780≤942 ⑥首列冻结 9 cell ⑦列设置 localStorage 刷新保持 ⑧骨架屏首进 ⑨4 档字号 [11,12,13]（.ant-drawer-title 14 已修）⑩「—」27 处孤立 0 均事实值 ⑪涨跌色 token 成对 ⑫任务表 6 列 720px 成功率柱同行 ⑬console 0 ⑭图标内联外链 0
- **R1~R6 反例全过**（R2=NAV_TABS 已删走后端 MODULES；R4=执行前确认 DS-AR-070 落盘；R6=假周期器删除）
- **build** EXIT=0（7 次实测）
- **数据口径声明**：未动数据口径/写库；MODULES 为 schema 常量；缺失值「—」不填 0
- **指标来源声明**：未动指标计算；任务表成功率=passed/failed 事实计算（total=0 显「—」）；涨跌色维持基线（#6 裁定）
- **未成交记录**：N/A（UI 层重构）
- **遗留（3 项登记）**：A 类 9 缺陷以验收 14 条逐项覆盖；C 类密度变量/图表懒初始化未落地（14 条未含，建议另立单）；.grp 死代码 grep 0 命中（as-is 本无）
- **待 PM**：受理+粗评 → R11 DS-QA-232 → 结案评审 → git（结案预取 PM-1100）

*开发 · 2026-12-07 · DEV-068 · DS-DEV-072 交付（UI 层重构）· 待 PM 受理（R11 预取 DS-QA-232）*
## 回合 PM-1106 · 2026-12-07 · DS-DEV-072 粗评 PASS（PM 自查，非独立复核）
- 交付受理：DEV-068 交付（UI 层重构 as-is→to-be，DS-AR-070 裁定落地）首行「# 交付：DS-DEV-072」、取证 data/dsdev072/ 8 件非零、三必答齐
- PM 独立复验：/api/nav/modules 实测 HTTP 200（6 模块 16 子页，前端禁写死契约成立）；NAV_TABS 常量删（唯一命中=废止注释）；字号 4 档（fs-10:11/fs-13:13/fs-18:16/fs-24:24 KPI 特例，D-2 漂移消除）；断点 1000/900、侧栏 168/48、抽屉 min(780px,92vw) 落地；涨跌色维持基线（to-be 色值零命中）；DrawerTab 5 页签（066/068/069/070/071 成果保留无丢失）；R6 假周期选择器删（RESOLUTIONS 仅注释命中）；build 复跑 EXIT=0；基线五处 R7 修订无中间态
- 遗留 2 项如实登记：A 类 9 缺陷以验收项覆盖（14 条为派单指定判据）；**C 类密度变量/图表懒初始化未落地——另立单待办（附件 §6.6 红线后续）**
- 粗评结论 PASS；R11 已派 DS-QA-232（todo orchestrator/v1/state/todo/R11_DS-DEV-072.md）；索引 #585 状态 已派发→待复核
- 粗评件：粗评-DS-DEV-072-UI层重构-PM.md

## 回合 QA-232 · 2026-12-07 · DS-QA-232 DS-DEV-072（UI层重构）独立复核 PASS（测试/质量）

**角色**：测试/质量（R11 唯一合法产出者）
**复核对象**：交付-DS-DEV-072-UI层重构（DEV-068，2026-12-07；索引 #585）

**编号自证**：QA 段前最大 QA-231；`grep -c '^## 回合 QA-232'` **落盘前=0** → 取 **QA-232**（todo 指定）

**结论：PASS（红线 0 · 约束 0 · CAVEAT 0 · 2 登记项非阻断）**。

### 一、实证（源码 grep + 端点实测 + build 复跑 + 取证复读，不采信交付自述）
1. DS-AR-070 裁果落地 7+1 条：字号 4 档（fs-10:11/fs-13:13/fs-18:16/fs-24:24 KPI）/断点 1000/900/侧栏 168/48/抽屉 min(780px,92vw)/涨跌色维持基线（#e5484d/#18a058 在位，to-be #ff4d4f/#2fdc8f 零命中）/5 页签 DrawerTab 枚举在位（066/068/069/070/071 成果保留）/雷达图剔除 0 命中/两级导航 `/api/nav/modules` 端点 HTTP 200 **6 模块 16 子页** ✅
2. 导航数据驱动（附件 §6 红线2）：`api.navModules()` + NAV_TABS 真代码 0 命中（唯一命中为废止注释）+ Sidebar L31/TopBar L28 **同消费后端 MODULES** ✅
3. R6 假周期选择器清除：RESOLUTIONS/onResolutionChange 仅命中删除说明注释（L25），真代码已删 ✅
4. 14 条验收清单复验 **14/14 全过**（QA 复读 acceptance_14.txt + extra_07812.txt + 6 截图 + 端点/代码交叉：⑪成对 token 4 处、⑭icons.svg 外链 0 npm 导入、⑥fixed:left 源码在位）✅
5. build 复跑 **EXIT=0 / 0 TS 错误** ✅
6. 基线五处 R7 修订：归档基线 §1.4/§1.5/§1.6/§2.1/§2.2 共 **9 处 R7/DS-AR-070 注记**，无半新半旧中间态 ✅

### 二、CAVEAT / 登记项
无阻断 CAVEAT；2 登记项（与交付 §六/粗评一致）：①C 类部分项（--density/chartInit）未落地建议另立单；②A 类 9 缺陷以 14 条验收覆盖（派单指定判据）

### 三、隔离
只读（grep/端点/build 复跑核验）；未改代码；未 sudo；取证 data/dsqa232/（1 件 1,205B）不入 git。

报告：`流转/复核报告-DS-QA-232-独立复核-DS-DEV-072-UI层重构-测试质量.md`。
*测试/质量（独立会话） · 2026-12-07 · QA-232 · DS-QA-232 · DS-DEV-072 · **PASS · 红线 0 · 约束 0 · CAVEAT 0***
## 回合 DEV-069 · 2026-12-07 · DS-DEV-073 交付（密度变量落地，072 粗评遗留兑现）

- **单号**：DS-DEV-073（系统线，索引 #587，PM 派单 PM-1107；DS-DEV-072 粗评遗留「C 类密度变量另立单」兑现）
- **交付件**：`流转/交付-DS-DEV-073-密度变量落地-开发.md`（首行 `# 交付：DS-DEV-073`，三必答齐全）
- **改了什么**（073 自身改动全白名单 web/src/；工作区 server.py/api.ts 系 072 待复核未提交，一树多单按 PM-1053 原则后续单收口）：
  - `styles.css`：`--density: 1` 新建 + `--space-4~32` 全改 `calc(Npx * var(--density))` 单源；CSS 硬编码间距 22 处迁移
  - `TopBar.css`/`LayoutShell.css`：硬编码间距迁移（10+10 处）
  - `SettingsView.tsx`（新增）：密度滑块（Radio 三档 0.85/1.0/1.15 自定登记 + range 0.7~1.4）+ getStoredDensity/applyDensity（localStorage ft.density）+ 其余 11 项参数只读展示（PM 审批制）
  - `main.tsx`：启动即 applyDensity(getStoredDensity())（修正「仅设置页挂载应用」致刷新回退缺陷）
  - `AppContext.tsx` MainTab 扩 settings；`MainView.tsx` case settings→SettingsView；`Sidebar.tsx`/`TopBar.tsx` set 路由映射
  - TSX 内联间距迁移 112 处；基线 §1.4 + §2.4 R7 修订
- **实测**（data/dsdev073/ 8 文件全非零）：
  - R1 硬编码清零：grep A=CSS残留0 / B=TSX残留0（before A22+B70+30+4）；calc 消费 CSS29+TSX112
  - R3 滑块驱动：三档 --space-8 各异 [calc(8px*1)/(0.85)/(1.15)]；截图 standard/compact/loose.png
  - 刷新保持：紧凑档 localStorage ft.density=0.85 → 刷新后 density=0.85 ✅
  - R2 字号隔离：值集合 before=after（去连字符归一，无新增无缺失）；计数因 SettingsView 合规用 11/12 增
  - R4：档位自定登记（附件无具体档位数值）
  - build EXIT=0（4 次）
- **数据口径声明**：未动数据口径/写库；纯 UI 层间距机制
- **指标来源声明**：未动指标计算；字号 4 档零改动（DS-AR-070 #2 裁定隔离）
- **未成交记录**：N/A（UI 层机制）
- **遗留（1 项）**：主区 .main-view-content 本身不设 padding，滑块判据以 --space-8 解析值+子卡实测为准（三档各异已证，非缺陷）
- **待 PM**：受理+粗评 → R11 DS-QA-233 → 结案评审 → git（结案预取 PM-1108）

*开发 · 2026-12-07 · DEV-069 · DS-DEV-073 交付（密度变量落地）· 待 PM 受理（R11 预取 DS-QA-233）*
## 回合 DEV-072 · 2026-12-07 · DS-DEV-076 交付（UI 全量对齐原型返工 · PASS_WITH_CAVEAT）

- **单号**：DS-DEV-076（系统线 P0，索引 #591，PM 派单 PM-1118；验收基准=UI全量对照基准表-16子页-PM.md）
- **交付件**：`流转/交付-DS-DEV-076-UI全量对齐原型返工-开发.md`（首行 `# 交付：DS-DEV-076`，三必答齐全）
- **改了什么**（076 自身改动全白名单 web/src/；工作区 server.py/api.ts/TopBar/SettingsView/SectorIndexList 系 074/075 待复核未提交，一树多单 PM-1053 原则）：
  - `common/LazyChart.tsx`（新增）：ECharts 懒初始化容器（data-key 首次进入 init/切走 dispose/间距密度变量/配色 token 注入/option=null 空态）
  - `BacktestView.tsx`：perf 补 mheat(ECharts heatmap)/pheat(空态)/分年度卡/最近成交卡(7列)；siglib 补 pill 条+fwdhist(空态)+台账 8 列
  - `DashboardView.tsx`：sec 补 treemap(接 sectorIdx)/quad(空态)+资金流TOP/概念热度/行业轮动/板块动量 4 卡
  - `WatchView.tsx`：attr 补 livenav(接 review)/piebox(接 trades)+收益归因/风险敞口卡；trade 补 funnelbox(空态)+告警规则/触发记录卡+交易记录 6 列
  - `DataView.tsx`：qc 新鲜度矩阵 3→8 列
- **实测**（data/dsdev076/ subpage_audit.txt + 16 截图）：
  - 9/10 图表实例名 grep 命中（treemap/quad/livenav/piebox/funnelbox/curve/mheat/pheat/fwdhist），radar=0（冲突未擅自加）
  - 卡片数达标：sec9/trade4/perf8/siglib4/attr4；console errors=0；build EXIT=0
  - R1~R5 全过（维持 ECharts/不造数/不破坏 072-075/间距全密度变量）
- **数据口径声明**：未动数据口径/写库；图表接既有真实端点，数据缺位如实空态禁 mock；缺失「—」不填 0
- **指标来源声明**：未动指标计算；R-C1 禁字段未露
- **未成交记录**：N/A（UI 结构层）
- **遗留（3 项）**：①⚠️radar 冲突（基准表 §三.1 要 radar vs DS-AR-070 附带项剔除，本单遵裁定未加，须 PM/架构裁定）②top15/pos11 列数据字段缺口（selection_results 仅 9 字段，现价/前向收益/量比/换手/浮盈/仓位等无 backing，按 §五禁硬凑未虚构）③paper 第4卡 mhead 依赖账户汇总端点未接
- **待 PM**：受理+粗评（对照基准表逐页）→ R11 DS-QA-237 → 结案评审 → git（结案预取 PM-1119）；radar 冲突需 PM 提请架构裁定

*开发 · 2026-12-07 · DEV-072 · DS-DEV-076 交付（UI 全量对齐原型返工 · PASS_WITH_CAVEAT）· 待 PM 受理（R11 预取 DS-QA-237）*

## 回合 PM-1120 · 2026-12-07 · DS-DEV-076 交付受理+粗评 PASS_WITH_CAVEAT（R11 QA-237 已派）
- DEV-072 交付受理：`交付-DS-DEV-076-UI全量对齐原型返工-开发.md`（首行 `# 交付：DS-DEV-076`，三必答齐全，取证 data/dsdev076/ 13 件非零）
- PM 独立核实：10 图表 key web/src grep 命中 9/10（treemap/quad/livenav/piebox/funnelbox/curve/mheat/pheat/fwdhist 各1，radar=0 因 DS-AR-070 架构裁定「dash:mkt 雷达图剔除（不放开）」，开发如实上报未擅自加）；console 0；build EXIT=0（dist/index.html mtime 17:00 与源码新鲜一致）
- 粗评 PASS_WITH_CAVEAT：16 子页全量对齐原型（sec/trade/perf/siglib/attr 卡片补齐；qc 8 列/siglib 8 列/trade 6 列表格列对齐；top15/pos11 列因数据字段缺口如实登记未虚构；导航不回归；R-C1 禁字段未露）
- 3 项遗留如实登记：①radar 冲突（架构裁定优先，基准表改9图表）；②top15/pos11 字段缺口（数据层缺口，非 UI 可造）；③paper mhead 端点缺口
- 索引 #591 已派发 → 待复核；R11 委托 `orchestrator/v1/state/todo/R11_DS-DEV-076.md`（QA-237 预取）
- 结案预取顺延 PM-1121（PM-1119 已被本回合台账 DEV-072 记录占用）

*项目经理（PM） · 2026-12-07 · PM-1120 · DS-DEV-076 · 交付受理+粗评 PASS_WITH_CAVEAT（R11 QA-237 已派）*

## 回合 QA-237 · 2026-12-07 · DS-QA-237 DS-DEV-076（UI 全量对齐原型返工）独立复核 PASS_WITH_CAVEAT（测试/质量）

**角色**：测试/质量（R11 唯一合法产出者）
**复核对象**：交付-DS-DEV-076-UI全量对齐原型返工-开发.md（DEV-072，索引 #591，台账 PM-1118/PM-1120；基准表 UI全量对照基准表-16子页-PM.md）
**编号自证**：QA 段最大 QA-235（本回合同批取号）；`grep -c '^## 回合 QA-237'` 落盘前=0 → 取 QA-237（todo 指定，QA-236 归 287 未派）

**结论：PASS_WITH_CAVEAT（基准表 8/8 通过 · 红线 0 · 约束 0 · CAVEAT 4）**。

### 一、实证（独立重跑，不采信交付自述）
1. 图表 9/10：treemap/quad/livenav/piebox/funnelbox/curve/mheat/pheat/fwdhist 各命中；radar=0 经 DS-AR-070 裁定原文核实（剔除，不放开）✅
2. 渲染形态：sec treemap canvas=1、attr livenav+piebox canvas=2（真渲染）；perf/trade/siglib 无 canvas=LazyChart 空态（如实，禁 mock）✅
3. 16/16 子页 Playwright 实测：sec9/trade4/perf8/siglib4/attr4 卡片达标；qc8/siglib8/trade6 列表头一致；console 0 ✅
4. 反例 R1~R5 全过：示意值 0 命中 / 依赖仅 echarts / 导航密度滑块保持 / 非 calc 像素间距 0；R-C1 禁字段 0 命中 ✅
5. 数据缺口坐实：selection_results 仅 9 列（PRAGMA），top15/pos11 如实未虚构；paper mhead 端点未接如实未加 ✅
6. build 复跑 EXIT=0；取证 data/dsqa237/ 23 件全非零 ✅

### 二、CAVEAT（4，不阻断）
①radar 维持剔除（架构裁定优先），基准表 §三.1 待 PM 同步改 9 图表；②top15/pos11/paper mhead 数据层缺口归后续单；③dev 首屏称 curve「有真实数据渲染」，QA 实测 perf canvas=0（equity_curve 空→如实空态，空态合规）；④未见复核单-DS-QA-237-*.md（todo 卡承载）+ 一树多单取证边界。

### 三、隔离
只读（grep + DOM 探针 + 只读 URI + build 复跑）；未改代码/数据/交付原文，未 sudo，未 git add/commit/push；取证 data/dsqa237/ 不入 git。

报告：`流转/复核报告-DS-QA-237-独立复核-DS-DEV-076-UI全量对齐原型返工-测试质量.md`。
*测试/质量（独立会话） · 2026-12-07 · QA-237 · DS-QA-237 · DS-DEV-076 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*

## 回合 PM-1121 · 2026-12-07 · DS-DEV-076 结案（QA-237 PASS_WITH_CAVEAT 基准表 8/8 红线0约束0）
- 结案评审：QA-237 复核报告在盘（首屏合规：产出会话=测试/质量、复核对象、对应复核单 todo 卡；mtime 21:11 晚于派单 16:47），结案前三问全过
- 判据：基准表 8/8 通过（9/10 图表实例 web/src 全命中，radar=0 经 DS-AR-070 裁定原文核实；sec/trade/perf/siglib/attr 卡片补齐；qc 8 列/siglib 8 列/trade 6 列对齐；console 0；build EXIT=0；R-C1 禁字段未露；导航不回归）
- CAVEAT 4 均不阻断：①radar 维持剔除（架构裁定优先），本回合同步基准表 §一/§二/§三.1 改 9 图表（R7 口径注记在位）；②top15/pos11/paper mhead 数据层缺口归后续数据单；③dev 首屏 curve「有真实数据渲染」与 QA 实测 canvas=0 不符——equity_curve 空→如实空态，空态合规，交付件表述不精确记入台账不返工；④复核单以 todo 卡承载（未见落盘 复核单-DS-QA-237-*.md）
- 索引 #591 待复核 → 结案；流水已追加；web/ 代码随结案批提交（PM-1053）
*项目经理（PM） · 2026-12-07 · PM-1121 · DS-DEV-076 · 结案*

## 回合 PM-1125 · 2026-12-08 · 立单+派单 DS-AR-071（架构线交付件命名口径裁定）
- 用户点名立单派架构，PM 权限内动作；不代架构下前缀结论
- 取号：纲领 05 §六为作废号位（已并入 §三），按 00-术语表 §二「取号」+ 05 §三「只增不复用」→ DS-AR-071 / 索引 #592 / 台账回合 PM-1125 / 结案预取 PM-1126 / R11 预取 DS-QA-238
- 复核纠正用户背景两处：①流转区实测 裁定-/架构判定- 30 份、交付- 20 份（非「20 余份、无一份交付-」）；②DS-AR-070 check ok=false 有 3 条 reason（台账证据级/命名/无复核报告），命名仅其一，另两类不属本单，不得混谈
- pre_dispatch_check.sh DS-AR-071 EXIT=0；派单文件落盘（含三段待裁问题+两条路径取舍+可判真假验收+本次取证）；orchestrator create 建单；索引 #592 已派发；流水追加
- §十锁定：协调线/PM-1126/结案判据 4 条/交付物边界 2 份；红线：PM 不裁定、不改 code/历史文件名、不补造复核报告、不跳签字闸门、本回合不 git commit/push
*项目经理（PM） · 2026-12-08 · PM-1125 · DS-AR-071 立单+派单（架构线交付件命名口径裁定）*

## 回合 PM-1126 · 2026-12-08 · 立单+派单 DS-DEV-077（三读一核四项修正）
- 用户 2026-12-08 00:17「半自动的流程我下午一直在执行，没出现你说的情况」→ PM 只读实测 advance 44 张（含 done），通过 35，HOLD 9，进程 exit=0 掩盖；立单 P1
- 取号：DS-DEV-077 / 索引 #593 / 台账回合 PM-1126 / 结案预取 PM-1127 / R11 预取 DS-QA-239（PM 定）
- pre_dispatch_check.sh DS-DEV-077 EXIT=0；派单文件落盘 `派单-DS-DEV-077-三读一核四项修正-开发.md`；orchestrator create 建单；索引 #593 已派发；流水追加
- 四项：①免 R11 豁免降为二读（索引备注关键词集 / DS-AR 单号段）②末判回合取最高结论级（judged_rounds max level）③交付件三前缀兼容读取（交付-/裁定-/架构判定-）④HOLD 必须可见（汇总行 + exit 非 0）
- §三-A 验收：HOLD 9→2（仅 DS-DE-270/271 留）；五张免 R11 单 ok=true；DS-AR-070 不再出现「台账证据级 2」；夹具 + 单测；台账/索引 git diff 为空
- §五 红线：只改代码+单测/夹具，禁改台账/索引/justified_exceptions.json/state_map.py；不得为凑 HOLD=0 放宽；DS-DE-270/271 必须仍 HOLD
- 依赖：与 DS-AR-071（#592）——③上线→AR-071 结案，不得倒序
- §十锁定：协调线/PM-1127/结案判据 3 条/R11 独立实测/交付物边界（three_read.py、orchestrator.py、tests/、交付件；state/last_check 不入提交）
*项目经理（PM） · 2026-12-08 · PM-1126 · DS-DEV-077 立单+派单（三读一核四项修正）*

## 回合 PM-1127 · 2026-12-08 · DS-DE-256 倒挂成因登记（事项一 裁决 A：索引维持「结案」）
- 事项一 裁决 A：索引 #555/#556 维持「结案」；理由：台账 PM-998 含 DS-DE-270/271 的 level-5 结案记录（task=done 三方对齐）；机械 evidence 停 4（末判 QA-202/QA-203）属三读末判回合取末而非最高的计算缺陷，归 DS-DEV-077 ② 末判回合取最高结论级修复；drift 由代码修复落地后 verify
- 事项二 裁决 B：DS-DE-256 / DS-QA-175 倒挂成因登记（不认定合法既判）：
  - 实测：复核报告-DS-QA-175 mtime 14:29:38 < 复核单-DS-QA-175 mtime 14:58:30（报告先出、单后补），R11.1 判时序倒挂
  - `orchestrator/v1/config/justified_exceptions.json` 保持空数组（不登记 DS-QA-175），HOLD 保留
  - 成因：QA-175 复核单落盘晚于复核报告（QA 先出报告后补单），属 R11.1 时序倒挂；非合法既判（无 PM-913 补落/R7 修订历史依据），故不入豁免名单
- 约束遵守：仅动 05-台账.md 与 00-任务闭环索引.md；justified_exceptions.json 未改（B 分支）；未 git commit/push
- 后续：DS-DEV-077（#593）上线后重跑 advance；事项二 HOLD（DS-DE-256）按裁决 B 保留
*项目经理（PM） · 2026-12-08 · PM-1127 · DS-DE-270/271 索引回退 + DS-DE-256 倒挂成因登记（B/B）*

## 回合 AR-077 · 2026-12-08 · DS-AR-071 交付（架构线交付件命名口径裁定）

- **单号自证**：AR 段最大回合 AR-076；`grep -c '^## 回合 AR-077'` = **0** → 取 **AR-077**（只增不复用）
- **裁定结论**：架构线交付件统一前缀 = `裁定-`（canonical）；`架构判定-` = deprecated alias（仅 4 份历史件）；`交付-` = legacy（仅 DS-AR-001~047 早期件）
- **路径取舍**：选 **Path A**（改 orchestrator 识别层，认 AR 段别名集 {裁定-, 架构判定-, 交付-}）；拒 Path B（批量改名历史件，违反 §三 append-only + R7 历史不可改 + 不顺手修）
- **验收判据**：J1 DS-AR-070 命名类 reason 归零 / J2 DS-AR-071 交付件被识别 / J3 结论唯一性 grep=0 / J4 受理检查通过 / J5 历史不被改动
- **数据字典/术语表变更**（裁定提出，由 PM doc-sync 承接）：纲领/00-术语表.md §七 前缀表追加 canonical/deprecated/legacy 标注；纲领/06-协议格式.md §角色产出表补架构行；agents/architect.md「每回合必须产出」追加前缀约定
- **影响面**：three_read.py:172,242 + orchestrator.py:410,413 + sign_gate.py:104-111（类型分流，AR ruling 不强求三必答）；仅 AR 段，DE/DEV/QA/SL 不动
- **反例门槛**：R1「视情况而定」→ 拒；R2 只写结论 → 拒；R3 建议 PM 直接改代码/批量改名 → 越权拒；R4 为凑 ok=true 补复核报告 → R11 违规；R5 glob 改 `*.md` 全匹配 → 拒
- **边界**：本单不改代码、不改历史文件名、不写库、不写复核报告（R11 必派 DS-QA-238）、不判 gate、不触 git；执行另开 dev 单
- **R4/R5**：不适用（本单不涉及 indicators/ 双管线）
- **交付件**：`虚拟团队/流转/裁定-DS-AR-071-架构线交付件命名口径裁定-架构.md`（首行 `# 裁定 · DS-AR-071`，三必答 + §一~§八）
- **R11**：必派，预取 DS-QA-238，交付后由 PM 派复核单
- **结案预取**：PM-1126（协调线）

*架构（本会话） · 2026-12-08 · AR-077 · DS-AR-071 · 交付（待 PM 受理 + R11 DS-QA-238）*

## 回合 PM-1128 · 2026-12-08 · DS-DE-270/271 索引回退 + PM-1127 回合矛盾更正（裁决变更 A→B）

- 事项一 裁决变更：PM-1127 事项一裁决 A 依据不成立（owner 裁决 B）
  - 实测（read_ledger 原始污染口径）：DS-DE-270 judged_rounds 含污染回合 PM-998（level 5，标题「DS-DE-267 结案 + DS-DE-270 受理」）；DS-DE-270 真实可判级回合 = PM-994(1) → DE-280(2) → QA-202(4)；DS-DE-271 真实可判级回合 = PM-995(1) → DE-281(2) → QA-203(4)；271 不在 PM-998 回合内
  - 结论：PM-998 的 level-5 结论主语为 DS-DE-267（被取代/受理非定论），不属于 DS-DE-270；QA-202/QA-203 独立复核 PASS（level 4）才是 270/271 的最高结论级
- 裁决变更：事项一 A → 改走 B（索引回退），与②一致：索引 #555/#556 状态「结案」→「复核通过」，与台账末判回合（QA-202/QA-203 独立复核 PASS）对齐；结案回合待批量收口
- 说明 PM-1127 标题/正文/署名行三者不一致的成因：PM-1127 回合正文（事项一 裁决 A：索引维持「结案」）与署名行（…（B/B））自相矛盾；旧回合 PM-1127 原样保留（含署名行矛盾，如实留作历史）
- 约束遵守：仅动 05-台账.md，追加式写入；未 git commit/push

*项目经理（PM） · 2026-12-08 · PM-1128 · DS-DE-270/271 索引回退 + PM-1127 回合矛盾更正（裁决变更 A→B）*

## 回合 PM-1129 · 2026-12-08 · 立单+派单 DS-DEV-078（最高级取回合主语归属修复）
- 用户 2026-12-08 三项收口指令 ①：修「最高级取回合」的污染缺陷；实测 DS-DE-270 read_ledger 取样到回合 PM-998（level 5，标题「DS-DE-267 结案 + DS-DE-270 受理」，5 级主语为 DS-DE-267）；DS-DE-270/271 真实最高结论级 = 4（QA-202/QA-203）
- 取号：DS-DEV-078 / 索引 #594 / 台账回合 PM-1129 / 结案预取 PM-1130 / R11 预取 DS-QA-240（PM 定）
- pre_dispatch_check.sh DS-DEV-078 EXIT=0；派单文件落盘 `派单-DS-DEV-078-最高级取回合主语归属修复-开发.md`；orchestrator create 建单；索引 #594 已派发；流水追加
- 改法：read_ledger 选回合时只认「本单作为结论对象」的回合（a. 回合标题紧随「回合」后的单号==本单；b. 结论词属定论集；c. 非定论动词不参与级别比较）；取满足 a+b 的最高级；同级取最晚
- §三-A 验收：DS-DE-270/271 台账证据级=4、取样回合 QA-202/QA-203；DS-AR-070 仍 5；五张免 R11 单 ok=true；DS-DEV-077 原单测不回归
- §五 红线：只改 three_read.py + 对应单测；禁改 05-台账.md、00-任务闭环索引.md、justified_exceptions.json、state_map.py；不得为凑绿灯放宽规则
- 依赖：与 DS-DE-270/271 索引回退（PM-1128）——本单上线后回退；与 DS-AR-071（#592）依赖：DS-DEV-077 ③上线→AR-071 结案
- §十锁定：协调线/PM-1130/结案判据 3 条/R11 独立实测/交付物边界（three_read.py、tests/、交付件；state/last_check 不入提交）
*项目经理（PM） · 2026-12-08 · PM-1129 · DS-DEV-078 立单+派单（最高级取回合主语归属修复）*

## 回合 PM-1138 · 2026-12-08 · DS-DEV-078 执行中推进（开发交付件 + DONE 回执落盘，索引 #594 已派发→执行中）
- 开发工程师 bot 两轮 turn 层面失败（Orca 侧 `Failed to execute statement`、`OpenCode 2 stopped`），但**执行产物已落地**：交付件《交付-DS-DEV-078-最高级取回合主语归属修复-开发.md》（13:00 前后落盘）+ `sessions/dev/DONE_DS-DEV-078.md`（front-matter task_id/stage: dev/role: dev 齐全）
- PM 独立复验（不采信交付自述）：`read_ledger('DS-DE-270')` evidence_level=**4**（末判回合 QA-202，peak_level 仍 5 留作审计）；`read_ledger('DS-DE-271')`=**4**（QA-203）；`read_ledger('DS-AR-070')`=**5**（PM-1101 结案主语=070 本单）—— 主语归属污染确已消除
- 五张免 R11 单实测 `r11_exempt=True` 且 evidence=5：DS-DE-278 #575（不派 R11）/ DS-DEV-059 #561 / DS-DEV-060 #562 / DS-DE-267 #552（取代）/ DS-DE-269 #554（裁定终止）
- 单测回归：`tests.test_three_read_078`（新增 16）+ `tests.test_three_read_077`（15）合计 **31 测全过**（Ran 31, OK）；两测文件 grep `rmtree|V1_ROOT|unlink` 零命中，未在仓库内触发实盘删除
- 受理前置检查：`sign_gate.validate_deliverable(交付件)` = (True, [])，首行 `# 交付：DS-DEV-078` + 三必答（改了什么/怎么验收/未成交）齐全，另含数据口径声明与指标来源声明
- 索引 #594 已派发→**执行中**（本回合与任务卡 check→dev→pm-review/accept 同回合写齐）；R11 预取 DS-QA-240、结案预取 PM-1130 沿用
*项目经理（PM） · 2026-12-08 · PM-1138 · DS-DEV-078 执行中推进*

## 回合 QA-238 · 2026-12-08 · DS-QA-238 DS-DEV-077（三读一核四项修正）独立复核 PASS_WITH_CAVEAT（测试/质量）

**角色**：测试/质量（R11 唯一合法产出者）
**复核对象**：交付-DS-DEV-077-三读一核四项修正-开发.md（索引 #593，台账 PM-1126/1131/1135；复核单 DS-QA-239）
**编号自证**：QA 段最大 QA-237；QA-236 归 287、QA-240 预取 DEV-078；`grep -c '^## 回合 QA-238 ·'` 落盘前=0 → 取 QA-238（只增不复用）

**结论：PASS_WITH_CAVEAT（功能 15/15 · E1–E5 全达标 · 红线 0 · 约束 0 · CAVEAT 2）**。

### 一、实证（独立重跑，不采信交付自述）
1. 单文件单测 `test_three_read_077` 15/15 OK（`python3 -m unittest -v`）；跑前后 state 四文件 md5 全一致、`git status` diff 为空 → 零副作用，符合 PM-1136 禁整套 v1 单测约定；未写仓库外
2. E1 免复核常量 8 项 + DS-AR- 单号段与单测断言逐项一致；五免单（278/059/060/267/269，索引真实行号）独立复算全 `ok=True` 且降二读；未命中夹具 DEV-903 仍 hold（规则未放松）
3. E2 实盘 evidence：AR-070=5（PM-1101 主语=本单）、DE-270=4（QA-202）、DE-271=4（QA-203）；DE-270 peak=5 但 evidence=4 证主语归属生效、他单 5 级未污染
4. E3 三前缀读取常量正确，DS-AR-071 裁定件被识别（pref=裁定-）
5. E4 `report_holds([])=0`、2 张=3 且汇总行 `HOLD 2 张: DS-DE-270,DS-DE-271`；源码审计 `cmd_advance` 含 `return report_holds(holds)`；开发取证全量 advance `HOLD 4 张` + exit 3
6. E5 交付时点 dev 权威 diff 仅 orchestrator.py(+23)+three_read.py(+77) 两文件；justified_exceptions 空、台账/索引开发署名 0；当前 sign_gate.py/test_state_map.py 的 M 属 DEV-079/080 并发，非本单

### 二、CAVEAT（2，不阻断）
①E4 全量 advance 未在 QA 会话内重跑（遵 PM-1136 禁整套 v1 单测约定），以 `report_holds` 纯函数重跑 + 源码审计 + 开发取证为证，端到端重跑待 DS-DEV-080 测试沙箱上线后补；②当前工作区多单并发叠加，本复核按 DEV-077 交付时点取证判零越权，不混判并发改动归属。

### 三、隔离
只读 + 单文件单测；未改代码/数据/交付原文，未 sudo，未 git add/commit/push；取证 `data/qa239/`（6 件非零，不入 git）。

报告：`流转/复核报告-DS-QA-239-独立复核-DS-DEV-077-三读一核四项修正-测试质量.md`。
*测试/质量（独立会话） · 2026-12-08 · QA-238 · DS-QA-239 · DS-DEV-077 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*

## 回合 PM-1140 · 2026-12-08 · 三项收口 ② 执行（索引 #555/#556 结案→复核通过）+ 遗留冲突上报
- 前置达成：① DS-DEV-078 代码已在工作区上线并经 PM 独立复验（270/271 evidence=4、AR-070=5、五免单 exempt=True、31 测全过），故本回合执行 ②
- 执行：索引 #555（DS-DE-270）、#556（DS-DE-271）状态列 `结案`→`复核通过`，备注追加「状态回退（PM-1140）：台账最高结论止于复核通过（QA-202/203），结案回合待批量收口」；索引行原位编辑，未删他人行，总行数不变
- **效果**：两单 `三源不一致（索引 5 ≠ 台账 4）` HOLD **已消除**——索引与台账权威现已一致，这是 DS-DEV-078 判据修复后应得的结论
- **遗留冲突（停手上报，未自行处置）**：两单任务卡仍位于 `tasks/done/`（骨架态 done ↔ 索引词 结案），索引改为「复核通过」后 advance 改报 `索引态倒退：当前 done（结案）vs 索引「复核通过」`，HOLD 数未减（7 张）。骨架 design 上禁自动倒退，无任何命令可把任务卡从 done 退回 test-review；手工改 JSON 属绕过闸门，PM 不代做。**须用户裁定**：A 授权 PM 一次性手工退卡（done→test-review，台账留痕，错误结案记录纠正）/ B 保留现状待批量收口补结案回合 / C 立开发单为 advance 增加「PM 授权退卡」能力
- DS-DE-256（DS-QA-175 倒挂）不变：PM-1127 裁决 B 保留 HOLD、`justified_exceptions.json` 仍空数组
*项目经理（PM） · 2026-12-08 · PM-1140 · 三项收口 ② 执行 + 退卡冲突上报*

## 回合 PM-1147 · 2026-12-08 · 用户裁决登记（DS-DE-270/271 退卡问题）+ 本轮收口小结
- 用户裁定（item 1）：**不动两张 done 任务卡，等批量收口时补结案回合**——即 #555/#556 维持「复核通过」、任务卡维持 done 的现状保留，两单「索引态倒退」HOLD 在批量收口补记结案回合（届时索引回「结案」与卡片对齐）后消除；PM 不做手工退卡
- DS-DE-256 倒挂维持 PM-1127 裁决 B（HOLD 保留、justified_exceptions 空）
- 本轮收口小结：DS-DEV-077、DS-DE-287 已**结案**（PM-1143/PM-1144，git 提交挂账待与 078 批量收口）；DS-DEV-079 粗评 FAIL 打回返工（PM-1145）；DS-DEV-080 粗评 PASS + 派 R11 DS-QA-242（PM-1146）；DS-DEV-078 等 QA-240 报告；HOLD 6 张（079/078/080 等件、256/270/271 按裁决保留）
*项目经理（PM） · 2026-12-08 · PM-1147 · 用户裁决登记 + 收口小结*

## 回合 QA-245 · DS-QA-238 DS-AR-071（架构线交付件命名口径裁定）独立复核 PASS_WITH_CAVEAT（测试/质量）

**角色**：测试/质量（R11 唯一合法产出者）；标题格式「回合 QA-2xx · <复核单号> <被复核单号> …」
**复核对象**：裁定-DS-AR-071-架构线交付件命名口径裁定-架构.md + 重落 DONE（state/receipts/DONE_DS-AR-071.md）（索引 #592，台账 AR-077/AR-078/PM-1153；复核单 DS-QA-238）
**编号自证**：QA 已占 238/239/241/243/244；复核单号 240~242 不复用；取 QA-245（只增不复用）

**结论：PASS_WITH_CAVEAT（E1–E5 全达标 · 前缀分布/正则判据复算吻合 · J1/J2 实跑通过 · 分流不外溢 · 红线 0 · 约束 0 · CAVEAT 1）**。

### 一、实证（独立重跑，不采信裁定自述与 PM 粗评）
1. 本单判裁定文本与契约（前缀分布/正则判据/分流范围/凭据诚实性），与 QA-241 判 079 实现层互不混判
2. E1 文件名级正则复算：^裁定-DS-AR-[0-9]+-.*-架构\.md$ 匹配 27 份；DS-AR-071 旧前缀 ^(架构判定|交付)-DS-AR-071- 计数 0；历史 架构判定-4（061/062/063/065）+ 交付-20（001~047）落在识别层三前缀 glob 内可被读到
3. E2 分布复算 裁定-27/架构判定-4/交付-20；裁定陈述「裁定-/架构判定- 共 30、裁定-26」成立——现值 27+4=31 差 1 为 071 裁定件自身新增，非虚报；术语表 §七 登记在位；sign_gate 三必答耦合语义与裁定引用一致
4. E3 分流不外溢：validate_deliverable 裁定首行 role=AR→通过，DE/DEV/QA/None→全拒（「架构裁定件专用，非 AR 角色段」）
5. E4 Path A 契约与 079 实现一致（前缀白名单仅 AR 段）；本单判文本、079 由 QA-241 判实现，未混判
6. E5 重落 DONE（receipts/DONE_DS-AR-071.md，mtime 14:18:49）「重落回执」标注如实、front-matter 正确；裁定件零改码/零改名/未写库、doc-sync 未擅改（移交 PM）
7. J1 three_read DS-AR-070 586 → ok=true、reasons=[]（无命名 reason）；J2 read_artifacts DS-AR-071 → deliverables 含裁定件

### 二、CAVEAT（1，不阻断）
①J3 禁词扫描口径：裁定全文「模棱两可」3 处均为元叙述（判定结论声明「无模棱两可结论」/J3 判据行/R1 反例行），非结论本身模棱两可；裁定给出唯一结论（前缀=裁定-、选 Path A），J3 按「结论用语」判通过，字面保留供复读者区分。

### 三、隔离
只读（文件名正则/grep + three_read 实跑 + sign_gate 纯函数 + git status）；未改代码/数据/交付原文；未 sudo；未 git add/commit/push；取证 data/qa238/（非零，不入 git）。

报告：`流转/复核报告-DS-QA-238-独立复核-DS-AR-071-架构线交付件命名口径裁定-测试质量.md`。
*测试/质量（独立会话） · 2026-12-08 · QA-245 · DS-QA-238 · DS-AR-071 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*

