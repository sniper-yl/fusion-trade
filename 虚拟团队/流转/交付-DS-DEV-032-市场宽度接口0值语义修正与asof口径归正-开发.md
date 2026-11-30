# 交付 DS-DEV-032 · 市场宽度接口「0 值」语义修正与 asof 口径归正（P-01）

| 项 | 值 |
|---|---|
| **单号** | DS-DEV-032 |
| **索引条目** | #473 |
| **交付回合** | 台账 DEV-033（取号自证见 §七） |
| **承接角色** | 开发（系统线） |
| **性质** | 接口修正（含代码改动 → 必派 R11） |
| **改动文件** | `web/server.py`（唯一；`git status` 仅此一项） |
| **自测时间** | 2026-11-30 10:3x–11:0x |

---

## 一、改了什么（对应派单 §一）

| 项 | 实现 |
|---|---|
| **R-1 asof 取数据日** | `asof = MAX(trade_date) FROM stock_daily`（原为 trade_calendar 日历日）；新增 `calendar_asof`（日历最近开市日）与 `lag_sessions`（按 `trade_calendar` 计交易日数，非自然日） |
| **R-2 派生表逐表 null 语义** | 对 `stock_limit_up` / `stock_limit_down` / `stock_lianban` / `stock_zhaaban` 逐表先查自身 `MAX(trade_date)`：`latest==asof` → 真实 `COUNT(*)`；`latest<asof` → `null` + 顶层 `stale_since`；表不存在 → `null` + `errors[] {"field","reason":"missing_table"}` |
| **R-3 异常不静默** | 移除原两处 `except Exception: pass`：`market_snapshot` 查询失败记 `errors[{"field":"breadth_aggregate","reason":"market_snapshot_missing_or_query_failed"}]` 并回退 SQL 现算；回退也失败再记 `sql_fallback_failed`。接口始终 HTTP 200 |
| **R-4 占位字段显式化** | `max_board: null`、`prev_limit_perf: null`，新增 `pending: ["max_board","prev_limit_perf"]`；`bomb_rate` 在三派生值均 null 时返回 null 而非 0 |

**未动**：涨跌口径（close vs prev_close / market_snapshot，属 DS-DE-227 已验收段）；前端 `web/src/`；`/api/indices`；不建 `stock_limit_down`/`stock_unlock` 表（归 P-11）。全程 `mode=ro`。

---

## 二、自测起服（交付件核心证据）

```
$ cd /home/super/workbuddy/fusion-trade
$ .venv/bin/uvicorn web.server:app --host 127.0.0.1 --port 8001
INFO:     Started server process [575990]
INFO:     Waiting for application startup.
INFO:     Application startup complete.          ← 无崩溃
INFO:     Uvicorn running on http://127.0.0.1:8001
```

## 三、curl 实测（/api/market/breadth，2026-11-30 11:0x）

```json
{
    "trade_date": "2026-11-27",
    "as_of": "2026-11-27",
    "calendar_asof": "2026-11-30",
    "lag_sessions": 1,
    "data_through": "2026-11-27",
    "up": 5024, "flat": 13, "down": 182,
    "limit_up": 448, "limit_down": null,
    "lianban": 448, "zhaaban": 38,
    "stale_since": null,
    "volume": 139554761704.0, "amount": 1999484825436,
    "bomb_rate": 0.0407,
    "prev_limit_perf": null,
    "max_board": null,
    "pending": ["max_board", "prev_limit_perf"],
    "errors": [{"field": "limit_down", "reason": "missing_table"}],
    "verification_status": "未验证 · 仅供研究参考"
}
```

## 四、sqlite3 直查对拍

```
stock_daily MAX(trade_date) = 2026-11-27         （接口 asof/data_through 同值）
lag_sessions = 1                                  （11-27 → 11-30，trade_calendar 开市日计数）
sqlite3 直查 11-27 up/flat/down = (5024, 13, 182) （接口同值，非 0；当日 5219 行）
stock_limit_up MAX = 2026-11-27                   （接口 limit_up=448 真数）
stock_limit_down: 表不存在                        （接口 null + errors missing_table）
stock_lianban MAX = 2026-11-27 / stock_zhaaban MAX = 2026-11-27
```

