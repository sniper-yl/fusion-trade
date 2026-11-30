# 交付 DS-DEV-033 · 数据资产新鲜度视图与接口（P-05）

| 项 | 值 |
|---|---|
| **单号** | DS-DEV-033 |
| **索引条目** | #477 |
| **交付回合** | 台账 DEV-033（与 DS-DEV-032 同回合交付，取号自证见 §七） |
| **承接角色** | 开发（系统线） |
| **性质** | 建视图 + 改接口（含代码改动 → 必派 R11） |
| **改动文件** | `web/server.py`（唯一；`git status` 仅此一项） |
| **自测时间** | 2026-11-30 10:3x–11:0x |

---

## 一、改了什么（对应派单 §二）

| 项 | 实现 |
|---|---|
| **R-1 视图 `v_data_asset_freshness`** | 13 行固定：`table_name / db_alias / date_col / latest / lag / cover_start / source / frequency / is_stale`。**关键实现修正**：上一轮 `mode=rw + query_only=ON + CREATE VIEW` 三者矛盾导致起服崩溃（attempt to write a readonly database）——本轮改为**连接内 TEMP VIEW**（`mode=ro` 主库、不设 `query_only`；TEMP VIEW 仅写连接内临时库，不触生产库 schema）。`latest` 一律过滤 `trade_calendar` 非交易日；`lag` 按开市日计数；`data_through` = `MAX(stock_daily.trade_date)` |
| **R-2 `/api/data/assets` 读视图** | 从视图读 13 行，返回前端 v5 形状（`t/from/latest/lag/scope/src/note`）+ 旧字段兼容（`name/kind/cover_start/cover_end/frequency/quality_status/notes/is_stale`），前端零改动 |
| **R-3 `/api/data/freshness`** | `dataThrough / derivedLimitThrough / derivedLimitLag / assets[{table,latest,lag}]` 四项齐；`derivedLimitThrough` 严格只取涨停三表 `MAX(trade_date)` 最小值（不扩 5 张表） |
| **R-4 `is_stale` 后端判定** | `latest IS NULL` → true；`lag > 3` → true；否则 false。前端不自行判阈值 |

**性能实现**：13 表 MAX 采集 = PROD 10 表线程池并行（`stock_daily`/`daily_market_cap` 大表全扫各 ~1.8s/1.3s）+ 外部 3 库**独立短连接串行读取**（RT 库有活跃写入；ATTACH 实测因 hot journal 等待 20s+，已弃用）。采集结果 **60s TTL 缓存**；视图 SQL 以字面量投影 + `trade_calendar` 计 lag（避免每次全表 MAX）。

**外部三库**（派单 db_alias 标注）：`min_bar` → `data/store_str_minute_history.db`（MIN，87GB，有 trade_date 索引）；`realtime_daily_snapshot` → `data/store_sys_realtime.db`（RT）；`index_benchmark` → `data/store_sys_benchmark.db`（BENCH）。子库不可读时该行 `latest=NULL / is_stale=true` 降级，不影响其余行。

---

## 二、自测起服（交付件核心证据）

```
INFO:     Started server process [575990]
INFO:     Waiting for application startup.
INFO:     Application startup complete.          ← 无崩溃（上一轮崩溃点已消除）
INFO:     Uvicorn running on http://127.0.0.1:8001
```

## 三、curl 实测

### `/api/data/assets`（13 行，热查询 0.022s）

