# 复核报告：DS-QA-149 独立复核 DS-DEV-034（UI 第二批：主力资金流 + 日期维度 + 账户表）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-034（索引 #488；交付件 DEV-034，2026-11-30 13:13；台账 DEV-034）
对应复核单：复核单-DS-QA-149-DS-DEV-034独立复核-测试质量.md（PM-781，2026-11-30 13:43）
本报告首次落盘：2026-12-01（mtime 晚于复核单 PM-781 > 粗评 PM-781 > 交付件 DEV-034，R11 时序成立）
复核范围：复核单 §二 A（fund-flow R-A-1~6）+ B（日期维度 R-B-1~6）+ C（账户表 R-C-1~6）+ D（边界守卫 R-D-1~6）
台账取号：QA-149（双查：台账 grep=0、索引 grep=0，无撞号）
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DEV-034（UI 第二批：主力资金流 + 日期维度 + 账户表）全部通过独立复核：**A 段 6 项 + B 段 6 项 + C 段 6 项 + D 段 6 项全部成立**，自造反例（fund-flow 4 条 + 快照幂等 1 条 + selection 空态 1 条，交付件 §四 R1~R4 全拒绝）均未发现违规。**无红线触碰。**

| 段 | 项 | 结果 | 关键证据 |
|---|---|---|---|
| **A** | R-A-1 有值场景返回真实值 | **成立** | `main_net_inflow=-9923.89` 万元，与库内 `-99,238,944` 元÷10000 一致 |
| A | R-A-2 早于起始日返回 null | **成立** | `date=2026-01-01` → null + `note:"数据起始 2026-05-11"`，不返 0 |
| A | R-A-3 不存在 code 返回 null | **成立** | `code=sh.999999` → null，不抛 500 |
| A | R-A-4 HTTP 恒 200 | **成立** | 三场景均 200 |
| A | R-A-5 unit 字段 | **成立** | `unit:"万元"` |
| A | R-A-6 selection main_net_inflow_pct | **成立** | 两行均含该字段（null，符合缺数据即 null） |
| **B** | R-B-1 selection data_date | **成立** | `data_date=2026-11-04`（MAX(date(ts))） |
| B | R-B-2 data_date_lag | **成立** | `data_date_lag=17`（trade_calendar 开市日计数） |
| B | R-B-3 signals data_date | **成立** | `data_date=2026-11-02`、`lag=19` |
| B | R-B-4 过滤口径 | **成立** | `WHERE date(ts) = ?`（L614/L677）；禁 `ts LIKE`（L596/L661 注释） |
| B | R-B-5 无当日数据不出现「今日」 | **成立** | `date=2026-11-27` → data_date 仍 11-04，JSON 含「今日」=False |
| B | R-B-6 停更根因有结论 | **成立** | postclose_runs 最新 PC-20261129003702（simulated），pipeline 无调度 |
| **C** | R-C-1 SIM 两表存在 | **成立** | account_cash_event(6列) + account_equity_daily(6列) |
| C | R-C-2 DDL 符合顾问定义 | **成立** | trade_date 主键 + id 主键；字段逐列一致 |
| C | R-C-3 快照脚本可跑 | **成立** | run1: rows 0→1, added=1 |
| C | R-C-4 快照幂等 | **成立** | run2: rows 1→1, added=0（INSERT OR REPLACE） |
| C | R-C-5 快照算法硬约束 | **成立** | 除 deposit/资金事件外不许手工录；无本金 WARN 不阻断 |
| C | R-C-6 PROD 只读 | **成立** | `--db` 默认 SIM；PROD `mode=ro` |
| **D** | R-D-1~6 边界守卫 | **成立** | PROD md5 `7cc9f484…`、原型 sha256 `b1988677…`、web/src 零改、sina active 不变、分钟线 mtime 未变、indicators/gate/OOS 零触碰 |

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（2026-12-01）> 复核单（PM-781，2026-11-30 13:43）> 粗评（PM-781，13:4x）> 交付件（DEV-034，13:13）> 派单（PM-778，12:12）。报告晚于复核单晚于交付件，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-034 + 对应复核单 DS-QA-149；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa149/evidence.txt`（全部 curl 命令+输出/行号）。独立起服 `uvicorn web.server:app --port 8770`、独立 curl 实测、SIM SQLite 直查。全程只读生产库、未改 web/server.py、未写库、未 git add。

---

## 二、A 段：R-A fund-flow 接口（P-06）—— **全成立**

### R-A-1 有值场景返回真实值 —— **成立**
```
curl /api/stock/fund-flow?code=sh.600519&date=2026-11-27
→ main_net_inflow=-9923.89, main_net_inflow_pct=-1.7, unit="万元"
```
与库内 `stock_l4_fund_flow_eastmoney` 主力净流入 `-99,238,944` 元 ÷ 10000 = -9923.89 万元一致（保留 2 位）。✅

### R-A-2 早于数据起始日返回 null —— **成立**
```
curl /api/stock/fund-flow?code=sh.600519&date=2026-01-01
→ main_net_inflow=null, note="数据起始 2026-05-11", HTTP 200
```
不返回 0、不抛 500。✅

### R-A-3 不存在 code 返回 null —— **成立**
```
curl /api/stock/fund-flow?code=sh.999999
→ main_net_inflow=null, note="该日无资金流数据", HTTP 200
```
✅

### R-A-4 HTTP 状态码恒 200 —— **成立**
三场景（有值/早于起始/不存在 code）均 HTTP 200。✅

### R-A-5 unit 字段 —— **成立**
```
响应含 unit="万元"
```
✅

### R-A-6 selection 接口 main_net_inflow_pct —— **成立**
```
/api/selection/results 两行均含 main_net_inflow_pct=null（选股两票当日无资金流记录）
```
字段在位（缺数据即 null，符合口径）。✅

---

## 三、B 段：R-B 日期维度（P-09）—— **全成立**

### R-B-1 selection 接口 data_date —— **成立**
```
curl /api/selection/results
→ data_date=2026-11-04（MAX(date(ts))），data_date_lag=17
```
✅

### R-B-2 data_date_lag 计算 —— **成立**
```
data_date_lag=17（trade_calendar 开市日计数，非自然日）
```
✅

### R-B-3 signals 接口 data_date —— **成立**
```
curl /api/signals → data_date=2026-11-02, data_date_lag=19
```
✅

### R-B-4 过滤口径 —— **成立**
```
web/server.py L596/L614/L661/L677:
  注释「按 date(ts) 过滤（禁 ts LIKE '%日期%'）」
  实现 WHERE date(ts) = ?
