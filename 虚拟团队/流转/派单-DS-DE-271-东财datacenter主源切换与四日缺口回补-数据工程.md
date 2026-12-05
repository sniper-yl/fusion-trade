# 派单 DS-DE-271 · 东财 datacenter 主源切换 + 四日缺口回补（数据工程）

> 场景 B（PM 直接派单）｜取号 DS-DE-271 · 索引 #556 · 台账回合 PM-995
> 上游：用户派发指令（2026-12-05）+ `_fundflow_dc_fetch.py` 实测证据 + DC CSV 实证

## 〇、提示词（转发给 数据工程，复制即用）

```
📌 提示词（给 数据工程，DS-DE-271）：
① 身份：你是 FusionTrader 的 数据工程
② 文件：/home/super/workbuddy/fusion-trade/虚拟团队/流转/派单-DS-DE-271-东财datacenter主源切换与四日缺口回补-数据工程.md
③ 性质：回补入库 + 采集链主源切换（方案升级）
④ 必读：
   1. 派单文件 §一~§五（本文件）
   2. data/fundflow_backfill/_fundflow_dc_fetch.py（脚本头部注释含完整实测证据：push2his IP 级拉黑 vs datacenter-web RPT_DMSK_TS_FUNDFLOW 双出口可达、三票×五档×收盘价对拍精确一致、历史≥4 年、12 页/天≈15 秒）
   3. data/fundflow_backfill/fundflow_dc_1130_1204.csv（28,319 行，md5=1967a7ee4d6110a450114b4580b7cc10，5 日×~5,664 含北交所，列与库内 schema 对齐，source='eastmoney_dc'）
⑤ 交付：A. CSV 按 source='eastmoney_dc' 入库堵 11-30~12-04 缺口（北交所按 universe 口径过滤，与 ths/新浪行并存以 source 区分）；B. 每日采集链改造（DC 报表 12 页/天替换 fundflow-daily 链东财逐票步骤，禁新旧并行）；C. push2his 降级为注释路径。新主源链：东财 datacenter → 新浪 ssl_qsfx 备 → 同花顺兜底。R1 零造数；东财既有 19.2 万行零改动（md5+行数对照）。
```

## 一、任务背景（实测证据）

- push2his 逐票端点被东财 WAF **IP 级拉黑**（80 机房+Windows 办公出口，Chrome 指纹亦断连）——逐票路线判死
- datacenter-web 报表 `RPT_DMSK_TS_FUNDFLOW` 双出口实测可达：连续 12 页/天零封禁、与库内东财原生行三票×五档×收盘价精确对拍一致（万元×10000=元）、历史 ≥4 年、按日全市场仅 12 页≈15 秒
- **采集链主源切换方案**：东财 datacenter（主）→ 新浪 ssl_qsfx_lscjfb（备）→ 同花顺（兜底）

## 二、任务 A：DC CSV 回补入库

1. 入库范围：CSV 全量 28,319 行（11-30~12-04 各 ~5,663-5,665）
2. **北交所过滤**：报表含北交所共约 5,664 只/天，项目 universe 口径为沪深 A 股（~5,219）——按 universe 过滤北交所（BJ 前缀剔除），过滤前后行数均写入交付文档
3. **source='eastmoney_dc'** 行级标记；列映射与库内 `stock_l4_fund_flow_eastmoney` schema 对齐（CSV 列已按 schema 组织，直接映射）
4. **并存策略**：与已入库/在途的 ths（12-03/12-04）、新浪（DS-DE-270 在途，11-30~12-04）行并存——**按 source 区分，禁混写**；若同 code+trade_date 已有他源行，本单**仍入库 DC 行**（多源并存是设计，不是冲突）；若 DS-DE-270 先执行，其去重逻辑只补未覆盖 code——两单顺序无论先后，最终态均为三源并存、source 各自标记
5. 幂等：UPSERT by PK（code+trade_date+source 维度），重跑不产生重复行
6. 入库后报告：各日行数（按 source 分列）、总行数变化、北交所过滤行数

## 三、任务 B：每日采集链改造

1. 用 `_fundflow_dc_fetch.py` 改造每日采集链：**替换** fundflow-daily 链（fusiontrader-fundflow-daily.service）的东财逐票步骤为 DC 报表按日拉取（12 页/天，页间隔 1s≈15s/天）
2. **遵守 daily_chain 纪律③ 禁新旧并行**：切换时旧 push2his 路径注释保留（见任务 C），新链路一次切换生效，不留双跑
3. 主备链排布：DC 主源失败（连续 N 页失败）→ 自动切新浪 ssl_qsfx → 再失败切同花顺；切换事件记日志+registry
4. 22:00 fundflow-daily timer 行为不变（错峰 22:00 避开限流高峰），仅内部取数源替换
5. 改造后跑一次当日实证（12-04 或最近交易日），入库行数+source 标记验证

## 四、任务 C：push2his 降级

- push2his 逐票代码保留为**注释/降级路径**（不删除，留证 WAF 拉黑史+降级判据），切换记录写入交付文档

## 五、验收判据（PM 裁定）

| # | 判据 |
|---|---|
| V1 | 11-30~12-04 各日 DC 行入库（北交所过滤后 ~5,219/天），三源并存、source 各自标记 |
| V2 | 东财既有 192,617 行前后 md5+行数零变化 |
| V3 | fundflow-daily 链改造完成：DC 主源+新浪备+THS 兜底，当日实证入库成功 |
| V4 | push2his 降级为注释路径，禁新旧并行 |
| V5 | 交付文档三必答+台账回合齐全 |

## 六、铁律

R1 禁造数｜行级 source 标记｜禁跨源混写（三源并存不互相覆盖）｜东财既有行零改动｜对拍口径不混（DC 对拍为同源口径验证，新浪对拍见 DS-DE-270）

## 七、边界

- **与 DS-DE-270 的关系（R7 注记）**：270 的新浪入库+E2 对拍照常执行（新浪降为备源，对拍结论转为备源量化依据）；本单 DC 主源切换是 PM 已裁定方向（用户指令），270 的"升源建议"议题由本单结论取代——DE 不要在 270 里再提升源裁定，只出对拍证据
- 采集链切换若当日实证失败 → 停手报 PM，不留半切换态
