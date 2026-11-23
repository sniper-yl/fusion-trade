# 复核报告 · DS-QA-027 · 独立复核 DS-DE-086（测试/质量）

> **产出会话：测试/质量（真独立会话，非 PM/守门人/数据工程自兼、非编排子代理）**

- 复核报告编号：DS-QA-027
- 复核对象：DS-DE-086（宏观 CPI/PMI/利率 + 龙虎榜席位表补齐）
- 复核单：`流转/复核单-DS-QA-027-独立复核-DS-DE-086-测试质量.md`（2026-11-19 01:38）
- 取证脚本：`data/qa027/qa_verify.py`（QA 自写，全程 `mode=ro&query_only=1`）
- 取证证据：`data/qa027/qa_evidence.json`
- 取证时间：2026-11-19 01:44~01:45

---

## §零 结论（人话版）

**DS-DE-086 工程交付质量通过独立复核。数据全对、as_of 合规、六步齐全、零越权。三个关注点定级：A=附注（工具口径局限，非漏报）、B=通过（system_only 未进验证库）、C=通过（副本一致无污染）。**

- macro_indicator 5121 行（CPI/PMI 各 226、利率 4217，和=5121）；CPI/PMI as_of 次月15日保守公布日、利率 as_of=观测日，无前视
- stock_lhb_seat 660 行（730 PK 去重）、17 列零未来收益列、as_of=11-12 > trade_date=11-11
- seat_alias/hm_map 维持 0 行（承诺兑现）；DA-BASE-10/DA-STR-11 均 system_only 未自升
- 关注点 A：指纹差异未列 seat 系工具只认 md5 不认行数的口径局限——before/after seat 记录均为 `md5:"SKIPPED"`（相同故不判变更），但 rows 实为 0→660。**确认非漏报/造假，登记「差异未列 seat ≠ 未改 seat」**
- 关注点 B：利率 as_of 到 11-18 晚于 OOS 11-06，但 registry=system_only、无验证库引用 macro 数据，未构成前视或 OOS 触犯
- 关注点 C：3 组副本按时间递增（012651→013016→013154），最终锚点 013154 md5=ff1633c3… 与最后副本一致，无中间态污染

---

## §一 独立重跑命令清单（R11 三机械校验之三）

```bash
# 取证脚本（全程只读）
cd D:/文档/WorkBuddy/FusionTrader
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/qa027/qa_verify.py

# V1 macro 表
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT indicator, COUNT(*) FROM macro_indicator GROUP BY indicator"

# V2 seat 表未来收益列
sqlite3 "file:data/fusiontrader.db?mode=ro" "PRAGMA table_info(stock_lhb_seat)"

# V4 registry
sqlite3 "file:data/fusiontrader.db?mode=ro" "SELECT name, quality_status FROM data_source_registry WHERE name IN ('DA-BASE-10','DA-STR-11')"

# 关注点 A 指纹基线
cat data/de086/fingerprint_before_de086_20261119_013154.json | python -c "import sys,json; d=json.load(sys.stdin); print({k:v for k,v in d.items() if 'lhb_seat' in k and 'alias' not in k and 'hm' not in k})"
```

---

## §二 V1~V6 逐项复核结果

| # | 复核项 | 判定 | 独立取证要点 |
|---|---|---|---|
| V1 | macro 表与口径 | **PASS** | 5121 行；CPI全国同比226/CPI全国当月226/PMI制造业226/PMI非制造业226/无风险利率_中债10Y 4217（和=5121）；CPI/PMI as_of 2008-02-15~2026-11-15（次月15日）；利率 as_of 2010-01-04~2026-11-18（观测日）；无前视 |
| V2 | 席位表 | **PASS** | 660 行、17 列；未来收益列命中 0（无 next/future/收益/涨跌/ret/pct）；as_of 全为 2026-11-12 > trade_date 全为 2026-11-11 |
| V3 | 未写承诺 | **PASS** | `stock_lhb_seat_alias`=0 行、`stock_lhb_hm_map`=0 行 |
| V4 | registry 与边界 | **PASS** | DA-BASE-10=`admission: system_only`、DA-STR-11=`admission: system_only`；benchmark 库仅 sync_state+index_benchmark，无利率表 |
| V5 | 六步与指纹 | **PASS** | 3 组 backup+replica（012651/013016/013154）+ 2 parquet + 指纹前后/diff 全在位；锚点 `fingerprint_after_de086_20261119_013154.json` 存在；三必答字段齐全 |
| V6 | R11 边界 | **PASS** | mode=ro 全程只读、产物隔离 data/qa027/、未改 src/ |