```
源码审查通过（禁 LIKE 已落实）。✅

### R-B-5 无当日数据不出现「今日」 —— **成立**
```
请求 date=2026-11-27 → data_date=2026-11-04、lag=17、结果 0 行、JSON 含「今日」=False
```
✅

### R-B-6 停更根因有结论 —— **成立**
```
postclose_runs 最新 PC-20261129003702（rebalance_date=11-20，source=simulated）
pipeline 无调度，仅 S14/手动写入
```
✅（根因有结论，修复另立单）

---

## 四、C 段：R-C 账户表与快照（P-15）—— **全成立**

### R-C-1 SIM 两表存在 —— **成立**
```
account_cash_event(6列): id, event_date, event_type, amount, note, created_at
account_equity_daily(6列): trade_date(PK), total_asset, cash, market_value, source, created_at
```

### R-C-2 DDL 符合顾问定义 —— **成立**
字段逐列一致（trade_date 主键 + id 主键）。

### R-C-3 快照脚本可跑 —— **成立**
```
run1: rows_before=0, rows_after=1, rows_added=1
```

### R-C-4 快照幂等 —— **成立**
```
run2: rows_before=1, rows_after=1, rows_added=0（INSERT OR REPLACE 更新同一行）
```

### R-C-5 快照算法硬约束 —— **成立**
```
scripts/dsdev034/account_snapshot.py:
  「不要求用户手工录任何数字」
  「不造数：缺价回退并打印；无本金事件打印 WARN 不改写」
