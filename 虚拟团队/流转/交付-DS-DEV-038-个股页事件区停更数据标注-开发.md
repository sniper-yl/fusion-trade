# 交付：DS-DEV-038 · 个股页事件区停更数据标注（决策 B 落地）

> **单号**：DS-DEV-038　**索引**：#498　**台账回合**：DEV-038（开发自行追加）
> **派发角色**：PM（系统线 · 兼产品）　**承接角色**：开发
> **任务性质**：新派单（决策 B：界面下线/降级）　**立单时间**：2026-12-01
> **优先级**：P1（界面误导是唯一实际危害点）　**决策依据**：`决策说明-龙虎榜等表调度归属与界面展示-20261201.md`（选 B 分层处置）

---

## 一、实施总览

- 按 PM 选 B（界面下线/降级）：个股页事件区把停更数据显式标注，超期不列近期；不接调度（src/ 对 7 表零引用，接调度=白花工时）；禁删数据。
- 基准未动：`ui-prototype/fusiontrader-prototype.html` SHA256 `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b`（冻结基准）。
- 全程零写 PROD：所有测试在副本库 `data/dsdev038/testcopy*.db` 上做；只读端点全部 `mode=ro`；未新建 timer；未改 fund_flow/market_judgement 展示；未碰 indicators/monitor_tasks.py。

---

## 二、R-1~R-4 逐项整改记录（问题 → 改法 → 证据）

### R-1 个股页事件区加「数据截止日」语义（核心）✅
- **问题**：`web/server.py` 个股事件区（原 L1090 龙虎榜、及同区表）把 11-11（20 天前）的龙虎榜当「近期事件」展示，无截止日标注 → 误导源头。
- **改法**（`web/server.py` `panorama()` 事件区 + `web/src/api.ts` + `web/src/components/common/StockDetailDrawer.tsx`）：
  - `asof = MAX(trade_date) FROM stock_daily`（**数据真实截止日**，非日历日），新增 `calendar_asof`（日历最近开市日）与 `lag_sessions`（两者相差交易日数，按 `trade_calendar` 计开市日，**禁自然日**）。
  - 每条事件挂 `stale_trading_days`：事件日期→asof 之间的开市日计数（`trade_calendar` is_open=1）；**>5 个交易日 → 不列为「近期事件」**，归入 `stale_events`；未超期事件正常留在 `events`（带 `date`）。
  - **N3 降级**：`event_date > asof` 或日历缺覆盖/查询异常 → `stale_trading_days=null`（明确 null，不误报自然日/固定值），该事件归 `stale_events`。
  - **无近期事件文案**：`events=[]` 且全部超期 → `events_note="近期无更新事件（数据截至 <最新事件日>）"`；无任何事件数据 → `events_note="无事件数据（数据截至 <asof>）"`，不以空数组假装有数据。
  - 前端 `StockDetailDrawer` 消息 Tab：近期事件正常渲染；无近期时展示 `events_note` 文案；`stale_events` 以「历史事件（超 5 交易日未更新，非近期）」独立渲染、降透明度，不与近期事件混排。
- **证据**：`data/dsdev038/n1_all_stale_result.json`、`data/dsdev038/n1_n4_result.json`（N1/N2/N3/N4 实测）。

### R-2 数据资产表保持诚实（不动作，仅确认）✅
- **问题**：须确认 L1760-1761 的 lhb_detail/dzjy_detail 已走 `v_data_asset_freshness`（含 `latest`/`lag` 列）——已诚实，不动。
- **改法**：无代码改动；实测 `/api/data/assets` 返回：
  - `stock_lhb_detail` latest=2026-11-11，**lag=13**（quality_status=stale）
  - `stock_dzjy_detail` latest=2026-11-18，**lag=8**（quality_status=stale）
  - 其余派生表（limit_up/lianban/zhaaban）latest=2026-11-30，lag=0。
  - 数据资产表诚实显示 lag，无需改动；**本单不改其展示逻辑**。
- **证据**：本节实测返回（见文末「取证清单」），代码段 `web/server.py` `_build_freshness_view_sql()` / `_freshness_payload()` 未动。

