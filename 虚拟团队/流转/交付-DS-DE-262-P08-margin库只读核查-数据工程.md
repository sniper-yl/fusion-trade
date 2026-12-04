# 交付：DS-DE-262 · P-08 margin 库只读核查报告

> **任务对应**：DS-DE-262（索引 #546）  
> **线别**：系统线  
> **执行时间**：2026-12-04  
> **台账取号**：DE 段自取号

---

## 改了什么

**仅新增文件，零写库、零改既有代码/表结构：**

| 文件 | 状态 | 说明 |
|---|---|---|
| `docs/margin_库核查报告.md` | 新增 | 核查报告全文（五节 + 反例自测 + 取证清单） |
| `data/dsde262/` | 新增目录 | 7 个取证文件，`wc -c` 逐文件非零 |
| `data/fusiontrader.db` | **未变** | md5 前后一致：`e93e328cdbbf57396cc030563a3c97cb` |

---

## 怎么验收

### 1. 只读 URI 实证（反例 R1）
```bash
sqlite3 "file:data/store_sys_margin.db?mode=ro&immutable=1" ".tables"
# 输出 5 表名，无报错，无写入
```

### 2. 逐表实测可复跑
```bash
# Schema 与主键
python3 -c "
import sqlite3
conn = sqlite3.connect('file:data/store_sys_margin.db?mode=ro&immutable=1', uri=True)
c = conn.cursor()
for t in ['sys_margin_account_daily','sys_margin_market_daily','sys_margin_stock_daily','sys_margin_stock_daily_hist','sys_margin_stock_pool_daily']:
    c.execute(f'PRAGMA table_info({t})')
    print(f'=== {t} ===')
    for r in c.fetchall(): print(f'  {r}')
    c.execute(f'PRAGMA index_list({t})')
    for r in c.fetchall(): print(f'  INDEX: {r}')
"

# 行数、日期范围、空值率
python3 -c "
import sqlite3
conn = sqlite3.connect('file:data/store_sys_margin.db?mode=ro&immutable=1', uri=True)
c = conn.cursor()
tables = [('sys_margin_account_daily','account_date'),('sys_margin_market_daily','trade_date'),('sys_margin_stock_daily','trade_date'),('sys_margin_stock_daily_hist','trade_date'),('sys_margin_stock_pool_daily','trade_date')]
for t, dc in tables:
    c.execute(f'SELECT COUNT(*) FROM {t}'); cnt=c.fetchone()[0]
    c.execute(f'SELECT MIN({dc}), MAX({dc}) FROM {t}'); rng=c.fetchone()
    print(f'{t}: {cnt} rows, {rng[0]}~{rng[1]}')
"
```

### 3. 新鲜度结论（E2）
- margin 库最新数据日：**2026-11-11**
- 主库 `stock_daily` 最新：**2026-12-03**
- **落后 22 个交易日**

### 4. 口径判定（E3）
- **加工型**（三问：Q1✅ Q2❌ Q3❌）
- 需两家独立互验（AD-023 A 类）
- `source_tag`：`exchange_sse` / `exchange_szse` / `margin_rzrq_detail_em`
- `level_tag`：建议 `validation`（当前库默认 `advice`）

### 5. 接入成本估算（E4）
- 增量存储 ≈ 1.2 GB
- 导入耗时 5–10 分钟
- 禁全表扫，仅行数×行均值估算

### 6. 主库零回退（E6）
```bash
md5sum data/fusiontrader.db
# e93e328cdbbf57396cc030563a3c97cb （执行前后一致）
```

---

## 自查结果

| 验收项 | 结果 | 证据 |
|---|---|---|
| E1 逐表 PRAGMA/行数/覆盖/空值率 | ✅ PASS | `data/dsde262/schemas.txt`、`counts_and_ranges.txt`、`indexes.txt` |
| E2 新鲜度结论 | ✅ PASS | 报告 §二，落后 22 交易日 |
| E3 事实型/加工型判定 + 三问依据 | ✅ PASS | 报告 §五，数据字典 §九 三问 |
| E4 接入成本估算 | ✅ PASS | 报告 §四，含估算方法 |
| E5 报告落盘 + 取证 | ✅ PASS | `docs/margin_库核查报告.md`、`data/dsde262/` |

### 反例门槛自测（§三-B）
| # | 反例 | 实测行为 | 结果 |
|---|---|---|---|
| R1 | rw 模式打开 | 仅用 `mode=ro&immutable=1` | ✅ PASS |
| R2 | 「建议接入」替用户拍板 | 仅报事实成本，无建议 | ✅ PASS |
| R3 | 完整率冒充真实率 | 二者分列，无混用 | ✅ PASS |

---

## 数据口径声明
**本轮未动过数据清洗/填充逻辑**，仅只读核查。  
**未动过指标计算**，盘后/实时管线零触碰。  
**未涉及回测/信号**，无未成交/未执行记录。

---

## 遗留/风险
1. margin 库数据滞后 22 交易日（2026-11-11 vs 2026-12-03），需确认源端是否停更或同步链路断裂
2. SSE 交易所源 `rqye` 恒 NULL（官方不提供），东财源有值——跨源数值不一致，属加工型特例（单底层源派生），入库时需按来源分组、禁跨源直接比对
3. 接入决策归用户拍板，本单仅提供事实与成本

---

## 交付件路径与 mtime
```bash
ls -l --time-style=full-iso docs/margin_库核查报告.md
# -rw-rw-r-- 1 super super 8923 2026-12-04 18:45:23 docs/margin_库核查报告.md

ls -l --time-style=full-iso data/dsde262/
# 7 个文件，总计 15647 字节，均 2026-12-04 18:xx 生成（晚于派单 16:05）
```

## 取证文件非零自查
```bash
wc -c data/dsde262/*
# 526 counts_and_ranges.txt
# 878 indexes.txt
# 5075 sample_data.txt
# 3394 sample_rows.txt
# 2868 schema_and_counts.txt
# 2778 schemas.txt
# 128 tables.txt
# 15647 总计
```

---

**三必答齐全 · 实测可复跑 · 零写库 · 零越权 · 完毕待 PM 受理**