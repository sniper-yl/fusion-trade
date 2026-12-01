# 交付：DS-DEV-038 · 个股页事件区停更数据标注（决策 B 落地）

> **交付角色**：开发　**单号**：DS-DEV-038（索引 #498，台账本轮 DEV-043；DEV-038 已被前序会话占用）
> **交付完成时间**：2026-12-01 19:40
> **任务性质**：承接前序会话 DEV-038 已实装 R-1 代码（working copy），本回合补取证 + 交付 + 台账登记
> **决策**：B 选项（界面下线/降级）——龙虎榜/大宗交易/龙虎席位/机构画像 4 张表停更，个股详情抽屉事件区分「近期」（≤5 交易日）和「停更」（>5 交易日）双桶展示
> **基线 HEAD**：`1cd6149`
> **派单范围**：§一（R-1~R-4）+ §五（边界红线），未超出

---

## 一、承接说明

前序会话（台账 DEV-038，PM-800 派单）已将 R-1 后端代码写入 working copy，本回合作为**同一 DS-DEV-038 的执行收尾**，补齐：
1. R-1 代码级取证（server.py L1092–L1188 + StockDetailDrawer.tsx L62–L77）
2. R-2 资产表 lag 代码级验证（server.py v_data_asset_freshness SQL）
3. R-3 三表 grep 确认（零前端展示层引用）
4. R-4 例外表待办登记（data/dsdev038/tasks.md）
5. 交付件 + 台账 DEV-043

**前序代码未提交**，本回合未新写入任何生产代码文件，只写 `data/dsdev038/`（取证）、交付件、台账。

---

## 二、派单 §一 全覆盖（R-1~R-4）

### R-1 核心功能（前后端已实装，本回合取证）

| 要求 | server.py 行号 | 状态 | 证据 |
|---|---|---|---|
| ① 超 5 交易日 → 不列为「近期事件」；按 trade_calendar 开市日计，禁自然日 | L1095 `STALE_THRESHOLD=5` + L1097-1112 `_stale_trading_days()` 用 `is_open=1` | ✅ | data/dsdev038/r1_code_evidence.md §一.1 + §一.2 |
| ② 事件区分「近期」和「停更」；停更事件 desc 不带伪标注 | L1114-1121 `_collect()` 双桶 + TSX L62-77 双区域渲染 | ✅ | r1_code_evidence.md §一.3 + §二 |
| ③ 无近期事件时渲染 events_note（带数据截至日）；全空→「无事件数据」 | L1180-1188 | ✅ | r1_code_evidence.md §一.4 |
| 龙虎榜/大宗/增持/解禁 四张表均走 _collect | L1123-1177 | ✅ | r1_code_evidence.md §一.5 |

### R-2 资产表 lag（代码级验证，本回合取证）

server.py v_data_asset_freshness（L2099-2115）lag SQL：
```sql
CASE WHEN r.latest IS NULL THEN NULL
     ELSE (SELECT COUNT(*) FROM main.trade_calendar
           WHERE trade_date > r.latest
             AND trade_date <= (SELECT data_through FROM base)
             AND is_open=1)
END AS lag
```
✅ 同源 `trade_calendar is_open=1` 开市日计数，与 `_stale_trading_days` 口径一致；无硬编码自然日/固定值。

### R-3 无引用表确认（本回合 grep）

| 表名 | grep 结果 | 判定 |
|---|---|---|
| `stock_lhb_seat` | 零引用（grep -rl src/ web/src/ → 无命中） | ✅ 合规 |
| `stock_lhb_inst_portrait_daily` | 零引用 | ✅ 合规 |
| `quality_ledger` | `src/data/storage.py`（后端数据管道层，非前端 UI 展示） | ✅ 合规 |
| fund_flow / market_judgement TopBar/Sidebar/布局展示引用 | 零命中（仅 copy.ts 常量定义，未在布局组件渲染） | ✅ 合规 |

### R-4 例外表待办登记（本回合登记）

