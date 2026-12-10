# 交付：DS-DE-294 · fzline 体积测算报告 + 逐笔源能力只读核实（#482 P-10 门①④）

> **单号**：DS-DE-294｜**索引**：#615｜**立单回合**：PM-1272｜**承接**：数据工程｜**性质**：只读测算/核实（零写库·零建表）
> **结论摘要**：本机 fzline 实际为通达信 `.lc5` **5 分钟 K 线**（每票每日恰 48 根、OHLCV、无买卖方向字段），**不是逐笔成交**；当前 raw 9,651 文件 / 200,821,162 行 / 6.426 GB（decimal），历史 manifest 锚点 9,605 文件 / 190,797,738 行 / 6.106 GB（至 2026-11-10）。**本机不存在真逐笔/五档源**。SQLite 精简 5m 表约 24–30 GB（raw）或 22.9–28.6 GB（历史锚点）；按分钟线库宽表密度约 46 GB（raw）。月增约 863 万行 / 276 MB（raw）。AR-014「A3=5m-K 线非逐笔分笔」**独立复核确认**。
> **R11**：不适用（纯文档只读，05 §四 PM 核对闭环，同 DS-DE-292 先例）。

---

## 〇、DE 交付硬自检前言

1. **交付件真写**：首行 `# 交付：DS-DE-294 · …`；正文含本单 E1–E4 的真实命令与实测输出，非计划、非自述。
2. **取证落盘且非零**：`data/dsde294/` 共 7 件，`wc -c` 全非零（见 §六）。
3. **三行实况**：交付件路径 + stat；取证目录 `wc -c`；只读约束实证（分钟线库只读 URI + `PRAGMA query_only=1`，未 count(*)/integrity_check/全表扫）。

---

## 一、事实基线更正（派单 §零 与本机实况差异）

派单 §零 引用的 `data/tdx_parsed/A3_fzline/manifest.json`、`data/tdx_parsed/manifest_index.md`、`data/_isolated_a3/` 在**当前 checkout 均不存在**（实测 `find`/`ls` 均无）。历史 manifest 数字（9,605 文件 / 190,797,738 行 / 2025-01-02~2026-11-10）来自派单、AR-014 与台账，本报告以**当前 raw 通达信目录实测**为准，历史 manifest 仅作锚点参照。

---

## 二、E1 · fzline 体积测算

### 2.1 原始体积（文件级汇总，按市场/按年）

**命令（只读）**：
```bash
python3 - <<'PY'
import os, struct
from pathlib import Path
TDX=Path('/home/super/tdx_data/new_tdx/vipdoc')
for m in ['sh','sz','bj']:
    fs=sorted((TDX/m/'fzline').glob('*.lc5'))
    print(m, len(fs), sum(p.stat().st_size for p in fs), sum(p.stat().st_size for p in fs)//32)
PY
```

**实测输出**：
| 市场 | 文件数 | 字节 | 行数（字节÷32） |
|---|---:|---:|---:|
| sh | 4,866 | 3,308,160,928 | 103,380,029 |
| sz | 4,422 | 2,904,017,984 | 90,750,562 |
| bj | 363 | 214,098,272 | 6,690,571 |
| **合计** | **9,651** | **6,426,277,184** | **200,821,162** |

- 十进制：**6.426 GB**；GiB：**5.985 GiB**。
- 日期跨度：**2025-01-02 09:35 ~ 2026-12-10 09:35**（当前 raw 已到今日，比历史 manifest 的 2026-11-10 多约 30 个交易日）。
- 按年（全量扫描实测）：2025 年 100,476,672 行 / 3,215,253,504 B；2026 年 100,344,490 行 / 3,211,023,680 B。
- 历史 manifest 锚点（至 2026-11-10）：9,605 文件 / 190,797,738 行 / 6,105,527,616 B（sh 4,851/98,276,228、sz 4,394/86,209,750、bj 360/6,311,760）。

### 2.2 入 SQLite 建「逐笔/五档」表预估体积

**口径（必须写明）**：
- SQLite 页大小按分钟线库实测 **4096 B**（`PRAGMA page_size`）。
- 行宽 = 记录载荷 + 主键/索引键 + 页开销。精简 5m 表假设 `market/code/trade_date/bar_time/open/high/low/close/amount/volume/source`，载荷约 93 B，主索引键约 33–45 B，页内无溢出 → **120–150 B/行**。
- 分钟线库宽表密度实测：`87,357,853,696 B ÷ 378,706,982 行 = 230.55 B/行`（含索引，来自 `sync_state` 元数据，非 `min_bar` count(*)）。
- **真逐笔/五档无源**：行数不可实测，只能给公式，不能给真实数字。

