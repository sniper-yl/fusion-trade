# 派单-DS-DE-086｜宏观 CPI/PMI/无风险利率 + 龙虎榜三附表补齐（数据工程）

| 项 | 内容 |
|---|---|
| 单号 | DS-DE-086 |
| 承接 | 数据工程会话 |
| 派单 | PM-309（2026-11-19 00:5x） |
| 优先级 | P2 |
| 状态 | 已派单·待交付 |
| 对应缺口 | DA-BASE-10 无风险利率/宏观(CPI/PMI) blocked；DA-STR-11 龙虎榜 seat/seat_alias/hm_map 三附表 0 行 |

## 一、定位
两件"本地可补、成本可控"的事实型数据补齐。宏观用于算夏普/超额基准的轻量输入；龙虎榜三附表把已入库 detail（257,087 行）的席位/别名/游资映射补上，解 DA-STR-11 的"附表空"遗留。**不改已有数据、不碰策略线准入。**

## 二、背景（PM 实测）
- akshare 1.18.97 接口**全部在场**：`macro_china_cpi`、`macro_china_pmi`、`stock_lhb_detail_em`、`stock_lhb_stock_detail_em`、`stock_lhb_jgmmtj_em`、`stock_lhb_hyyyb_em`。
- `stock_lhb_detail` 已有 257,087 行（最新 2026-11-11 持续入库）；`stock_lhb_seat`/`seat_alias`/`hm_map` 三表结构已建、**0 行**。
- 无风险利率：国债收益率曲线可用 akshare `bond_zh_us_rate` 或 NeoData 利率接口，本单探测后择优。

## 三、任务
1. **宏观 CPI/PMI**：`macro_china_cpi`/`macro_china_pmi` 实测取数，落表 `macro_indicator`（如无则新建，含 indicator/period/value/as_of/source_tag）。**as-of 按公布日**（非统计月），禁前视。
2. **无风险利率**：探测 akshare `bond_zh_us_rate` / NeoData 利率接口，取 10 年期国债收益率落表或文件，标注 as-of 与来源；与现有 `store_sys_benchmark.db` 是否重复须查明，重复则不重复入库只在报告说明。
3. **龙虎榜三附表**：基于已入库 detail 的席位字段 + `stock_lhb_stock_detail_em`/`jgmmtj_em` 补 `stock_lhb_seat`（席位明细）、`seat_alias`（席位别名归并）、`hm_map`（游资映射）；剔除未来收益列（既有口径）。别名/映射若需人工规则，规则须写进交付件可审计。
4. **登记**：走 DS-DE-008 六步（备份→副本验证→写入→重取指纹→抽查→回写），registry 新增/更新对应行标 `admission: system_only`（事实型展示，单源可入但不自升 validation）。资产总账状态提请守门人刷新，本单不改其文件。

## 四、业界参考
【适配】——宏观 CPI/PMI 与国债收益率为公共统计事实（国家统计局/中债），单源可入；龙虎榜席位明细为交易所公开数据、席位归并为行业通行做法，本项目按 DA-STR-11"剔未来列"既有口径适配。

## 五、验收口径
- 三接口 + 利率源逐一实测有输出、字段/as-of 写明、可复跑脚本落 `data/de086/`。
- 龙虎榜三附表行数 > 0、与 detail 席位可关联、未来收益列 0 命中。
- 无风险利率与 benchmark 库重复与否有明确结论。
- 六步留痕齐全、指纹重取、未触 OOS 2026-11-06、未改 registry validation 行状态。
- 三必答字段齐全。

## 六、禁止事项
- 不得把统计"月"当 as-of 公布日、不得引入未来信息。
- 不得自判 admission/gate、不得改守门人资产总账文件。
- 不得写 `src/`、不得改历史复权价、不得触样本外封存区。

## 七、依据
用户 2026-11-19 00:4x 指令「本地能补的数据补齐」；PM-015（事实型单源可入）；SL-009 §6.6 准入 8 问；DS-DE-008 六步；DA-STR-11 剔未来列口径；01-红线 R1/R4/R5/R11；PM 实测 akshare 接口在场。
