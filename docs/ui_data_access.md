# FusionTrader UI 数据接入规范文档

> **版本**：2026-11-18（DS-DE-078 产出）
> **库**：`data/fusiontrader.db`（生产库，**仅允许 `mode=ro` 只读连接**）
> **说明**：本文档列出 UI/看板可直接读取的数据面、禁用字段、分页索引建议与只读账号建议。凡标注「不可用」的表/字段，**不得在 UI 展示**，亦不得在前端做降级兜底。

---

## 一、可用数据面清单（按业务域分组）

### 1. 行情与市值核心表（quality_status = `ok`）

| 表名 | 行数 | 关键字段 | 用途 | 采样查询 |
|---|---|---|---|---|
| `stock_daily` | 14,196,628 | `code, trade_date, open, high, low, close, volume, amount, vendor, source` | 日线 K 线、技术指标基础 | `SELECT * FROM stock_daily WHERE code='sz.000001' ORDER BY trade_date DESC LIMIT 20` |
| `daily_market_cap` | 14,155,022 | `code, trade_date, circulating_mv, source_tag` | 流通市值、选股筛选 | `SELECT * FROM daily_market_cap WHERE code='sz.000001' ORDER BY trade_date DESC LIMIT 20` |
| `trade_calendar` | 4,128 | `trade_date, is_open` | 交易日判定、对齐 | `SELECT * FROM trade_calendar WHERE trade_date BETWEEN '2026-11-01' AND '2026-11-30'` |
| `stock_meta` | 5,563 | `code, name, exchange, ipo_date, out_date, status, is_st, listing_days, source_tag` | 基础信息、次新/退市剔除 | `SELECT * FROM stock_meta WHERE status='正常' AND is_st=0` |

### 2. 股本与财务派生（quality_status = `ok` / `system_only`）

| 表名 | 行数 | 关键字段 | 用途 | 备注 |
|---|---|---|---|---|
| `share_capital` | 205,774 | `code, change_date, total_shares, circulating_shares, change_reason, source_tag` | 股本变动历史、市值复权 | 覆盖 1988-09-16 ~ 2026-11-11，含退市票段 |
| `stock_st_history` | 2,496,693 | `code, trade_date, is_st, source_tag` | 每日 ST 标记 | 可做 ST 区间重建 |
| `stock_st_period` | 1,359 | `code, start_date, end_date, status, basis, source_tag, ann_date, note` | ST 区间（系统线准入，策略线暂停） | `admission: system_only`，**仅当前快照，禁历史回测** |

### 3. 成分池与选股基础（quality_status = `ok`）

| 表名 | 行数 | 关键字段 | 用途 |
|---|---|---|---|
| `universe_snapshot` | 1,123,726 | `rebalance_date, code, included, exclude_reason, circulating_mv_at_screen, rule_version, n_cross_section, level_tag` | 月末调仓日成分股、流动性/市值筛选 | 202 期（2010-01-29 ~ 2026-10-30） |

### 4. 行业分类（quality_status = `admission: system_only`，**仅当前快照，禁历史回测**）

| 表名 | 行数 | 关键字段 | 用途 | 限制 |
|---|---|---|---|---|
| `stock_industry` | 5,667 | `code, tdx_industry_code, sw_industry_code, tdx_l1~3, sw_l1~3, source_tag` | 个股行业映射 | `snapshot_date=2026-11-11`，**禁历史回测行业中性化（L23 前视）** |
| `industry_tree` | 568 | `taxonomy, level, code, name, source_tag` | 行业树结构 | 同 `stock_industry` 限制 |
| `zs_index` | 604 | `block_code, block_name, source_tag, snapshot_date` | 证监会/申万指数块 | 同限制 |

### 5. 概念属性（quality_status = `admission: system_only`，**仅当前快照，禁历史回测**）

| 表名 | 行数 | 关键字段 | 用途 | 限制 |
|---|---|---|---|---|
| `concept_block` | 799 | `block_code, block_name, source_tag, snapshot_date` | 概念板块列表 | `snapshot_date=2026-11-11`，**禁历史回测概念判定（L23 前视）** |
| `concept_membership` | 125,444 | `code, block_code, vendor, source_tag, snapshot_date` | 个股-概念隶属 | 同限制，**策略线历史概念因子须另立 DA-STR-*** |

### 6. 龙虎榜（已落库，含 `as_of` 字段）