**测算（十进制 GB）**：
| 场景 | 行数锚点 | B/行 | 预估体积 |
|---|---:|---:|---:|
| 精简 5m 表（历史锚点） | 190,797,738 | 120–150 | **22.9–28.6 GB** |
| 精简 5m 表（当前 raw） | 200,821,162 | 120–150 | **24.1–30.1 GB** |
| 按分钟线库宽表密度 5m（历史锚点） | 190,797,738 | 230.55 | **≈44.0 GB** |
| 按分钟线库宽表密度 5m（当前 raw） | 200,821,162 | 230.55 | **≈46.3 GB** |
| 假设「逐笔」表（仅示例，非真逐笔体积） | 190,797,738 | 95–130 | 18.1–24.8 GB |
| 假设「五档」表（仅示例，非真五档体积） | 190,797,738 | 215–320 | 41.0–61.1 GB |
| 假设逐笔+五档同 N（仅示例） | 190,797,738 | — | 59.1–85.9 GB |

**可复算命令**：
```bash
python3 - <<'PY'
for rows,bpr in [(190797738,120),(190797738,150),(200821162,120),(200821162,150),
                 (190797738,230.55),(200821162,230.55)]:
    print(rows,bpr,round(rows*bpr/1e9,1),'GB')
PY
```

### 2.3 与分钟线库体积关系参照

**命令（只读 URI，不全表扫）**：
```bash
python3 - <<'PY'
import sqlite3
p='data/store_str_minute_history.db'
con=sqlite3.connect('file:'+p+'?mode=ro&immutable=1', uri=True)
con.execute('PRAGMA query_only=1')
print(list(con.execute('PRAGMA page_size')), list(con.execute('PRAGMA page_count')))
for r in con.execute('SELECT freq,last_synced_date,rows FROM sync_state'):
    print(r)
PY
```

**实测输出**：`page_size=4096`、`page_count=21,327,601`（×4096 = 87,357,853,696 B）；`sync_state`：`('1m','2026-11-09',179789136)`、`('5m','2026-11-09',198917846)`，合计元数据 378,706,982 行。
- 分钟线库：**87,357,853,696 B = 87.358 GB（decimal）/ 81.358 GiB**。
- raw fzline / 分钟线库 = 6.426 / 87.358 = **7.36%**；历史锚点 = 6.106 / 87.358 = **6.99%**。
- 即：即便把 fzline 全部入 SQLite，也只是分钟线库体积的约 1/14；真逐笔/五档若无源，体积测算无实测基础。

### 2.4 增长速率（按 min/max 日期跨度折算）

**命令**：
```bash
python3 - <<'PY'
from datetime import date
raw_rows=200821162; raw_bytes=6426277184
d0=date(2025,1,2); d1=date(2026,12,10)
months=(d1.year-d0.year)*12+(d1.month-d0.month)+(d1.day-d0.day)/30.4375
days=(d1-d0).days+1
print('months=%.3f days=%d rows/month=%.0f bytes/month=%.0f rows/day=%.0f bytes/day=%.0f'%(
    months,days,raw_rows/months,raw_bytes/months,raw_rows/days,raw_bytes/days))
PY
```

**实测输出**：
- 当前 raw 跨度 708 天 / 23.263 月：**8,632,704 行/月、276,246,534 B/月、283,646 行/天、9,076,663 B/天**。
- 历史 manifest 锚点（至 2026-11-10，22.263 月）：**8,570,236 行/月、274,247,551 B/月**。
- 年化约 **1.205 亿行/年、约 3.86 GB/年（decimal）**。

---

## 三、E2 · 逐笔源能力盘点 + AR-014 独立复核

### 3.1 逐项盘点表

| 候选源 | 文件数 | 行数/规模 | 频率判定 | 证据路径 |
|---|---:|---:|---|---|
| `data/tdx_parsed/A4_gbbq/` | gbbq.csv 13,943,239 B；manifest rows 194,945；base_map 8,034 行 | 股本/除权除息事件 | **其他（非行情）** | `data/tdx_parsed/A4_gbbq/manifest.json` |
| `data/tdx_parsed/B4_blocks/` | 8 parquet；concept 269 / industry 111 / stock_to_hy 5,586 / zs_map 604 / tdxhy 5,672 / tdxzsbase 1,126 / blk 2+11 | 板块/行业映射 | **其他（非行情）** | `data/tdx_parsed/B4_blocks/manifest.json` |
| `vipdoc/{sh,sz,bj}/fzline/*.lc5` | 9,651 | 200,821,162 | **5m-K（非逐笔）** | `data/dsde294/lc5_full_scan.json` |
| `vipdoc/{sh,sz,bj}/minline/*.lc1` | 9,647 | 232,172,658（字节÷32） | **1m-K（非逐笔）** | `data/dsde294/raw_tdx_inventory.json` |
| `vipdoc/{sh,sz,bj}/lday/*.day` | 12,376 | 30,065,131（字节÷32） | **日线（非逐笔）** | 同上 |
| `vipdoc/cw/*` | 9,654 | 2,876,515,635 B | **财务/股本 .dat（非行情）** | 同上 |
| `data/store_str_minute_history.db` | 2 表（min_bar/sync_state） | 元数据 378,706,982 行 | **1m/5m-K（无五档列）** | `data/dsde294/minute_db_metadata.json` |
| `data/_isolated_a3/` | 当前 checkout 不存在 | — | 历史隔离 parquet（非逐笔） | 派单/台账历史记录 |
| `data/fusiontrader.db` | 69 表 | — | 无真逐笔/五档表；tick-like 名均为回测/账本/日历 | schema 只读查询 |
| 文件名扫描 `.tck/.tick/.fenbi/.trans/.trade/.deal/.order/.cj/.mx` | 0 命中 | — | **无逐笔文件** | `data/dsde294/raw_tdx_inventory.json` |

