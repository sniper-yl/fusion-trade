# 交付 · DS-DE-035 · 龙虎榜建表灌库批次（主表灌数 + 席位三表建表零行）· 数据工程

> **承接角色**：数据工程（独立执行，`PM-099 §六`）　|　**台账回合**：`DE-041`（落盘前 `grep -c` 实扫＝0，本单独占）
> **交付时间**：2026-11-13（派单 mtime 2026-11-12 23:18，交付 mtime 晚于派单，R11 时序满足）
> **执行脚本**：`scripts/de035_ingest_lhb.py`（落 `scripts/`，`src/` 零改动）

---

## 〇、人话版结论

**龙虎榜历史数据已经正式进入生产库**：`stock_lhb_detail` 表灌入 **257,087 行**（2005-01-19 ~ 2026-11-11，实测覆盖 **5,484 只 A 股 / 5,123 个上榜日**），来自东财安全子集 270,736 行，剔除了 13,649 行非 A 股（北交所、B 股、可转债——按规矩不纳入）。另外三张「席位表」只把表架子搭好、一行数据都没灌（取席位明细要 44 万次接口调用，属另派单范围；别名表须人工维护；游资名录源未定）。全库其余 24 张既有表一个字节都没动（逐表指纹零变化），备份、副本先验证、可回滚、新锚点全套走齐。

**注意：本表数据对策略线仍是「暂停待恢复」状态（`validation=blocked_pending_resume`），进验证层/当因子不解锁、不消耗轮数、不触样本外。**

## 一、任务范围（照派单，本轮只办两件事）

1. **T1** 主表 `stock_lhb_detail` 建表 + 灌数（DDL 照抄 `交付-DS-AR-024` §四，19 列、3 索引、3 组 CHECK、PK `(code,trade_date,reason)`，未自创列、未 ALTER）。
2. **T2** 席位三表 `stock_lhb_seat`(16列) / `stock_lhb_seat_alias`(9列) / `stock_lhb_hm_map`(11列) **只建表、零行**（DDL 照抄 `交付-DS-AR-025` §四，含各 5/3/3 索引）。

## 二、三项必做转换（派单口径红线，全部实测留痕）

| # | 转换 | 执行与实测 |
|---|---|---|
| ① | 中文列名 → 英文 | parquet 19 列实测全中文，按 `AR-024 §三` 映射 16 列 + 固定值补 3 列（`vendor='eastmoney'`、`source='post_close'`、`source_tag` 原值保留）；`解读`/`as_of_ok` 按 §3.1 裁定不入表 |
| ② | 6 位裸码补前缀 | 实测代码全 6 位无前缀；`60/68`→`sh.`、`00/30`→`sz.`；入库后前缀分布仅 `sh.` 87,153 + `sz.` 169,934 |
| ③ | A 股域物理过滤 | 剔除非 A **13,649 行**，逐前缀留痕（`data/de035/lhb_domain_filter_ledger_de035.json`）：`92`北交所 6,562 / `20`深B 2,868 / `90`沪B 2,699 / `12`转债 926 / `11`转债 593 / `83`其他 1。**加性核对：257,087 + 13,649 = 270,736 ✅**（入库行数实测后确定，未写死） |

`as_of_ok` 过滤按 `AR-024 §3.1` 执行：实测源 270,736 行**全为 True**，故过滤剔除 0 行，行数不因此变化（留痕于 snapshot JSON）。

## 三、DS-DE-008 六步安全通道（生产库 3.56 GB → 3.675 GB）

| 步骤 | 结果 |
|---|---|
| 1 备份 | `data/backup_de035/fusiontrader.db`，**纯净备份**：src/dst md5 双测一致 `22dcb954f54f1d771bace550d95229a6`、字节数 3,561,607,168 一致（manifest 留痕）；备份本体不写入 |
| 2 副本验证 | 从备份另复制 `replica_verify_de035.db`，跑 4 表 DDL + 灌 257,087 行 + 15 项校验全 PASS 后才动主库（禁直写）；验证副本用后即删 |
| 3 主库写入 | `PRAGMA busy_timeout=30000`，建表 + 5 万行/批 executemany，单事务提交 |
| 4 前后指纹 | 流式逐表行数+md5（24 张用户表口径，大表不 fetchall），before/after 全落 `data/de035/` |
| 5 差异核对 | diff 实测：**仅 4 张新表出现，changed=∅、removed=∅，其余 24 表逐表 rows+md5 零变化** |
| 6 新锚点 | `data/fingerprint_after_de035.json`：db md5 `82d035dfb966629ca27fcf6b755b0a9f`、4 新表行数/列数/md5、物理表数 25→29（用户表 24→28）、as-of 时点、旧锚点失效声明 |

## 四、交付核验实证（主库 `mode=ro` 独立重跑，非脚本自述）

