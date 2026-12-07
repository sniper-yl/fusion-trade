# 粗评 DS-DEV-062 · 指数切换功能（PM 自查，非独立复核）

> 受理检查 + 粗评：PM-1050 · 2026-12-06 · 索引 #565 · 交付件 12-06（台账回合 DEV-057）
> R11（派单 §八 必派）另派：DS-QA-212，委托 `orchestrator/v1/state/todo/R11_DS-DEV-062.md`

## 一、受理检查（③，不判对错）

| 项 | 结果 |
|---|---|
| 流程合规 | ✅ 派单 PM-1029（#565，pre_dispatch EXIT=0）；台账回合 DEV-057 在案；真独立开发会话（跨日续做如实标注） |
| 交付件齐全 | ✅ 首行「# 交付：DS-DEV-062」；三必答齐；遗留 1 项如实登记（分时未接=派单授权的降级路径） |
| 取证落盘非零 | ✅ `data/dsdev062/` 4 件 428KB（3 指数切换截图 + 端点证据） |

## 二、粗评（④，PM 独立复验，自查非采信）

| 交付声明 | PM 实测 | 结论 |
|---|---|---|
| 端点 `/api/market/index-kline` | PM 实测 000001.SH/399001.SZ/000300.SH 均 200 实数据（窗口 2026-02-05 起 200 日）；BADCODE → 空 kline + verification_status 注记，不 500 | ✅ |
| 7 指数选择器 + 动态标题 | DashboardView selectedIndex/switchIndex/初始拉取锚点实测在位；标题含「分时数据未就绪，当前展示日K」如实降级标注 | ✅ |
| R7 自纠（ASC LIMIT 200 远古数据 → DESC 子查询） | 实测末条 2026-12-04（非 1991） | ✅ |
| benchmark 库状态 | index_daily 32,938 行 MAX=12-04（=275 续令 apply 后水位，PM-1049 已验） | ✅ |
| volume 可选化 | TradingChart KlineItem volume?: number + 注释 DS-DEV-062 锚点（视图无 volume 如实不返，禁造数） | ✅ |
| 白名单 | 改动 4 文件（server.py/api.ts/DashboardView/TradingChart）全在派单 §七 白名单；生产库零写 | ✅ |
| build | 自报 EXIT=0 ×3（QA-212 复跑） | ✅ |

## 三、粗评结论

**PASS（无 CAVEAT）**：功能完整（7 指数切换/降级如实标注/非法 code 空态）、R7 自纠处理得当、白名单零越权。遗留「分时分钟数据未接」系派单授权的降级路径（DS-DE-275 后另单切换），登记不阻断。按派单 §八 派 R11（DS-QA-212）。

*PM 自查 · 非独立复核 · 2026-12-06 · PM-1050*