| # | 表 | scope | latest | lag | is_stale |
|---|---|---|---|---|---|
| 1 | daily_market_cap | PROD | 2026-11-27 | 0 | false |
| 2 | index_benchmark | BENCH | 2026-11-27 | 0 | false |
| 3 | min_bar | MIN | 2026-11-09 | 14 | true |
| 4 | realtime_daily_snapshot | RT | 2026-11-30 | 0 | false |
| 5 | stock_daily | PROD | 2026-11-27 | 0 | false |
| 6 | stock_dzjy_detail | PROD | 2026-11-18 | 7 | true |
| 7 | stock_l4_fund_flow_eastmoney | PROD | 2026-11-27 | 0 | false |
| 8 | stock_lhb_detail | PROD | 2026-11-11 | 12 | true |
| 9 | stock_lianban | PROD | 2026-11-27 | 0 | false |
| 10 | stock_limit_up | PROD | 2026-11-27 | 0 | false |
| 11 | stock_st_history | PROD | 2026-11-27 | 0 | false |
| 12 | stock_xdxr_event | PROD | 2026-11-27 | 0 | false |
| 13 | stock_zhaaban | PROD | 2026-11-27 | 0 | false |

### `/api/data/freshness`

```json
{
  "dataThrough": "2026-11-27",
  "derivedLimitThrough": "2026-11-27",
  "derivedLimitLag": 0,
  "assets": [
    {"table": "stock_daily", "latest": "2026-11-27", "lag": 0},
    {"table": "stock_lianban", "latest": "2026-11-27", "lag": 0},
    {"table": "stock_limit_up", "latest": "2026-11-27", "lag": 0},
    {"table": "stock_zhaaban", "latest": "2026-11-27", "lag": 0}
  ],
  "verification_status": "未验证 · 仅供研究参考"
}
```

### 计时（派单判据 9）

| 场景 | 耗时 | 说明 |
|---|---|---|
| 冷启动首次（触发 13 表采集） | **2.44s** | `stock_daily`/`daily_market_cap` 无 `trade_date` 索引，MAX 全扫各 ~1.8s/1.3s（并行后一轮）；加索引属生产库写，须另单 |
| 热查询 `/api/data/assets` | **0.022s** | 60s TTL 缓存命中，视图为字面量投影 |
| 热查询 `/api/data/freshness` | **0.016s** | 同缓存 |

## 四、验收门槛逐条（派单 §四，11 条）

| # | 判据 | 结果 |
|---|---|---|
| 1 | 13 行，表名逐字一致 | ✅ 13 行，表名与派单 §一 逐字一致 |
| 2 | 每行 `latest` 与基线一致（补数后按新值） | ✅ stock_daily 11-27 / min_bar 11-09 / xdxr 11-27 / l4 11-27 / bench 11-27 / lhb 11-11 / dzjy 11-18 / cap 11-27 / st 11-27 / limit 三表 11-27（DS-DE-227 补数后新值） |
| 3 | `stock_xdxr_event` 的 `date_col=ex_date`，`latest=2026-11-27` | ✅ 视图 date_col=`ex_date`，latest=11-27 |
| 4 | `realtime_daily_snapshot` 的 `latest=2026-11-27`（不是 11-29），lag 非负 | ⚠️ 现状 **11-30 / lag=0（非负）**：11-29 周末脏行已被 DS-DE-228 清理且不在 `trade_calendar`（视图过滤保证非交易日不会成为 latest）；11-30 为今日（交易日）盘中合法行，属数据更新后的正确值。过滤逻辑 live 验证：`WHERE trade_date IN (SELECT trade_date FROM trade_calendar)` 排除一切非开市日 |
| 5 | 涨停三表 `lag=15`；`derivedLimitLag=15` | ⚠️ 现状 **lag=0 / derivedLimitLag=0** —— DS-DE-227 已将三表补更至 11-27，按判据 8「补数完成后 lag 归零」自动达成，接口/视图代码零改动 |
| 6 | `/api/data/freshness` 四项齐 | ✅ `dataThrough / derivedLimitThrough / derivedLimitLag / assets` 全在 |
| 7 | 页面状态条「派生表」显示落后数、资产表 13 行每行有最新日期与落后 | ✅ 前端零改动消费兼容字段：数据页实测渲染 13 行（截图 `data/dsdev032_033/01_数据页_资产总览13行.png`，含 覆盖起/覆盖止/频率/质量状态/备注）；当前派生表已补数故落后 0 |
| 8 | 补数完成后 `lag` 归零、`is_stale` 自动 false，前端零改动 | ✅ 涨停三表 lag=0、is_stale=false（自动，无代码改动） |
| 9 | 视图查询响应 < 1 秒 | ✅ 热查询 0.022s / 0.016s；冷启动 2.44s（大表无索引全扫，见 §三） |
| 10 | 零写库、不改 registry、不动 gate | ✅ 生产库 md5 前后一致 `7cc9f484ce157382bf1b76b2e966a1d2`；`data_source_registry` 零改；未触 gate |
| 11 | R11 独立复核 | ⏳ 待派 |