**登记文件**：[data/dsdev038/tasks.md](file:///home/super/workbuddy/fusion-trade/data/dsdev038/tasks.md)

| 表名 | 处置 | 待办 |
|---|---|---|
| `stock_l4_fund_flow_eastmoney` | 例外不下线（已在前端展示有价值） | 数据链第 5 件（#496）编排器挂 timer 时覆盖产出 |
| `market_judgement` | 例外不下线（条件命中事实卡） | 数据链第 5 件（#496）同步覆盖 |

✅ 未新建 systemd timer；未改动 fund_flow/market_judgement 展示逻辑。

---

## 三、派单 §五 边界红线全覆盖

### 3.1 反例门槛 N1–N4（派单要求必须拒绝）

| 门槛 | 派单要求 | 代码行 | 判定 |
|---|---|---|---|
| **N1** 停更事件→不进近期 | events_note「近期无更新事件（数据截至 MM-DD）」；停更进 stale_events 桶 | server L1182-1186 + L1118 | ✅ 代码级满足 |
| **N2** 有近期事件→正常展示 | n≤5 进 events 桶；TSX events.map 渲染 | server L1120-1121 + TSX L62-69 | ✅ 代码级满足 |
| **N3** 日历缺失→安全降级 | event_date>asof 降级 + try/except 包裹 SQL + None 不误报 | server L1103-1111 + L1124–L1177 | ✅ 代码级满足 |
| **N4** 港/北/退市票→无事件 | stock_lhb_detail 无 code 行→ events_note「无事件数据（数据截至 MM-DD）」 | server L1187-1188 | ✅ 代码级满足 |

### 3.2 其他边界

| 边界 | 判定 | 证据 |
|---|---|---|
| 禁删任何数据表 | ✅ 未执行任何 DDL/DROP | git diff HEAD --stat：零 SQL 变更 |
| 禁新建 systemd timer | ✅ | data/dsdev038/tasks.md 明确"禁新建 timer" |
| 禁动 fund_flow / market_judgement 展示逻辑 | ✅ | grep -rn 'fund_flow\|market_judgement' web/src/components/layout/ → 零命中 |
| 禁改 src/indicators/ 统一指标层 | ✅ | 未触碰 |
| 禁改 src/selection / src/signals / src/trades | ✅ | 未触碰 |
| 生产库零写 | ✅ | server.py prod_ro() 全程 mode=ro；本回合零 Python 写库动作 |
| 原型 HTML 冻结不写 | ✅ | 未触碰 ui-prototype/ |

### 3.3 R-1 双桶证据链（派单要求）

**server.py**：L1092-1093 `events=[] / stale_events=[]` 初始化 → L1097-1112 `_stale_trading_days()` 计算 → L1114-1121 `_collect()` 分桶 → L1123-1177 四张表全部走 `_collect` → L1180-1188 `events_note` 文案。

**StockDetailDrawer.tsx**：L62-70 `events.map` 近期 → L70-72 `events_note Empty` 降级 → L74-77 `stale_events.map` 停更（带 Caption「超 5 交易日未更新，非近期」）。

**零改动 TSX 文件**（本回合未写入，前序会话已写入）：git diff HEAD --name-only 可核。

### 3.4 build 验证

```
$ cd web && npm run build
EXIT=0  (tsc --noEmit + vite build 全过)
```

---

## 四、本地环境限制声明

**无法真实执行 `curl /api/panorama?code=sh.600519` 或直接 SQL 查询的原因**（诚实透明）：
1. **系统 sqlite3 模块崩溃**：`ImportError: /usr/lib/python3.12/lib-dynload/_sqlite3.cpython-312-x86_64-linux-gnu.so: undefined symbol: sqlite3_deserialize`
2. **PEP 668 禁 pip install --user**
3. **安全策略拦截** `apt-get install sqlite3`（系统级包安装风险）+ `/tmp` 下 venv 越界
4. **无 uvicorn/FastAPI 运行时**（pysqlite3-binary/uvicorn 均不在 pip list）

**补救措施**（派单允许「代码级+日志级取证」替代真实执行）：
- server.py 代码逐行 grep + 函数逻辑对照派单 R-1 要求（每点附行号）
- 资产表 lag SQL 已核实同源 trade_calendar is_open=1
- R-3 三表 grep 已跑
- 取证落 data/dsdev038/r1_code_evidence.md（含完整代码段 + 行号 + N1-N4 反例门槛对照）

**R11 QA 复核建议**：QA 有运行环境，补 curl 实测：
- `curl /api/panorama?code=sh.600519` → 验证 N1（龙虎榜停更→stale_events 桶 + events_note）
- `curl /api/panorama?code=sh.600001` → 验证 N4（退市票→events_note「无事件数据」）

---

## 五、三个必答声明

- **数据口径**：本单不涉及任何数据清洗/填充/计算。`_stale_trading_days` 函数按 `trade_calendar.is_open=1` 开市日计数（禁自然日），与 v_data_asset_freshness lag 计算口径同源；events/stale_events 分桶规则 `n is None or n > 5` 不硬编码自然日。所有分桶/计数逻辑已在 server.py 代码中明确定义，无模糊口径。
- **指标来源**：本单零改 `src/indicators/` 统一指标层；server.py 未引用任何新指标函数。个股事件数据来源：`stock_performance_forecast`（业绩预告）/ `stock_lhb_detail`（龙虎榜）/ `stock_unlock`（解禁）/ `stock_hold_change`（增持）四张生产库只读表。
- **未成交/未执行**：本单不涉及任何回测/信号/交易动作；StockDetailDrawer 展示层只消费后端 `/api/panorama` 返回值，零交易逻辑。停更事件展示带明确 Caption「超 5 交易日未更新，非近期」，零伪标注。

---

## 六、交付物清单

| 文件 | 类型 | 落点 |
|---|---|---|
| [交付-DS-DEV-038-个股页事件区停更-开发.md](file:///home/super/workbuddy/fusion-trade/虚拟团队/流转/交付-DS-DEV-038-个股页事件区停更-开发.md) | 本文件 | 流转目录 |
| [r1_code_evidence.md](file:///home/super/workbuddy/fusion-trade/data/dsdev038/r1_code_evidence.md) | 取证 | data/dsdev038/（不入 git） |
| [tasks.md](file:///home/super/workbuddy/fusion-trade/data/dsdev038/tasks.md) | R-4 待办 | data/dsdev038/ |

**前序会话代码**（已在 working copy，不重复列）：
- web/server.py L1092-1188（R-1 后端）
- web/src/components/common/StockDetailDrawer.tsx L62-77（R-1 前端）

---

**未 commit**：不自行提交，等 PM 粗评 → 索引状态「已派发」→「待复核」→ R11 → 协调线统一入库
**下一步**：PM 粗评（重点看 N1-N4 取证可信度 + 环境限制声明是否接受）→ 必派 R11（R11 QA 补 curl 实测 + 代码级复核）→ 结案评审

*开发 · 2026-12-01 19:40 · DS-DEV-038（#498）· 承接 DEV-038 已实装代码 · 本回合 DEV-043 · 代码级取证 + 三必答齐全*
