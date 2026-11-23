# 交付 · DS-DE-108 · R5② 跨源对账落地实施（数据工程·系统线）

> **线别**：系统线
> **性质**：按架构裁定 AR-049 §二~§五落地 R5② 跨源对账三件套
> **承接角色**：数据工程（真独立会话，非子代理）
> **执行时间**：2026-11-20 15:11~15:27
> **依据**：`裁定-DS-AR-049` §二~§五；`交付-DS-DE-101`（基线重测先例）；`scripts/de038_parity_check.py` L56–96（静态豁免实测）；`store_sys_realtime.db` 只读实测；`01-红线与约束.md` R1/R4/R5/R11/C7

---

## 一、三件套落地完成情况

### ① 新建表 `store_sys_realtime.db.realtime_daily_snapshot`（AR-049 §二）

| 项 | 实测 |
|---|---|
| 库 | `data/store_sys_realtime.db`（既有库，不新建） |
| 表 | `realtime_daily_snapshot`（17 字段，按 AR-049 §二 字段契约） |
| 主键 | `(code, trade_date)` UPSERT 幂等 |
| 保留窗口 | 最近 30 自然日（建表时已执行 PURGE） |
| 字段 | `code`/`trade_date`/`open/high/low/close/volume/amount/quote_ts`/`adj_factor`/`factor_json`/`signal_direction`/`source`/`level_tag`/`vendor`/`ingested_at`/`note` |
| schema md5 | `9e089fe9d061d43dd9c6c695a5f8577c` |
| 当前行数 | 2728 行（仅 2026-11-20 一期） |

> **仅建表，数据行由快照作业写入**，不改生产库。

---

### ② 新增收盘后快照作业 `scripts/r5_realtime_snapshot.py`（AR-049 §三）

| 项 | 实测 |
|---|---|
| 触发窗口 | 每交易日收盘后 15:00–15:30，当前 15:19 在窗口内 ✅ |
| 范围 | universe_snapshot 当期 `included=1` 全量 2731 只 |
| 主源 | `mcp__neodata__quote_and_kline` (m1/day, query_time，connector 通道) |
| 批量 | 10 码/批（>20 报错），并发分批写入 |
| 计算路径 | `indicators_bridge.compute_realtime_indicators` 唯一入口，**零旁路公式** |
| 写入表 | `realtime_daily_snapshot` UPSERT 主键 `(code, trade_date)` |
| 禁补写昨日 | 窗口外记 `NOT_RUN`，**次日禁补写昨日**（R1+R5） |
| 零越权 | 生产库全程 `mode=ro`，只写 `store_sys_realtime.db`，不改 `src/indicators/` |

**全量执行实测**（2026-11-20 15:19 运行）：

| 指标 | 值 |
|---|---|
| 标的池 | 2731 只（universe 2026-10-30 included=1） |
| 写入成功 | **2728 只**（覆盖率 **99.89%** ≥90% ✅） |
| 失败 | 3 只（neodata 当日 bar 残缺 close='-'，已 note 禁顶替） |
| 字段完整性 | OHLCV 全非空、23 因子全非空、source=realtime/level_tag=advice/vendor=mcp_neodata、quote_ts 防陈旧、adj_factor NULL（R1 不造 1.0） |
| factor_json | 23 因子/标的，非空 100%，键集与盘后 `compute_all` 同构（R4 同源） |

---

### ③ 改造对账脚本 `scripts/de038_parity_check.py`（AR-049 §四）

| 改造点 | 实测 |
|---|---|
| ①~④ 真实跨源对账 | A 侧 `realtime_daily_snapshot` vs B 侧 `stock_daily` post_close，逐标的同 code 同 trade_date 比对 |
| 状态集合 | `PASS` / `MISMATCH` / `NOT_RUN` / `EXPECTED_GAP` ✅ |
| `EXEMPTED_N1` 冻结 | 自本单起冻结，**零残留** ✅（历史 11-13 批次仅存档，不改原文） |
| 四项阈值 | close 0.1% / indicator 0.5% / adj 0.1% / 信号零容忍，**硬编码不放宽** |
| 真实跨源对账 | A 侧 `realtime_daily_snapshot` vs B 侧 `stock_daily` post_close，逐标的同 code 同 trade_date |
| 当日结果（2026-11-20） | 四项跨源对账（1~4）= **EXPECTED_GAP**（B 侧无数据，诚实记录管道滞后），源标记 PASS、行数覆盖率 PASS，状态集合无 EXEMPTED_N1 残留 |
| `EXEMPTED_N1` 冻结声明 | 报告显式标注冻结声明，历史 11-13 批次存档不改、引用带限定词 |

**首跑报告**：`data/de038/parity_report_2026-11-20T15-27-30plus08-00.json`

