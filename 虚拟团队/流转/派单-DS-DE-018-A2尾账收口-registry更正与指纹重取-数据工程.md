# 派单 · DS-DE-018 · A2 尾账收口：registry 覆盖声明更正 + 指纹重取 + 台账回合补记（数据工程）

> **发单**：PM（`PM-036`，2026-11-09 17:0x）　|　**承接**：数据工程　|　**线别**：系统线数据工程（AD-026）
> **性质**：小单（预计半小时量级）。**只碰 `data_source_registry` 的 `stock_daily` 一行 + 重取一份指纹文件 + 台账补记一节**。不重跑 ETL、不改代码、不动数据。
> **编号**：DE 段派单 `DS-DE-015` 空号不回填（沿用 PM-033 先例）；**`DS-DE-017` 已同时派发**（westock L4 证伪实测，架构 `交付-DS-AR-010` §八 建议号与 PM 核对一致），本单取 **`DS-DE-018`**。与 017 **相互独立、可先可后**。

---

## 〇、执行前必读（状态入口纪律）

先查 `虚拟团队/流转/00-任务闭环索引.md`。本单为**新单派发**（索引 #29），非重复交办。执行前把本文件路径贴一次确认。

---

## 一、背景：A2 前扩数据全过，只剩登记尾账

PM-035 已实测 A2 前扩：V1 `stock_daily` **14,196,628 行**（+290,935）、V2 起点 `2010-01-04`、V3 窗口 144 个交易日、回归四项全过、与备份对拍零丢失。**数据面已验收通过，本单不重跑任何 ETL。**

但 `DS-DE-008` A2 指令 §3.4 / 验收 **V4 未过**：`stage_daily()` 不写 registry，事后 UPDATE 时把 `cover_start` 手抄成了 `START` 常量值 `2010-01-01`，而实际最小交易日是 `2010-01-04`；同一行 `notes` 三处数字未同步。指令原文写明了「用子查询取值而不是硬编码」，本次未照做。

另发现一处**落盘 ≠ 送达**：`交付-DS-DE-016` 首屏自述台账回合 `DE-015`，但 PM-036 实测台账**查无 `## 回合 DE-015`**（DE 段正文只到 `DE-009`）。补救责任在 DE（与 `DS-DE-016` 附-2 的 DE-003 同类，本单一并补）。

---

## 二、任务清单（3 项，逐项带验收）

### T-1 registry `stock_daily` 行更正（UPDATE 仅 1 行）

**现状（PM-036 实测 16:5x，为唯一基线）**：

```
('stock_daily','core','2010-01-01','2026-11-06','daily','ok',
 '通达信本地导出 D:/new_tdx/vipdoc/{sh,sz}/lday/*.day；入库窗口 START=2010-08-06 END=2026-12-31（本地文件实际至 2026-11-06）。vendor=[tdx_local]，source=[post_close]。DS-DE-008 A2 灌库后，13,905,693 行，5,491 distinct codes，72 只 NO_DATA 已登记 dirty。')
```

**要求改为**：

1. `cover_start = (SELECT MIN(trade_date) FROM stock_daily)` —— **必须用子查询**，预期结果 `2010-01-04`。禁止手抄任何日期字面量。
2. `cover_end` 不动（现值 `2026-11-06` 已正确）。
3. `notes` 三处同步（其余文字保留原样）：
   - `入库窗口 START=2010-08-06` → `START=2010-01-01`（与 `src/data/universe_etl.py` L48 现行常量一致，执行前先 `grep -n "^START" src/data/universe_etl.py` 贴输出自证）；
   - `13,905,693 行` → 子查询实算 `stock_daily` 当前行数（预期 **14,196,628**，仍须查询取值）；
   - `5,491 distinct codes` → 子查询实算 `COUNT(DISTINCT code)`（预期 **5,498**）；
   - 句末追加一句留痕：`PM-035 更正：A2 前扩后 cover_start 以 MIN(trade_date) 子查询回写。`
   - `72 只 NO_DATA 已登记 dirty` **保留不动**（历史归因，不得删除；现行 `etl_state.daily` 为 `loaded=5498 skipped=65`，差异属 A2 补了 50 只创业板历史后剩余跳过数变化，不归本单裁）。

