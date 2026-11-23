# 交付 · DS-DE-041 · 统一拒绝加载守门（数据工程）

> **承接角色**：数据工程（`PM-099 §六` 独立执行）
> **派单**：`流转/派单-DS-DE-041-统一拒绝加载守门-数据工程.md`（2026-11-13 16:0x）
> **编号**：`DS-DE-041`　|　**台账回合**：`DE-048`
> **执行**：2026-11-13 20:0x~20:1x（模块 + 4 个接入点 + 11 个单测 + 全量 100 passed）
> **验收**：R11 时序（交付 mtime 晚于派单）；**生产库零写入**（md5 与 `de040` 锚点逐字节相同）；`src/` 仅新增守门模块 + 4 处插检查

## 一句话结论

**这道门现在只有一个入口**：`src/data/load_guard.py`，缺表 / 缺列 / 行数不足 / 历史起点不足 / registry 覆盖起止为空——五类情况一律抛 `ReferenceDataMissing` 拒绝加载，并留结构化痕迹（缺什么、影响哪些表、`checked_at`、调用点）。已把**组池、市值派生、截面加载、票池读取**四条在用路径接进去；负向测试实测 5 次全部拒绝（含三个接入点各自的原样报错），正向生产库全档位 PASS，接入前后同一输入结果逐项相同。**没有 warning-only、没有默认值填充、没有 try/except 吞掉守门异常**，并顺手移除了 `collect_periods` 里原有的一个「读库失败就 `available=set()` 继续跑」的静默降级。

---

## 一、关键参考数据清单（判据写死在 `CRITICAL` 常量）

| 表 | 必备字段 | 必备区间（`min_start`） | 行数下限 | 缺失时拒绝的理由（受影响产物） |
|---|---|---|---|---|
| `trade_calendar` | `trade_date, is_open` | **2010-01-04**（库基线起点；registry 声明源覆盖 2010-01-01） | 200 | 月末调仓日 / 任意按交易日对齐的 ETL 与因子 / 回测持有期计数 |
| `stock_daily` | `code, trade_date, open, high, low, close, volume, amount` | **2010-01-04** | 500 | `daily_market_cap`（市值=股本×收盘）/ 成分池市值与流动性筛选 / 全部价量因子 |
| `stock_meta` | `code, name, ipo_date, status` | —（快照表） | 100 | 成分池次新剔除与上市天数 / 退市停牌判定 |
| `share_capital` | `code, change_date, total_shares, circulating_shares` | — | 500 | `daily_market_cap` 派生源（缺则市值不可算）/ 30–200 亿筛选 |
| `daily_market_cap` | `code, trade_date, circulating_mv` | **2010-01-04** | 500 | 成分池市值区间筛选 |
| `universe_snapshot` | `rebalance_date, code, included, rule_version` | — | 100 | gate1 截面 IC / 选股与回测票池来源 |

**第五类判据（本项目特有，照派单适配项落地）**：上述族在 `data_source_registry` 必须**已登记且 `cover_start`/`cover_end` 非空**——覆盖起止未实测标注，就无法区分「本来没有」和「该有却没有」，一律视为**不齐备**（`registry_row_missing` / `registry_cover_null`）。

> **不做新鲜度判定**：数据滞后属监控项（`scripts/data_asset_health.py`），若塞进加载门会把手误判成「缺失」，故明确排除（本单边界内不越界判质量）。

## 二、守门入口与返回结构

```python
from src.data import load_guard
res = load_guard.require_reference_data(db_path="data/fusiontrader.db", profile="prod_all")
# 不齐备 → raise ReferenceDataMissing(res)；齐备 → 返回 res

# 逐期循环内调用（带缓存，键含库文件 mtime+size，库改动自动重校验）
load_guard.require_cached(db_path=..., profile="lite_read")
```

返回结构（`data/load_guard/last_check.json` 同款）：

```json
{"ok": true, "profile": "prod_all", "db": "...fusiontrader.db", "as_of": "2026-11-13",
 "checked_at": "2026-11-13T20:12:41", "caller": "cli",
 "checked": [{"table": "trade_calendar", "ok": true, "rows": 4128, "first": "2010-01-04"}, ...],
 "missing": [],                       // 不齐备时逐条：{table, kind, detail, impacts[]}
 "impacts": [], "cover": {"trade_calendar": {"cover_start": "2010-01-01", "cover_end": "2026-12-31", ...}}}
```