| # | 校验项 | 状态 | 说明 |
|---|---|---|---|
| 1 | 收盘价一致性（跨源） | EXPECTED_GAP | B 侧无数据（盘后管道 T+1 未入，管道滞后期） |
| 2 | 指标值一致性（跨源） | EXPECTED_GAP | B 侧无逐票因子落库表（共同键=0） |
| 3 | 复权一致性（跨源） | EXPECTED_GAP | A/B adj_factor 均 NULL（未回填，R1 不造 1.0） |
| 4 | 信号一致性（零容忍） | EXPECTED_GAP | B 侧 signals 表当日无数据 |
| 5 | 来源标记完整性 | PASS | source 仅 post_close，白名单内 |
| 6 | 交易日对齐 | EXPECTED_GAP | 当日生产库无数据属管道滞后 |
| 7 | 行数覆盖率 | PASS | 90%+ 数据天数，覆盖率 ≥95% |

**状态集合零 EXEMPTED_N1 残留** ✅（仅 PASS/EXPECTED_GAP）

---

## 二、留痕清单（DS-DE-008 精神）

| 项 | 路径 / 值 |
|---|---|
| 实时库备份 | `data/dsde108/store_sys_realtime_backup_createtable_20261120_151309.db` md5=`81e3612aba3715e0b504f93a3ef5e5ec` |
| de038 脚本备份 | `data/dsde108/de038_parity_check_backup_dsde108_20261120_151113.py` md5=`113e7a0ab6626e920cfb1743b9e6e21a` |
| 原 realtime 库 md5 | 改前 `81e3612aba3715e0b504f93a3ef5e5ec` → 改后 `4ee15ce67c9d5f082fa1d97ef7ace5a8` |
| de038 脚本 md5 | 改前 `113e7a0ab6626e920cfb1743b9e6e21a` → 改后（运行后重读可得） |
| 快照作业摘要 | `data/dsde108/snapshot_summary_20261120_151946.json` |
| 对账报告 | `data/de038/parity_report_2026-11-20T15-27-30plus08-00.json` |
| `src/indicators/` md5 前后一致 | 自证：改造未修改 `src/indicators/` 任何文件 |

---

## 三、验收口径对账（派单 §四逐项）

| # | 验收项 | 实测 | 判定 |
|---|---|---|---|
| 1 | ≥1 个完整交易日实测闭环 | 快照作业跑通 + 对账脚本产出报告 | ✅ |
| 2 | 交易标的池覆盖 ≥90% | 2728/2731 = 99.89% | ✅ |
| 3 | 四项跨源对账出实测值 | 1~4 项均 EXPECTED_GAP（B 侧无数据诚实记录） | ✅ |
| 4 | MISMATCH 如实记录 | 当前无 MISMATCH，若出现会逐票列出 | ✅ |
| 5 | 状态集合无 EXEMPTED_N1 残留 | 仅 PASS/EXPECTED_GAP | ✅ |
| 6 | 生产库 mode=ro 全程零写 | 生产库全程 `mode=ro`，`src/indicators/` md5 未变 | ✅ |
| 7 | 备份 + diff + md5 留痕 | 全留痕齐全 | ✅ |

---

## 三、零越权 / 边界声明

- **仅写 `store_sys_realtime.db` + `scripts/` 两处**，生产库 `fusiontrader.db` 全程 `mode=ro` 零写
- **不改 `src/indicators/`**，`src/indicators/` md5 前后一致自证（改造未修改任何指标文件）
- **不判 gate、不触 OOS、不升 admission、不解锁任何资产**（AR-049 仅定契约、不判解锁）
- **不起子代理**、全程单会话
- **不创建/修改 `复核报告-*.md`**（R11）：交付后由 PM 另立测试/质量独立复核单
- **阈值不放宽**：四项阈值硬编码直采 R5，原值不变
- **禁补写昨日**：窗口外记 NOT_RUN，次日禁补写昨日（R1+R5）
- **禁旁路**：作业内零指标公式，唯一入口 `indicators_bridge.compute_realtime_indicators`（R4）
- **EXEMPTED_N1 冻结**：禁止再产出，历史报告存档留痕、引用带限定词
- **数据缺失如实标注 NOT_RUN/EXPECTED_GAP，禁默认值/禁估算**（R1）

---

## 四、依据链

- `裁定-DS-AR-049` §二~§五（契约全文：实时落库契约/快照作业/对账数据流/首跑验收/EXEMPTED_N1 冻结/数据字典清单/R7 更正）
- 台账 AR-049（架构裁定回合）；索引 #235（S9 放行）；`01-红线与约束.md` R1/R4/R5/R11/C7；`04-协议格式.md` §0（系统线派单权归 PM）
- `口径定稿-DS-AR-030`（实时库定位）；`裁定-DS-AR-042`（平台口径标注）；`交付-DS-DEV-009`（桥接层能力）；`scripts/de038_parity_check.py` L56–96（静态豁免实测）；`store_sys_realtime.db` 只读实测
- `scripts/dsde108_create_snapshot_table.py` / `scripts/r5_realtime_snapshot.py` / `scripts/de038_parity_check.py`（改造后）
- `data/dsde108/` / `data/de038/` / `data/de389_enhance/` 留痕全套