- 主表行数 **257,087**（=270,736−13,649，加性成立）；列数 **19**；PK 重复组 **0**
- `CHECK (as_of > trade_date)` 违例 **0**；`trade_date` 格式违例 **0**；未来列（上榜后 1/2/5/10 日）残留 **0**
- 北交所/B 股/转债代码残留 **0**；前缀仅 `sh.`/`sz.`
- `source_tag` 唯一值 `single_source_vendor_crosscheck`；`vendor` 唯一 `eastmoney`；NOT NULL 违例 **0**
- 席位三表行数 **0**、列数 16/9/11 与 AR-025 DDL 一致、无数据填充痕迹
- 表数 25 → **29**（物理表，含 `sqlite_sequence`；用户表 24→28）
- 零越权：`src/` 无晚于派单的改动（find 实扫 0）；未改任何既有表；未判 gate；未恢复策略线；未接北交所

## 五、标注与口径约束（如实登记）

- `source_tag='single_source_vendor_crosscheck'`（单源事实型·vendor 双实现交叉核对）；**全文禁写「双源交叉验证通过」**（`PM-088`）。
- `level_tag='advice'` + `validation='blocked_pending_resume'`：**主表 DDL 定案 19 列中无此两列**，且派单禁自创列/禁 ALTER、registry 属「不改任何既有表」范围 → **两标注落新锚点 JSON + 本交付件 + 台账登记**，未入表。此为派单 §T1 标注要求与 DDL 定案间的客观冲突，按「DDL 照抄不得自创列」优先处置，请 PM 复核确认。
- 表内 `close` 仅供展示参考，**收益/回测一律用 `stock_daily.close`**（`AR-024 §一.9`，R5）；`float_mktcap` 为 vendor 口径，**禁用于市值计算**（§三 15 列口径）——已写入锚点。

## 六、派单内部矛盾处置登记（三处，均按口径更强者执行并留痕）

1. **证据目录名**：派单重命名残留致 §三/§四/提示词写 `data/de034/`、`backup_de034/`、`fingerprint_after_de034.json`，而 T3.6 写 `fingerprint_after_de035.json`。`data/de034/` 已被 registry 单（`DE-040`）占用，混入将污染既有交付。**处置**：证据统一落 `data/de035/` + `data/backup_de035/`，锚点 `fingerprint_after_de035.json`（与 T3.6 一致）。
2. **表数口径**：T3.6 写「29 → 33」有误；验收 §四.3 写「25 → 29」与实测基线（25 物理表）自洽。**处置**：按 **25 → 29** 执行。
3. **脚本名**：派单示例 `scripts/de034_ingest_lhb.py`，为避免与 registry 单脚本混淆，落 **`scripts/de035_ingest_lhb.py`**（派单原文为「如」字例举，不违约束）。

## 七、证据清单（`data/de035/` 与 `data/backup_de035/`）

- `snapshot_de035.json`（源行数/剔除数/入库行数加性等式）
- `lhb_domain_filter_ledger_de035.json`（非 A 域逐前缀剔除留痕）
- `lhb_a_share_transformed_de035.parquet`（转换后待灌快照，可复灌）
- `fingerprint_before_de035.json` / `fingerprint_after_de035.json.tmp_tables` / `fingerprint_diff_de035.json`
- `replica_validation_de035.json`（15 项校验）/ `main_validation_de035.json`
- `validation_FAILED.json`（**诚实保留**：首跑副本校验因校验脚本表数口径误用「过滤 sqlite_%」判 29 得 28 而 FAIL，非数据问题；更正口径后 replica/main 两阶段均 PASS。此文件系过程留痕，非最终状态）
- `backup_de035/fusiontrader.db`（纯净回滚锚点）+ `backup_manifest_de035.json`
- 新锚点：`data/fingerprint_after_de035.json`

## 八、三必答

1. **本单结论**：主表 257,087 行入库、席位三表建表零行，安全通道六步齐、非新表零变化，验收 6 条全过。
2. **下一步归谁**：PM 独立粗评 + 附随独立复核（不占 QA 号）；索引 #138 状态回写归 PM。
3. **未办事项**：席位明细取数（441,098 次调用）另派单；别名人工维护另派单；游资名录源另定。**（本批次明令不办，非遗漏）**

## 九、观察项转呈（非本单修复项，请 PM/架构复核时一并裁定）

- **`board_type` 标记建议（来自并行单 `SL-DEV-003` 口径发现）**：东财龙虎榜同票同日存在「单日榜」与「连续 N 日区间累计榜」两类，金额独立不可相加。本表 PK `(code, trade_date, reason)` 已按 `AR-024` 定案保留两类行、未做 (代码,上榜日) 去重混口径（口径安全）；但**下游若按日聚合会混算两类金额**。`SL-DEV-003` 建议增设 `board_type` 列——本单受「DDL 照抄、不得自创列、不 ALTER」约束未加，**是否另派 DDL 变更单归 PM 裁定**。
- **`市场总成交额`（`market_amt`）口径疑点（同样来自 `SL-DEV-003`）**：该列名实为「个股当日成交额」而非「当日全市场成交额」的可能。本表按 `AR-024` 原值灌入未加工；若确认命名误导，改列名/改注释须另派单（本单不动 DDL）。
- **并行时序如实说明**：`SL-DEV-003`（只读原型）10:15 披露「生产库 10:09:52 变化、疑另一会话执行」——即本单 `DS-DE-035` 主库写入时刻，属**同项目两单并行、互不冲突**（其评估窗口 09:59~10:04 早于本单写入，结果不受影响）。