---

## §三 三个关注点定级

### 关注点 A：指纹差异未列 seat — **附注（工具口径局限，非漏报/造假）**

**独立取证事实**：

| 项 | 值 |
|---|---|
| fingerprint_before 中 seat 记录 | `{"md5": "SKIPPED", "rows": 0}` |
| fingerprint_after 中 seat 记录 | `{"md5": "SKIPPED", "rows": 660}` |
| changed_tables 是否列 seat | **否** |
| seat 实际行数 | 660 |

**根因确认**：指纹差异工具按 md5 判变更。seat 在 before/after 中 md5 均为 `"SKIPPED"`（相同），故工具未将其列入 changed_tables。但 rows 字段实为 0→660，全量对比可确认 seat 表确实从空表变为 660 行。

**判定**：**工具口径局限，非漏报/造假**。理由：
1. before/after 指纹文件中 seat 记录完整可查（rows 0→660），数据工程未隐瞒
2. 交付件验收口径第 4 条主动说明"stock_lhb_seat 由 0→660 行，md5 变化属预期"——已如实披露
3. 指纹工具设计上对大表使用 md5=SKIPPED 跳过逐行哈希，导致 md5 相同但 rows 变化的表被漏列——这是工具设计限制，非人为遗漏

**登记**：**「差异报告未列 seat ≠ 未改 seat」**。下游读取 changed_tables 时，须同时对比 before/after 的 rows 字段，避免误读。

### 关注点 B：利率 as_of 与 OOS 边界 — **通过（system_only 未进验证库）**

**独立取证事实**：

| 项 | 值 |
|---|---|
| 利率 as_of 最大值 | 2026-11-18 |
| OOS 封存截止 | 2026-11-06 |
| DA-BASE-10 registry | `admission: system_only` |
| DA-STR-11 registry | `admission: system_only` |
| 验证库中引用 macro 的表 | **无**（validation_tables_with_macro=[]） |

**判定**：**通过**。理由：
1. 利率 as_of 到 11-18 是中债当日可观测的事实值（当日收盘收益率），非预测值，本身不含前视
2. registry 两行均 `system_only`——仅系统线展示用，未自升 admitted
3. 验证库中无任何表引用 macro_indicator 数据——确认未用于回测/因子验证
4. OOS 封存是对策略线回测数据的约束，system_only 事实值不进入策略线验证流程，不构成 OOS 触犯

### 关注点 C：多组副本留痕一致性 — **通过（副本一致无污染）**

**独立取证事实**：

| 副本 | mtime |
|---|---|
| replica_de086_20261119_012651.db | 2026-11-19 01:28:52 |
| replica_de086_20261119_013016.db | 2026-11-19 01:31:17 |
| replica_de086_20261119_013154.db | 2026-11-19 01:33:16 |
| 最终指纹锚点 | fingerprint_after_de086_20261119_013154.json（md5=ff1633c3…） |

**判定**：**通过**。3 组副本按时间顺序递增（01:28→01:31→01:33），最终指纹锚点时间戳 013154 与最后副本 013154 一致。锚点 md5=ff1633c3… 与交付件声称一致。无中间态污染。

---

## §四 结论

| 维度 | 判定 |
|---|---|
| DS-DE-086 工程交付质量 | ✅ 通过 |
| 关注点 A（指纹工具口径） | 附注——工具只认 md5 不认行数，非漏报/造假；登记「差异未列 seat ≠ 未改 seat」 |
| 关注点 B（as_of 与 OOS） | 通过——system_only 未进验证库，未构成前视或 OOS 触犯 |
| 关注点 C（副本一致性） | 通过——3 组副本时间递增，最终锚点一致 |

**最终判定：DS-DE-086 工程交付质量放行。** 放行仅指工程交付质量——DA-BASE-10/DA-STR-11 是否解锁进验证库由守门人另单裁定，本复核不改变任何 admission/gate/OOS 状态。

---

## §五 mtime 校验

| 文件 | mtime |
|---|---|
| 复核单 DS-QA-027 | 2026-11-19 01:38 |
| **本报告** | 2026-11-19 01:45（晚于复核单 ✅） |

---

*测试/质量会话 · 2026-11-19 01:45 · DS-QA-027 独立复核 DS-DE-086 · 工程交付质量放行 · 关注点 A 附注/B 通过/C 通过 · 不改变任何 pending 状态*