| 表名 | 行数 | 关键字段 | 用途 |
|---|---|---|---|
| `stock_lhb_detail` | 257,087 | `code, trade_date, reason, name, close, pct_chg, net_buy_amt, buy_amt, sell_amt, lhb_amt, market_amt, net_buy_ratio, lhb_amt_ratio, turnover_rate, float_mktcap, as_of, source_tag, vendor, source, level_tag` | 龙虎榜详情、资金流向 | 含 `as_of` 字段，**可用于前视校验** |

> 以下 3 表当前**为空**，保留结构供未来扩展，UI 可忽略：
> - `stock_lhb_seat`（席位明细）
> - `stock_lhb_hm_map`（华盟映射）
> - `stock_lhb_seat_alias`（席位别名）

### 7. 信号与选股结果（演示数据，少量）

| 表名 | 行数 | 关键字段 | 用途 |
|---|---|---|---|
| `signals` | 14 | `ts, code, signal_type, confidence, trigger_factor, position_suggestion, source` | 信号触发记录 | 仅演示数据，`source=post_close` |
| `selection_results` | 16 | `ts, batch, code, rank, score, factor_contributions, factor_library_status, source` | 选股排序结果 | 仅演示数据 |

---

## 二、不可用 / 受限数据面（**严禁在 UI 展示**）

| 表 / 数据族 | 原因 | 处置 |
|---|---|---|
| **分钟线 5m** | 未入生产库（注册表无 5m 表），`DA-STR-06 partial` 未准入 | 文档标注「不可用」，不得列入可用数据面 |
| `DA-CMN-14-validation` (业绩预告) | `admission: pending`（单源、待第二数值源） | 标注「不可用」 |
| `DA-CMN-17-validation` (回购明细) | `admission: pending`（单源、待第二数值源） | 标注「不可用」 |
| `DA-CMN-09/12` 历史回测用途 | 显式标注「禁历史回测/禁 L23 前视」 | 仅允许展示**当前快照**，禁止做历史中性化/因子 |
| `DATA-033~038` (candidate 实时/快照源) | `declared_unverified`（未实测验证） | 标注「不可用」 |
| `baostock` core 源 | `declared_unverified`（未实测验证） | 标注「不可用」 |
| `factor_validation_results` | 策略线验证中间产物，非 UI 展示层 | 不纳入 UI 数据面 |
| `quality_ledger` / `dirty_data_ledger` | 内部质量台账 | 不纳入 UI 数据面 |
| `backtest_*` / `trade_log` / `trade_abandoned` / `position_snapshot` | 回测/实盘内部记录 | 不纳入 UI 数据面 |
| `custom_factor_registry` / `strategy_iteration_count` | 空表/策略线内部 | 不纳入 UI 数据面 |
| `etl_state` | 运维状态表 | 不纳入 UI 数据面 |

---

## 三、OOS 样本外封存边界

- **封存截止**：2026-11-06（含）
- **含义**：2026-11-06 之后的交易日数据属于 **OOS 封存区**，**严禁**用于任何训练/调参/因子筛选/展示为「验证通过」的依据
- **UI 侧表现**：若前端展示回测区间，**必须在界面明示**「2026-11-06 后为样本外封存区，数字仅供参考，不构成验证结论」
- `backtest_results` 表中 `end_date` > `2026-11-06` 的记录（如 id=2,3,5,7,9），**不得在 UI 做「验证通过」展示**

---

## 四、禁用字段清单（来自 `data_source_registry.notes` 中的「禁写/禁用/L23 前视」标记）

| 表/数据族 | 禁用字段 / 禁用用途 | 来源依据 |
|---|---|---|
| `stock_lhb_detail` | 无禁用字段，**但需读 `as_of` 做前视校验** | 表结构自带 `as_of` |
| `DA-CMN-09/12` (行业/概念) | **禁用于历史回测**（行业中性化、概念因子历史判定） | `notes` 含「禁历史回测」「L23 前视」 |
| `stock_st_period` | **禁用于策略线历史回测**（仅系统线准入） | `admission: system_only` + notes |
| `stock_st_history` | 可用，但需配合 `trade_calendar` 对齐 | 无显式禁用 |
| 所有 `admission: pending` 数据 | **禁写入 UI 任何可用列表** | 派单禁止事项 |
| 5m 分钟线 | **全禁用**（未入库） | 派单禁止事项 |

---

## 五、分页与索引建议（UI 查询性能）