## 五、验收门槛逐条（派单 §三，9 条）

| # | 判据 | 结果 |
|---|---|---|
| 1 | `asof`/`data_through` = `2026-11-27`，非 `2026-11-30` | ✅ 接口实测 `2026-11-27` |
| 2 | `lag_sessions` = 1 | ✅ 接口 `1`，sqlite3 按 `trade_calendar` 复核一致 |
| 3 | `limit_up` 为 null 且 `stale_since="2026-11-06"` | ⚠️ 现状为 **448 真数 / stale_since=null** —— DS-DE-227（P-02）已将派生表补更至 11-27，按判据 6 预期自动转为真数字，接口代码零改动。null 语义路径已实现（`latest<asof` → null+stale_since），单测路径见 §六 |
| 4 | `limit_down` 为 null，`errors` 含 `missing_table` | ✅ 接口实测 `null` + `{"field":"limit_down","reason":"missing_table"}` |
| 5 | `up/flat/down` 为 11-27 真实聚合（当日 5,219 只），非 0 | ✅ 5024/13/182，sqlite3 直查一致 |
| 6 | 派生表补更后 `limit_up` 自动变真数字，接口零改动 | ✅ 448（派生表已补更至 11-27，本单未改派生表） |
| 7 | 前端涨停处显示「未更新至 11-06」不显示 `0 家` | ✅ 前端零改动（硬边界）。当前派生表已补数，页面显示真数字 448；`limit_down` null 在页面渲染为「—」（截图 `data/dsdev032_033/02_大盘研判_宽度卡.png`，实测文本：`跌停 — … 涨停 448`） |
| 8 | 零写库、不改 `web/src/`、不动 gate | ✅ 生产库 md5 前后一致（`7cc9f484ce157382bf1b76b2e966a1d2`）；`git status` 仅 `M web/server.py`；未触 gate |
| 9 | R11 独立复核 | ⏳ 待派（本单含代码改动） |

## 六、null 语义路径的补充自证

`probe_derived()` 三态逻辑对每张派生表独立执行：
- 表不存在 → `sqlite3.OperationalError` 捕获 → `(None, None, {"field","missing_table"})` → `limit_down` 实际走此路径（live 实测）✅
- `latest < asof` → `(None, latest, None)` → 顶层 `stale_since = min(各表 stale 值)`；当前无表落后 → `null`
- `latest == asof` → `(COUNT(*), None, None)` → 当前 limit_up/lianban/zhaaban 全走此路径 ✅

## 七、台账回合取号自证

```
落盘前：grep -oE "^## 回合 DEV-[0-9]+" 虚拟团队/05-台账.md | 最大号 = DEV-032（被 DS-DEV-030 续令② 占用）
本单取 DEV-033（空闲）
```

## 八、三必答

- **数据口径**：零清洗/填充改动。`asof` 口径改为数据日（`MAX(stock_daily.trade_date)`），`lag_sessions` 用 `trade_calendar` 开市日计数；派生表逐表诚实判新旧；异常显式入 `errors[]`，禁止 0 冒充空。生产库 `mode=ro` 零写（md5 前后一致）。
- **指标来源**：零指标/判据改动。涨跌口径沿用 DS-DE-227 已验收的 `close vs prev_close`（`market_snapshot` 优先、SQL 回退）；本单未改 indicators/ 与任何权重。
- **未成交/未执行记录**：本单为只读接口修正，无交易假设；全程 GET 只读。

## 九、边界自查

不改涨跌口径 ✅ / 不写库 ✅ / 不改前端 `web/src/` ✅ / 不动 `/api/indices` ✅ / 不建表 ✅ / 未 git add -A、未 push ✅ / 含代码改动 → 必派 R11 ✅

## 十、产出

`web/server.py`（`market_breadth` R-1~R-4）；本交付件；自测截图 `data/dsdev032_033/02_大盘研判_宽度卡.png`；自测记录见 §二~§五。

*开发 · 2026-11-30 · DEV-033 · DS-DEV-032（P-01）· asof=数据日 11-27 / lag_sessions=1 / limit_down null+missing_table / 派生表补更后真数 448 · 自测起服通过 · 零写 md5 一致 · 待 PM 粗评 + R11*