**`kind` 五类**：`table_missing` / `column_missing` / `rows_below_min` / `span_short` / `registry_row_missing`、`registry_cover_null`。
**留痕**：每次校验都追加一行 JSON 到 `data/load_guard/guard_log.jsonl`（可用 `FT_GUARD_DIR` 改目录），**通过与拒绝都记**。
**独立调用**：`python -m src.data.load_guard --db <path> --profile <name>`，退出码 `0`=通过 / `2`=拒绝（可作脚本与 CI 前置）。

**两个档位**（明示，非后门）：`prod_*` 为生产写入路径（含历史起点 + registry 覆盖校验）；`lite_read` 仅结构校验（表/列/行数），**只用于只读读取器与测试夹具**，生产写入路径不得使用。

## 三、负向测试原始输出（故意抽表 / 清空 / 改起点 → 全部拒绝）

`scripts/de041_gate_evidence.py` 实测输出（原始文本，未修字）：

```
[negative/table_missing            ] REJECT -> 参考数据不齐备，拒绝加载：universe_snapshot(table_missing)
      - [table_missing] universe_snapshot: 库内无此表
[wired/load_universe               ] REJECT -> 参考数据不齐备，拒绝加载：universe_snapshot(table_missing)
      - [table_missing] universe_snapshot: 库内无此表
[wired/stage_market_cap            ] REJECT -> 参考数据不齐备，拒绝加载：trade_calendar(span_short), stock_daily(span_short), share_capital(rows_below_min), data_source_registry(registry_row_missing)×3
      - [span_short] trade_calendar: 首条 2024-01-02 > 必备起点 2010-01-04
      - [span_short] stock_daily: 首条 2024-11-04 > 必备起点 2010-01-04
      - [rows_below_min] share_capital: 实测 0 行 < 下限 500
      - [registry_row_missing] data_source_registry: 族 trade_calendar 未在 registry 登记
      - [registry_row_missing] data_source_registry: 族 stock_daily 未在 registry 登记
      - [registry_row_missing] data_source_registry: 族 share_capital 未在 registry 登记
[wired/collect_periods             ] REJECT -> ...（trade_calendar/stock_daily span_short + 3 个 registry_row_missing）
[wired/stage_snapshot              ] REJECT -> ...（stock_meta 2 行<100、share_capital 0 行<500、daily_market_cap 表缺失 + 5 个 registry_row_missing）
[guard/db_not_found                ] ERROR  -> OperationalError: unable to open database file   ← 守门异常显式抛出，未吞
summary: {'refused': 5, 'passed': 1, 'unexpected': 1}   log_lines: 6
```

证据文件：`data/de041/gate_evidence.json`、`data/de041/guard/guard_log.jsonl`（6 行留痕，含 caller 与 impacts）。

## 四、正向测试与「接入前后行为一致」

| 项 | 证据 |
|---|---|
| 生产库全档位通过 | `prod_all` 6/6 表 PASS（`trade_calendar` 4,128 行首条 2010-01-04；`stock_daily` 14,196,628 行；`stock_meta` 5,563；`share_capital` 197,841；`daily_market_cap` 13,486,834；`universe_snapshot` 1,123,726）；`prod_market_cap` / `prod_universe_snapshot` / `prod_cross_section` 三档各自 PASS，退出码 0 |
| 行为与接入前一致 | 单测 `test_behavior_identical_before_after_wiring`：同一库同一期，经守门的 `load_universe` 结果 == 直查 SQL 结果，且「守门开 / 守门关」两次结果逐项相同 |
| 不静默降级 | 单测 `test_wired_load_universe_refuses_instead_of_empty_list`：缺表时抛 `ReferenceDataMissing`，**不退化成返回 `[]`** |
| 守门不吞异常 | 单测 `test_missing_db_file_fails_loudly` + 证据用例 `guard/db_not_found`：库文件不存在直接 `OperationalError` 抛出 |