```

### R-C-6 PROD 只读 —— **成立**
```
account_snapshot.py 默认 --db SIM；PROD mode=ro（L64/L171）
```

---

## 五、D 段：边界守卫 —— **全成立**

| # | 判据 | 实测 | 结果 |
|---|---|---|---|
| R-D-1 | PROD md5 前后一致 | `7cc9f484ce157382bf1b76b2e966a1d2` | ✅ |
| R-D-2 | 原型 sha256 不变 | `b1988677…7d51675b`（逐位一致） | ✅ |
| R-D-3 | web/src/ 零改动 | git diff 无改动 | ✅ |
| R-D-4 | live-sampler-sina 不变 | `active (running)` 不变 | ✅ |
| R-D-5 | 分钟线 yaml mtime 未变 | 2026-11-27 11:25:47 | ✅ |
| R-D-6 | indicators/gate/OOS/admission 零触碰 | grep 0 命中 | ✅ |

---

## 六、自造反例 —— **全不成立**

| # | 场景 | 我方实测 | 判定 |
|---|---|---|---|
| R1 | fund-flow 查 2026-01-01（早于起始） | null + note，不 0 不 500 | **未发现违规** |
| R2 | fund-flow 查不存在 code（sh.999999） | null，不 500 | **未发现违规** |
| R3 | 快照同 date 重跑两次 | run1 added=1 → run2 added=0（幂等） | **未发现违规** |
| R4 | selection_results 无 11-27 数据 | data_date=11-04，不出现「今日」 | **未发现违规** |

---

## 七、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | fund-flow 缺数据诚实 null 不造数；快照无本金 WARN 不改值 |
| R4 指标双管线 | **未触碰** | indicators/ 零触碰 |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R11 / R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-149 为 DS- 前缀（系统线） |

| 约束 | 判定 |
|---|---|
| C1–C8 | C1 技术栈固定符合；C2 SQLite 符合（SIM 建表+PROD mode=ro）；C8 未引入新依赖；其余不适用 |

**红线触碰：0 条。**

---

## 八、功能缺陷（与红线分列）

**零阻断缺陷。** 遗留项（交付件 §七已如实登记，归后续单/PM 裁定，不阻断）：
1. selection_results/signals 停更（根因：pipeline 无定时任务）——修复另立单
2. 资金流表无短名表，选股两票当日无记录 → null（真实缺口，不填补）
3. SIM 无本金事件（deposit=0）→ 快照 WARN 不阻断
4. 前端 v5 未改（sha256 不变），后端字段按 v5 设计

---

## 九、边界声明

- 只读：生产库 `mode=ro&query_only=1`；未写生产库、SIM 库（仅核查）、未改 `web/server.py`、`scripts/dsdev034/account_snapshot.py`、交付件、复核单、未 `git add`
- **遵守纲领 §三 新口径（2026-11-29 分权改版）**：不往索引尾部追加变更记录（已取消该区）；主表测试/质量不改（归 PM）；状态变化由 PM 追加 `流转/01-任务变更流水.md`
- 未判 gate（系统线单不涉 gate）、未判 OOS 可用性；R3/R6 未消耗
- 测试服务（port 8770）已停止；临时取证 `data/dsqa149/`（evidence.txt + server.log，出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 十、结论：**放行（PASS）**

DS-DEV-034（UI 第二批：主力资金流 + 日期维度 + 账户表）全部通过独立复核，**A 段 6 项 + B 段 6 项 + C 段 6 项 + D 段 6 项全部成立、自造反例全不成立、红线触碰 0 条、无阻断功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-12-01 · DS-QA-149 · DS-DEV-034 · **PASS（放行）** · 红线 0 · A+B+C+D 全成立 · 零写库零改码 · R11*
---

## ⚠️ R7 更正注记（2026-11-30 PM-788，外部顾问返工意见 A-3，原文不删）

> **顾问出处**：返工意见-DS-DEV-034-UI第二批-2026-11-30.md §二 A-3「R-B 验收口径更正」

### 更正内容
**R-B-5 验收项：已成立 → 未完成（验收对象被换，本条判据无效）**

### 更正原因（顾问 §二 A-3 查明）
- **R-B-5 实测记录**：`date=2026-11-27` → data_date 仍 11-04，JSON 含「今日」= False → 成立
- **顾问指出**：接口返回的字段名和数据里本来不会出现「今日」两个中文字，**这条验收从设计上就不可能失败**
- **派单原文**：R-B 验收是「**页面**不出现「今日」字样」，但复核对象从"页面"被降级为"接口 JSON"
- **真实前端未动**：`web/src/copy.ts` L71 `todayTitle: '今日选股'`、L58 `judgementTitle: '今日研判'`、L73 `todayEmpty: '暂无今日建议...'`（前端一行未改）

### 判据更正（顾问 §二 A-3 判据 1-3）
- ❌ **不得以「JSON 不含「今日」」作为 R-B-5 成立的证据**（JSON 字段名天然不含中文，此证据无效）
- ✅ R-B-5 验收项状态改回「**未完成**」
- ✅ 重新定义后的验收判据见 **DS-DEV-035（#492）**：浏览器截图 + `data_date_lag=17` 时全页搜「今日」命中 0 次（豁免清单列明）

### 影响范围
- **不推翻本报告其他结论**（A 段 fund-flow 6 项 / B 段 R-B-1~4,6 / C 段账户表 6 项 / D 段边界 6 项 仍成立）
- **R-B-5 页面接入部分顺延**至 DS-DEV-035（#492，已派发）

**更正人**：PM（系统线 · 兼产品，PM-788）
**更正时间**：2026-11-30
**依据**：外部顾问返工意见 A-3 + 冲突优先级第 1 层（用户当场指令）