### 3.2 AR-014 独立复核结果

**结论：确认。** AR-014 裁「A3 实为 `.lc5` 5 分钟 K 线，非逐笔分笔」与本机实测一致。

**独立证据（只读）**：
```bash
python3 - <<'PY'
import struct
from pathlib import Path
from collections import Counter
p=Path('/home/super/tdx_data/new_tdx/vipdoc/sh/fzline/sh600000.lc5')
data=p.read_bytes(); per=Counter()
for off in range(0,len(data),32):
    d,t,*_=struct.unpack_from('<HHfffffII',data,off)
    per[f'{d//2048+2004:04d}-{(d%2048)//100:02d}-{(d%2048)%100:02d}']+=1
print(len(data)//32, len(per), min(per.values()), max(per.values()))
PY
```
**实测输出**：`22560 470 48 48`——主流票每个交易日**恰 48 根**，时间步长 5 分钟，字段 `date,time,open,high,low,close,amount,volume,extra`，**无买卖方向字段**。样例：`sh600000/sh600519/sz000001/sz300750` 均 48 根/日。当前 raw 已到 2026-12-10，行数 200.8M，与历史 manifest 190.8M（至 2026-11-10）连续增长。

---

## 四、E3 · 只读约束实证

- 全程**未建表、未写库、未改任何数据文件**。
- 分钟线库连接：`sqlite3.connect('file:data/store_str_minute_history.db?mode=ro&immutable=1', uri=True)` + `PRAGMA query_only=1`；仅查 `page_size/page_count` 与小表 `sync_state`，**未执行 `count(*)`、`integrity_check`、全表扫**。
- 隔离区 `data/_isolated_a3/` 当前不存在；未读取任何隔离数值。
- 主库 `data/fusiontrader.db` 仅 schema 清单只读查询（表名），未读行数/内容。

---

## 五、E4 · 结论摘要与建议（供业主裁门②③）

**事实**：
1. fzline 是 5m-K，不是逐笔；本机无真逐笔/五档源。
2. 5m-K 已有分钟线库承载（87.36 GB，含 1m+5m）；再建 5m 表收益低、体积 24–46 GB。
3. 真逐笔/五档无源，P-10 A 档「逐笔」部分**无数据基础**，不能按原范围建表。

**保留策略选项事实基础（不改派单，只给事实）**：
- 若目标只是「资金流展示」：5m bar 级近似已被 AR-014 废弃；无真逐笔则历史侧资金流不可复现。
- 若目标只是「五档盘口」：本机无源，需另接 Level-2/付费源，体积与接入成本另测。
- 若坚持建 5m 表：约 24–46 GB（raw），与分钟线库重复，建议不建。

**建议**：门②优先「不落 5m 表」；门④结论为「无真逐笔源」，P-10 逐笔部分应收缩或改接源后再立开发单。

---

## 六、自查与取证

```bash
wc -c data/dsde294/*
```
实测（7 件全非零）：
```
1090 data/dsde294/growth_and_volume.json
1566 data/dsde294/lc5_full_scan.json
 968 data/dsde294/minute_db_metadata.json
1656 data/dsde294/raw_tdx_inventory.json
1396 data/dsde294/sample_lc5_records.txt
 610 data/dsde294/source_presence.json
1817 data/dsde294/sqlite_volume_estimate.json
```
交付件 stat：`虚拟团队/流转/交付-DS-DE-294-fzline体积测算与逐笔源能力核实-数据工程.md` = 11,530 B。

**数据口径声明**：本轮未动数据清洗/填充逻辑；纯只读测算，无填充、无插值、无造数。
**指标来源声明**：本轮未动指标计算；体积/行数均为文件与库元数据实测。
**未成交/未执行记录**：不涉及回测/信号。
**遗留/风险**：派单 §零 引用的 `data/tdx_parsed/A3_fzline` 与隔离区在当前 checkout 不存在；历史 manifest 数字仅作锚点，建议 PM 核对是否需补建/同步。