### R-3 无引用表确认（不动作，仅登记）✅
- **问题**：`stock_lhb_seat` / `stock_lhb_inst_portrait_daily` / `quality_ledger` 界面零引用 → 不动作，仅贴 grep 结果作证。
- **改法**：无代码改动。实测 `web/src/` grep 命中：
  - `stock_lhb_seat`：**0 命中**
  - `stock_lhb_inst_portrait_daily`：**0 命中**
  - `quality_ledger`：**0 命中**
  - 策略 `src/` 亦零消费（PM 独立核查结论，选 B 依据）。
- **证据**：本节 grep 结果（见文末「取证清单」）。

### R-4 例外表登记（不动作，登记待办）✅
- **问题**：`stock_l4_fund_flow_eastmoney` / `market_judgement` 已接入界面且有价值，不下线；缺口服补归数据链第 5 件（#496 编排器挂 timer 时覆盖 slde094 fund_flow + market_judgement 产出）。
- **改法**：无代码改动；**本单只登记待办，不新建 timer**。交付后由 PM 在数据链第 5 件编排时统一覆盖。
- **证据**：本节登记（见下「遗留/待办」）。

---

## 三、验收门槛结果

### §三-A 正向门槛
| # | 判据 | 结果 |
|---|------|------|
| 1 | 个股页事件区：无近期数据时返回明确「数据截至 MM-DD」文案，不是空数组假装正常 | ✅ `events_note=近期无更新事件（数据截至 2026-07-02）`（N1 专用副本库） |
| 2 | 有近期数据时正常展示且带日期 | ✅ `events=[{type:龙虎榜,date:2026-11-28,stale_trading_days:1}]`（N2） |
| 3 | `stale_trading_days` 按贸易日历开市日计算（禁自然日） | ✅ 07-02→asof 11-30 = **101 个开市日**（trade_calendar 计数；自然日应为 141 天，二者不同，证明非自然日） |
| 4 | 数据资产表 lhb/dzjy 的 `lag` 正确显示（R-2 实测） | ✅ lhb lag=13 / dzjy lag=8 |
| 5 | 无引用三表 grep 结果贴出（R-3） | ✅ 三表 `web/src/` 均 0 命中 |
| 6 | 例外两表登记待办（R-4） | ✅ 见「遗留/待办」 |

### §三-B 负向用例（核心判据）
| # | 反例输入 | 期望行为 | 结果 |
|---|---------|---------|------|
| **N1** | 个股查龙虎榜（最新 11-11/07-02，距 asof >5 交易日） | 不列为「近期事件」；事件区返回明确「数据截至 MM-DD」标注 | ✅ `events=[]`，`events_note=近期无更新事件（数据截至 2026-07-02）`，`stale_events` 含 07-02（stale=101） |
| **N2** | 造一只当日有龙虎榜的票（副本插 11-28 记录） | 正常列为近期事件（非一刀切关闭） | ✅ 11-28（stale=1）落 `events`；同票 07-02（stale=101）落 `stale_events`；证明非一刀切 |
| **N3** | `trade_calendar` 缺失目标日期 | 不误报、不返回错误 stale_days；明确降级 | ✅ 副本插 2026-12-05（>asof 11-30，日历无覆盖）→ `stale_trading_days=null`，归入 `stale_events`，不误报自然日/固定值 |
| **N4** | 港/北交所或退市票（无事件数据） | 返回「无事件」而非空数组或假数据 | ✅ 副本清空 sh.601198 事件 → `events=[]`, `stale_events=[]`, `events_note=无事件数据（数据截至 2026-11-30）` |

**判定**：四条全过。✅

---

## 四、结论分档

| 分档 | 条件 | 结果 |
|------|------|------|
| **PASS** | §三-A 全过 + §三-B 四条全过 + 零写 PROD + 原型 sha256 不变 | ✅ 全部满足 |
| PASS_WITH_CAVEAT | 核心功能到位但有小瑕疵 | - |
| FAIL | 任一负向用例未拒绝 / 0 冒充空 / 写了 PROD 库 | - |

---