单测：`tests/test_ds_de041_load_guard.py` **11 passed**（表缺失/列缺失/行数不足/起点不足/registry 空值 + 正向 + 不降级 + 不吞异常 + 行为一致 + 夹具档）。
全量回归：`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **100 passed**（原 89 + 新增 11，无回归）。

> **须说明的并发情况（不是本单缺陷，但会影响你跑回归看到的数字）**：20:1x 期间另一角色在 `src/factors/` 落了 `preprocess.py`(20:11:27)、`registry.py`(20:12:46)、`testing.py`(20:12:10) 及三个测试文件（20:13:10~20:13:29，属 `SL-DEV-009` 因子工程化在途开发）。它们把用例总数从 100 抬到 182，其中 **13 个失败全部在这三个新文件里**（`test_factors_preprocess/registry/testing`），三个文件的 `grep load_guard` 均为 0 命中。**排除这三个在途文件后复跑：100 passed**（命令：`pytest tests -q --ignore=tests/test_factors_preprocess.py --ignore=tests/test_factors_registry.py --ignore=tests/test_factors_testing.py`）。

## 五、已接入 / 未接入清单

### 已接入（4 个，全部为「读参考数据」的位置）

| # | 位置 | 档位 | 说明 |
|---|---|---|---|
| 1 | `src/data/universe_etl.py::stage_snapshot` | `prod_universe_snapshot` | 组成分池前校验（日历/行情/元数据/股本/市值） |
| 2 | `src/data/universe_etl.py::stage_market_cap` | `prod_market_cap` | 派生市值前校验（股本/行情/日历） |
| 3 | `src/factors/cross_section.py::collect_periods` | `prod_cross_section` | **票池+行情加载点**（截面/准入的唯一库驱动加载入口） |
| 4 | `src/data/universe_store.py::load_universe` | `lite_read`（带缓存） | 逐期取票池的底层读取器 |

> 接入点选择的理由：守门放在**加载函数**而不是编排函数，这样「传入内存数据」的纯计算路径（`run_from_periods`）不会被误拦，而**任何从库里取参考数据的路径都绕不过去**。

### 未接入（含原因与计划）

| 位置 | 为什么本轮不接 | 计划 |
|---|---|---|
| `stage_calendar / stage_daily / stage_meta / stage_share / stage_st_history` | **生产者**：它们负责生成参考数据，硬门会在首次灌库（bootstrap）时自锁 | 下一轮改为「写入后复校」`verify_after_load`（产完即校验行列与起点） |
| `src/data/pipeline.py::run_pipeline` | 同上，原始灌库路径（含 `clear=True` 重建库） | 同上（灌后复校），不在灌前硬拦 |
| `src/factors/pipeline.py::run`、`src/selection/engine.py`、`src/backtest/engine.py` | 消费的是 `signals`/`selection_results`，非原始参考数据；其中 `load_universe` 已间接经门 | 下一轮按「消费对象」逐条定档 |
| `scripts/` 下 30+ 个 `de0xx` 一次性脚本 | 多为取证/回填脚本，部分直接 `sqlite3.connect` | 下一轮：统一改为 `import load_guard` 前置 + 统一入口 |

## 六、一处行为变更（如实列出）

`src/factors/cross_section.py::collect_periods` 原有：

```python
try:
    available = {row[0] for row in conn.execute("SELECT DISTINCT code FROM stock_daily")}
except Exception:
    available = set()          # 读库失败 → 静默降级（预筛失效但照跑）
```

本单**删除了这个 `except`**（改成 `try/finally`），理由：这正是派单禁止事项⑤「不得让守门自身成为静默点」的同类病灶——读库失败时它会让预筛静默失效并继续跑。**仅在异常路径上行为变化**；正常路径结果不变（100 passed + 行为一致单测覆盖）。

## 七、边界

- **零写库**：生产库 `data/fusiontrader.db` md5 `72a61371…db61` 与 `DS-DE-040` 锚点**逐字节相同**（mtime 仍 20:02:25，本单未写）；未建表、未改任何数据、未改业务口径、未改指标算法、未判 gate、未判数据可用性、未恢复策略线。
- **代码改动范围**：新增 `src/data/load_guard.py`；`universe_etl.py`（import + 2 处插检查）、`universe_store.py`（import + 1 处插检查）、`cross_section.py`（import + 1 处插检查 + 删 1 个吞异常）；新增测试 1 个文件、证据脚本 1 个。**未改任何计算逻辑与阈值。**
- **留痕目录**：生产运行默认 `data/load_guard/`（本单证据跑在 `data/de041/guard/`）。

## 八、待办（本单不做）

1. **生产者路径的「灌后复校」**（`stage_*` / `run_pipeline`）——下一轮。
2. `scripts/` 一次性脚本统一接入——下一轮批量改。
3. `开发流程规范` 阶段 0 checklist 若要引用「统一入口」的做法，需由架构/PM 决定是否回写文档（本单未改规范文件）。