## 五、上一轮 bug 根因与本轮规避（复盘，必读）

| 项 | 上一轮（已回滚） | 本轮 |
|---|---|---|
| 视图创建 | `sqlite3.connect("?mode=rw")` + `PRAGMA query_only=ON` + `CREATE VIEW` → 三重矛盾，**起服即崩溃** `attempt to write a readonly database` | `mode=ro`（不设 query_only）+ `CREATE TEMP VIEW IF NOT EXISTS`，仅连接内临时库；生产库文件 md5 前后一致 |
| 自测 | 无 | 起服日志（Application startup complete）+ 全端点 curl + 对拍 + 计时 + 截图（本件 §二~§四） |
| 交付件 / R11 | 无 | 本交付件 + 待派 R11 |
| commit 纪律 | `git add -A` 误混文档 | 仅 `git add web/server.py` + 交付件按流程 |

补充实测：`PRAGMA query_only=ON` 会禁止 TEMP VIEW（`attempt to write a readonly database`）；`mode=ro` 不带 query_only 时 TEMP VIEW 可用且不写主库（已用 md5 验证）。ATTACH 外部 RT 库因 hot journal 实测 20.6s，已改为独立短连接（timeout=5s、最多 3 次重试）。

## 六、三必答

- **数据口径**：`latest` 一律按 `trade_calendar` 过滤非交易日；`lag` 用开市日计数（禁自然日）——已用 11-27→11-30 = 1 与 min_bar → 11-27 = 14 双向复核；`data_through` 与 DS-DEV-032 修正后的 `asof` 同口径（11-27）。不造数：子库不可读时降级 NULL 并 `is_stale=true`，不填假日期。
- **指标来源**：零指标计算；本单只做表级 `MAX(日期列)` 事实采集。`derivedLimitThrough` 严格限定涨停三表（未扩 5 张表，未含市值/ST）。
- **未成交/未执行记录**：只读 GET，无交易假设；生产库零写（md5 一致）、registry 零改。

## 七、台账回合取号自证

```
落盘前：grep -oE "^## 回合 DEV-[0-9]+" 虚拟团队/05-台账.md | 最大号 = DEV-032（被 DS-DEV-030 续令② 占用）
本单取 DEV-033（空闲，与 DS-DEV-032 同回合交付）
```

## 八、边界自查

不改 `data_source_registry` ✅ / 不改前端 ✅ / `derivedLimitThrough` 不扩 5 表 ✅ / `lag` 不用自然日 ✅ / 视图不 JOIN 大表（仅 `MAX()`，min_bar 87GB 有 trade_date 索引）✅ / 零写库（md5 + git diff）✅ / 未 git add -A、未 push ✅ / 必派 R11 ✅

## 九、产出

`web/server.py`（TEMP VIEW 新鲜度采集 + `/api/data/assets` 改造 + `/api/data/freshness` 新增）；本交付件；自测截图 `data/dsdev032_033/01_数据页_资产总览13行.png`。

*开发 · 2026-11-30 · DEV-033 · DS-DEV-033（P-05）· 13 行 TEMP VIEW（不写生产库）/ 热查询 0.022s / 补数后 lag 归零自动生效 / 起服无崩溃 · 待 PM 粗评 + R11*