| 表 | 推荐索引（仅供参考，**不得写生产库**，如需在副本/slim 库建） | 分页策略 |
|---|---|---|
| `stock_daily` | `CREATE INDEX idx_sd_code_date ON stock_daily(code, trade_date DESC)` | 按 `code` + `trade_date` 双向游标分页 |
| `daily_market_cap` | `CREATE INDEX idx_dmc_code_date ON daily_market_cap(code, trade_date DESC)` | 同 `stock_daily` |
| `universe_snapshot` | `CREATE INDEX idx_us_rebal_code ON universe_snapshot(rebalance_date, code)` | 按 `rebalance_date` 期次分页 |
| `stock_lhb_detail` | `CREATE INDEX idx_lhb_code_date ON stock_lhb_detail(code, trade_date DESC)` | 按 `code` + `trade_date` |
| `concept_membership` | `CREATE INDEX idx_cm_code_block ON concept_membership(code, block_code)` | 按 `code` 或 `block_code` |
| `signals` / `selection_results` | 无需索引（行数极少） | 全量加载 |

> **注意**：生产库**无写权限**，上述索引仅在开发/测试副本库（如 `data/fusiontrader_slim.db`）建立。

---

## 六、只读账号 / 连接建议

- **连接串**：`file:data/fusiontrader.db?mode=ro&cache=shared`
- **Python**：`sqlite3.connect("file:data/fusiontrader.db?mode=ro", uri=True)` + `conn.execute("PRAGMA query_only=1")`
- **线程安全**：启用 `cache=shared` + WAL 模式（生产库已为 WAL），多线程只读共享连接池
- **超时**：`timeout=30` + `PRAGMA busy_timeout=30000`（防锁等待）
- **只读强制**：应用层**禁止**拼接 `?mode=rw` 或 `?mode=rwc`；若需写入，走数据工程 DS-DE-008 六步流程

---

## 七、采样查询速查（可直接复制到脚本/Notebook 验证）

```sql
-- 1. 最近 20 个交易日某股票日线
SELECT trade_date, open, high, low, close, volume, amount
FROM stock_daily
WHERE code = 'sz.000001'
ORDER BY trade_date DESC LIMIT 20;

-- 2. 某调仓期成分股（含市值）
SELECT u.code, m.name, u.circulating_mv_at_screen
FROM universe_snapshot u
JOIN stock_meta m ON u.code = m.code
WHERE u.rebalance_date = '2026-10-30' AND u.included = 1
ORDER BY u.circulating_mv_at_screen DESC LIMIT 50;

-- 3. 龙虎榜最近 5 日某股票（含 as_of 前视校验）
SELECT trade_date, reason, net_buy_amt, net_buy_ratio, as_of
FROM stock_lhb_detail
WHERE code = 'sz.000001'
ORDER BY trade_date DESC LIMIT 5;

-- 4. 当前快照行业映射（仅快照，禁历史）
SELECT i.code, m.name, i.sw_l1, i.sw_l2, i.sw_l3
FROM stock_industry i
JOIN stock_meta m ON i.code = m.code
WHERE m.status = '正常' AND i.source_tag = 'tdx_local';

-- 5. 当前快照概念隶属（仅快照，禁历史）
SELECT c.code, m.name, b.block_name
FROM concept_membership c
JOIN concept_block b ON c.block_code = b.block_code
JOIN stock_meta m ON c.code = m.code
WHERE b.snapshot_date = '2026-11-11' AND m.status = '正常';
```

---

## 八、三个必答字段（按派单验收口径）

| 字段 | 本轮结论 |
|---|---|
| **数据口径声明** | 本轮**未动**任何清洗/填充逻辑，**仅读**生产库，产出文档与示例脚本，符合 R1。 |
| **指标来源声明** | 本轮**未动**任何指标计算，**不涉及**盘后/实时管线指标同步，符合 R4。 |
| **未成交/未执行记录** | 本任务为只读文档/脚本产出，**不涉及**回测/信号/交易执行，**无未成交记录**。 |

---

## 九、变更记录

| 日期 | 版本 | 变更人 | 说明 |
|---|---|---|---|
| 2026-11-18 | 1.0 | 数据工程 (DS-DE-078) | 首版产出，基于 `data_source_registry` 27 行准入状态与派单边界 |

---

**文档结束。如有疑问，请查阅派单 `流转/派单-DS-DE-078-UI接入数据包-数据工程.md` 与台账回合 DE-082。**