**验收 W1**：`SELECT cover_start, cover_end FROM data_source_registry WHERE name='stock_daily'` 输出必须**逐字等于** `SELECT MIN(trade_date), MAX(trade_date) FROM stock_daily` 的输出，且 `cover_start = '2010-01-04'`。
**验收 W2**：`SELECT notes FROM data_source_registry WHERE name='stock_daily'` 不再含 `2010-08-06`、不再含 `13,905,693`、不再含 `5,491`。
**验收 W3**：registry 行数仍 = **15**；除 `stock_daily` 一行外，其余 14 行逐字段不变（改前先 `SELECT * FROM data_source_registry ORDER BY rowid` 存证，改后对比贴 diff 结论）。

### T-2 重取全库指纹锚点

**现状**：`data/fingerprint_after_dsde008_a2.json`（16:21:32）的 `data_source_registry` md5 = `20a00560ef514595c952b25e01bae06b`——PM-036 已验证它与 T-1 之前的库**逐字一致**，即锚点取在 V4 UPDATE 之后、**锚的是错值**。T-1 更正后该 md5 必变 → 旧锚点按 `AR-002` 自动失效。

**要做**：T-1 完成后（顺序不可反），执行

```
python scripts/db_fingerprint.py data/fusiontrader.db > data/fingerprint_after_dsde018.json
```

**验收 W4**：新文件存在；`stock_daily` 段 rows = **14,196,628**；`data_source_registry` 段 rows = **15** 且 md5 **≠** `20a00560…`（变了才对）。
**验收 W5**：旧锚点 `fingerprint_after_dsde008_a2.json` **不删除、不改写**（留痕），在回执中注明「已被 `fingerprint_after_dsde017.json` 取代」。

### T-3 台账补记 `## 回合 DE-015`

按 `DS-DE-016` 交付首屏自述的口径（「台账回合：DE-015」），在 `05-台账.md` 末尾**追加** `## 回合 DE-015`，内容 = DS-DE-016 整改的摘录（7 条 + A1~A7 结论），末尾注明「原回合未及时落盘，本条为 11-09 补记」。**若你已在本单前自行补写，回执说明落点即可，不重复写。**

**验收 W6**：`grep -c "^## 回合 DE-015" 虚拟团队/05-台账.md` = **1**。

---

## 三、硬约束（7 条）

1. **只碰 `stock_daily` 这一行 registry**，其余 14 行零字节变更；
2. 写库前备份 `data/registry_backup_de017.json`（全表 dump）；
3. 不重跑 `stage_daily()`、不动 `etl_state`、不动 `stock_daily` 数据本身；
4. 不改 `src/` 任何代码；
5. 不判准入、不签字、不碰策略线（暂停维持）；
6. 台账与指纹追加写，**不覆盖不删除历史文件**；
7. 交付报告四段式：做了什么（贴 W1~W6 原始输出）/ 没做什么 / 发现的问题 / 下一步建议。

## 四、禁止事项

- 禁止再次手抄日期字面量（T-1 的全部意义就是用子查询杜绝这件事）；
- 禁止把 `skipped=65` 与 `72 只 NO_DATA` 的差异「顺手」改成一致——那是历史归因文本，本单不裁；
- 禁止把本单与 `DS-DE-015`（分钟库）或 `DS-DE-016` 混做。

**依据**：`PM-035` §四（A2 验收与 V4 错误登记）、`PM-036`（本单派发核实）、`指令-DS-DE-008-A2口径变更` §3.4、`AR-002`（指纹锚点声明须与实测一致）、`R11`。
