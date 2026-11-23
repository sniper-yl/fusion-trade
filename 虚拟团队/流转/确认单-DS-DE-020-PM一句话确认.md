# PM 确认单 · DS-DE-020 · stock_st_period 缺口补源执行

- **依据**：`执行确认-DS-AR-015-口径补丁已交付转DS-DE-020补源-PM.md`（PM-180，00:4x）
- **对象**：`DS-DE-020`（索引 `#38`，派单 `派单-DS-DE-020-stock_st_period缺口补源执行-数据工程.md` 11:40 已下发）
- **口径来源**：`口径补丁-DS-AR-015-stock_st_period缺口补口径-架构.md`（2026-11-10 12:09 交付，224 条需补逐条裁定 + 405 条关闭不补）

---

## PM 一句话确认

> **口径裁定已交付合规（224 条需补 + 405 条关闭不补、零越界），数据工程可按派单执行 `DS-DE-020` 补源。**

---

## 执行要点（PM 给数据工程）

| 项 | 要求 |
|---|---|
| 补源范围 | 严按口径补丁 224 条逐条补入 `stock_st_period` |
| start_date/end_date | 由五源回填（新浪>东财>交易所>同花顺>雪球），无源者 `note` 注明「此前状态未知」不伪造 |
| 79 非A股码 | 确认剔除，不得误留 |
| 写库安全 | 沿用 DS-DE-008 六步（备份→副本验证→主库写入→前后指纹→差异核对→新锚点），目录 `data/de020/` |
| 新锚点 | `fingerprint_after_de020.json`（基准 2026-11-14 00:4x，仅 `stock_st_period` + `data_source_registry` 变） |
| 同步 | `data_source_registry` 6 行 candidate 覆盖起止回填、SL-009 总表同步、数据字典 §六 追加注记 |

---

## 边界

- 不改 `data/cninfo_st/`、不 ALTER、不碰策略线/gate/样本外
- 三标记（`level_tag=advice`/`admission: system_only`/`validation: blocked_pending_resume`）不变
- 补源中发现新情况（不在 224 条内）停手回报 PM

---

## 下一步

数据工程执行 → PM 核验 → 附随独立复核（测试/质量） → 结案。

---

*PM-182（2026-11-14 00:4x）*