## 五、改了什么（git 改动文件清单）

| 文件 | 改动 | 说明 |
|------|------|------|
| `web/server.py` | 修改 | `panorama()` 事件区：asof/calendar_asof/lag_sessions + `stale_trading_days` 逐事件计算 + `events`/`stale_events` 分桶 + `events_note` 文案 + 前端返回 |
| `web/src/api.ts` | 修改 | `PanoramaResp` 增 `stale_events`/`events_note`/`stale_trading_days`/`calendar_asof`/`lag_sessions` 类型 |
| `web/src/components/common/StockDetailDrawer.tsx` | 修改 | 消息 Tab 消费 `events_note`（无近期文案）+ `stale_events`（历史事件独立渲染，不与近期混排） |
| `虚拟团队/流转/交付-DS-DEV-038-个股页事件区停更数据标注-开发.md` | 新增 | 本交付件 |
| `data/dsdev038/` | 新增 | 取证：N1-N4 实测 JSON、副本 DB、测试脚本 |

---

## 六、数据口径声明

- **数据口径**：零清洗/填充改动。全程只读端点（`/api/panorama` 及测试直调），不写 PROD；测试造数仅在副本库 `data/dsdev038/testcopy*.db`。
- **指标来源**：零指标计算改动（stale_trading_days 为展示层的日历差，非指标/因子/判据计算）；未动 `indicators/` 与权重。
- **未成交/未执行记录**：无新信号无成交假设；无写接口调用。

---

## 七、遗留/待办（R-4 登记）

1. **stock_l4_fund_flow_eastmoney / market_judgement 缺口服补**：归数据链第 5 件（#496 编排器挂 timer 时以 slde094 fund_flow + market_judgement 产出脚本覆盖）；**本单不新建 timer、不改展示**，不下线两表。
2. **B-2 三表（lhb_seat / inst_portrait / quality_ledger）**：界面零引用，本单无动作；若将来接入界面须另单评估停更标注。
3. **stale_events 的前端展示**：已在个股抽屉「消息」Tab 以降透明度「历史事件」分组渲染，需 PM/R11 在浏览器复核时一并目视确认。

---

## 八、零越权边界确认

- 不判 gate / 不触 OOS / 不升 admission；不改 `indicators/`（R4）；不碰策略线任务表（5001–9999）；不代写复核报告（R11）；不新建 timer、不接数据调度；不碰 monitor_tasks.py。 ✅ 全部未触碰。
- 禁改原型 HTML：SHA256 `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b` 未变。 ✅
- 禁删数据：无 DELETE/UPDATE/INSERT 触及 PROD；副本库的造数与清空仅用于测试。 ✅

---

## 九、取证清单（落点 `data/dsdev038/`）

| 文件 | 内容 |
|------|------|
| `n1_all_stale_result.json` | N1 专用：全停更场景 → `events=[]` + `events_note=近期无更新事件（数据截至 2026-07-02）` + stale_events 含 07-02(stale=101) |
| `n1_n4_result.json` | N1-N4 合并实测：N2 近期/停更共存、N3 未来日 null 降级、N4 无事件文案，含 asof/calendar_asof/lag_sessions |
| `run_n1_n4.py` | 取证脚本（TestClient 指向副本库，绝不写 PROD） |
| `testcopy.db` / `testcopy_n1.db` | 副本库（git 忽略，仅本地取证；含造数行） |
| 本交付件 §二 R-2 | `/api/data/assets` 实测：lhb lag=13 / dzjy lag=8（诚实显示，未动） |
| 本交付件 §二 R-3 | `web/src/` 三表 grep：均 0 命中 |

---

## 十、后续流程

开发交付 → PM 受理检查 → 粗评（独立实测 N1-N4）→ **必派 R11**（含代码改动，复核以 R-1 分桶/文案、N1-N4 为主）→ 结案评审 → 结案 → 回写主表 #498。

---
*开发 · 2026-12-01 · DS-DEV-038（决策 B 落地 · R-1~R-4 交付）· N1-N4 四条全过 + 零写 PROD + 原型 sha256 不变 · 待 PM 粗评 + 必派 R11*
