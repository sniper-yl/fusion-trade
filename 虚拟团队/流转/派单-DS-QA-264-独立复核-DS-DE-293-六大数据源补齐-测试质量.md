# 派单：DS-QA-264 · 独立复核 DS-DE-293（六大数据源补齐）

> **复核单号**：DS-QA-264｜**复核对象**：DS-DE-293（索引 #614，承接角色=数据工程）｜**派发角色**：PM｜**承接角色**：测试/质量
> **源派单**：PM-1240 立单 `虚拟团队/流转/派单-DS-DE-293-六大数据源补齐-数据工程.md`（§三 E1~E6 + §四 R11 适用）｜**粗评件**：`虚拟团队/流转/粗评-DS-DE-293-六大数据源补齐-PM.md`（PM-1263）
> **交付件**：`虚拟团队/流转/交付-DS-DE-293-六大数据源补齐-数据工程.md`｜**取证**：`data/dsde293/`（11 件）+ 写前快照 `data/dsde293/snapshots/backup_prod_dsde293_20261210_171050.db`
> **结案预取**：PM-1245（沿用，不改）｜**R11 适用**：适用（写库建表，05 §四）

## §一 复核目标
独立复核数据工程交付的**六大数据源落库**（9 张新表 / 37.6 万行 / 既有 58 表零改动），判据 = 源派单 §三 E1~E6（**不得改动判据**），以独立复跑与库内只读复算为准，**不采信开发/PM 自述**。

## §二 复核判据（对应源派单 §三）

- [ ] **E1 六项数据源落库齐全**：9 张新表（`sector_heat_calendar` / `moneyflow_sector` / `board_history` / `board_calendar` / `backtest_equity_snapshot` / `backtest_equity_monthly` / `param_scan_results` / `settings_kv` / `settings_history`）存在且行数与交付件声明一致；表/字段/路径与端点契约 `data/dsde293/data_source_spec.json` 对账；**缺失项按顾问口径标注 + 优雅降级，不造数**。
- [ ] **E2 改造路径对齐原系统逻辑**：既有端点返回逐字不变；`web/server.py` 0 行改动；无新增违禁功能面。
- [ ] **E3 参数与内容准确性**：审计面新增 `source_tag`/`caliber_note`/`ingested_at` + `settings_history`，既有审计/日志格式未改；实时连续性规则未变更则无 AD 更新需求；异常单显式提示。
- [ ] **E4 性能与降级**：每日/单次上限 + 冷却 + 超限 429 + 告警落 `data/daily_chain/alerts.jsonl`；数据不充分时降级**显式揭示**（不静默）。
- [ ] **E5 六张交付件落盘**：变更清单 / 魔改补偿 / 审计留痕 / 日志规范 / 布防方案 / 数据源补齐 **逐件在位且非拷贝**。
- [ ] **E6 回归与重算**：既有 58 表逐表逐行 sha256 **差异 = 0**；`PRAGMA quick_check=ok`；回测净值/月度指标重算与落库一致；参数扫描端点仍可读。

## §三 PM 亲核基线（仅作对照，须独立复跑）
- 只读复算基线：新表行数 131543 / 4234 / 231083 / 8736 / 545 / 66 / 20 / 43 / 43；58 表写前写后摘要差异 0；`reconciliation.json` verdict=PASS、`existing_tables_changed=[]`。
- **缺口 2 项**（kth 点位、`message_holders_ticker`）按「标注 + 优雅降级」判，**不因缺口本身判 FAIL**；但出现**造数 / 静默填 0 / 改动既有表 / 篡改既有端点返回** → 立即判 FAIL。
- **只读纪律**：复核全程库访问只读（`file:…?mode=ro` + `PRAGMA query_only=1`），**禁写 PROD**；`md5sum data/fusiontrader.db` 复核前后须一致（若不一致，先排除定时任务外部写入并说明，不得直接判 FAIL）。

## §四 产出与边界
- **产出**：`虚拟团队/流转/复核报告-DS-QA-264-独立复核-*-测试质量.md`（结论 PASS/FAIL + 逐条判据 + 命令与原样输出）+ `orchestrator/v1/sessions/qa/DONE_DS-DE-293.md`（front-matter 必含 `task_id` / `stage` / `role: qa`，由执行方会话自落盘，骨架不代写）。
- **边界**：QA **不代签 PM close**、不改索引/流水/台账主表；结案评审（`test-review/close`）由 PM 对照本报告结论签字。
- **台账**：QA 自行追加回合（QA-256），登记「DS-DE-293 R11 独立复核 PASS/FAIL（测试/质量）」。

*项目经理（PM） · 2026-12-10 · PM-1263 · 派 R11 DS-QA-264（判据取源派单 §三，未改）*
