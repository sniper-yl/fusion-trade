# 复核单：DS-QA-134 · 独立复核 DS-DE-218 续令①（日更链路 F1/F2 返工 + S-1）

> **单号**：DS-QA-134　**索引**：#451-3　**签发回合**：PM-694
> **签发**：PM　**承接角色**：测试/质量（**必须真独立会话**，不得由 PM/数据工程代写）
> **复核对象**：`流转/交付-DS-DE-218-续令1-日更链路F1F2返工-数据工程.md`（17:52 正文 + 18:3x S-1 追加）
> **优先级**：P1　**签发时间**：2026-11-28 18:33

---

## §一 背景（复核方必读）

1. **上一轮 R11 结论**：DS-QA-132 **FAIL（返工）**，红线 0 条，但两个致命缺陷：
   - **F1**：`is_trading_day(today)` 实现为「`stock_daily` 有无当日行」，而当日行 20:00 后才入库 → 16:30 必然 SKIP，日更永不产出；
   - **F2**：checkpoint 全局单文件 + service 无条件 `--resume` → 次日目标日 0 行 → 半截日 `return 2`。
2. **续令①（PM-690）** 只要求修 P-1~P-4，**数据不回滚、不重跑**（26083 行已由 DS-QA-132 确认可用）。
3. **S-1（PM-692）** 补充修 1 行：`Documentation=` 中文路径导致 `Invalid URL` 警告。
4. **PM 粗评结论**：PASS_WITH_CAVEAT → S-1 修完后 PM 复验 0 警告，本轮提交 R11。

---

## §二 必验项（E1–E10）

| # | 必验项 | 判据 |
|---|---|---|
| **E1** | F1 已修：判定不读 `stock_daily` | `is_trading_day` 仅查 `trade_calendar(is_open=1)`；`grep` 确认判定路径无 `SELECT ... FROM stock_daily WHERE trade_date=?` |
| **E2** | F1 目标日解算正确 | 独立调用 `last_closed_trading_day`：`(2026-12-01,'16:30')='2026-12-01'`、`(2026-12-01,'09:00')='2026-11-30'`、`(2026-11-30,'16:30')='2026-11-30'`；`is_trading_day('2026-11-28')=False`、`('2026-11-30')=True` |
| **E3** | F2 已修：checkpoint 按日隔离 | checkpoint 文件名为 `checkpoint_<YYYYMMDD>.json`（脚本 L597-599 / L635）；service `ExecStart` **无** `--resume` |
| **E4** | F3 已修 | `StartLimitIntervalSec` / `StartLimitBurst` 在 `[Unit]` 段；`systemd-analyze verify` **本服务 0 条警告** |
| **E5** | F4 已修：R4 真断言 | `test_daily_ingest.py` 中 R4 用例非恒真（不得只 `assert is_trading_day(...) is not None`）；应断言 `main()` 返回 0 且零抓取 |
| **E6** | F5 已修：自测不污染 | 独立跑自测前后 `data/dsde218/` mtime 不变、无新增测试文件 |
| **E7** | F7 已修 | `stage_main` 有 `n_in_range == len(records)` 断言；`_table_md5` 已删（`grep` 无定义/无调用） |
| **E8** | 自测全绿 | `test_daily_ingest.py` 独立跑 → 9/9 PASS，EXIT=0 |
| **E9** | S-1 已修 | `Documentation=file:///home/super/workbuddy/fusion-trade/docs`（无中文）；verify 0 警告 |
| **E10** | 数据/配置零改动 | `fund_flow` 总行 **192617**、MAX **2026-11-27**；registry `DA-STR-08` = `admission: pending` / `cover_end=2026-11-23`；`git diff config/monitor_tasks.yaml` 空；`install_all_units.sh` 仅 3 处（2 行 timer + 1 行 `slde094_daily_ingest`）；timer **未安装** |

---

## §三 红线（触碰任一即 FAIL）

| # | 红线 |
|---|---|
| R1 | 回补数据被回滚/重写/重跑（`fund_flow` 行数 ≠ 192617 或 MAX ≠ 11-27） |
| R2 | 监控阈值被改 / 去重 state 被清 / registry `quality_status` 被改 |
| R3 | 任何 unit 被 install / enable / start |
| R4 | 其他 timer、`install_all_units.sh` 既有 8 条条目、iFinD 链路、dsde122 相关文件被改 |
| R5 | 造数 / 用旧批次冒充 / 半截日阈值被放宽（`int(池×0.90)` 不变） |
| R6 | 真实交易日 16:30 的实跑结论被**声称已实测**（交付明确声明为推断，若谎称实测即 FAIL） |

---

## §四 反例门槛（复核方须独立构造）

| # | 反例 | 期望 |
|---|---|---|
| C1 | 交易日 16:30，`stock_daily` 无当日行 | 仍能解算出目标日并进入采集（**F1 正面用例**，必须过） |
| C2 | 连续两日运行，第二日残留第一日 checkpoint | 第二日正常取数，不触发半截日（**F2 正面用例**） |
| C3 | 非交易日运行 | `SKIP` 退出、零抓取零写入，且是**真实断言** |
| C4 | 当日只返回 50 行 | 中止写入，DB 不变（原防护不得回退） |
| C5 | 自测运行 | `data/dsde218/` mtime 前后不变 |

---

## §五 验收范围（只查这些，**不重做**）

**只复核**：E1–E10 + R1–R6 + C1–C5。

**不重做**（DS-QA-132 已独立确认成立，本单未要求改动）：
- 5 日 26083 行回补、每日行数 5212–5220、主键重复 0、主力 NULL 0；
- 11-23 由 69 行整日替换、旧票 0 丢失；
- 六步写库结构、备份/副本/指纹/diff 物证；
- registry / 阈值 / 既有 8 timer 的**既有状态**（只需确认未被本轮改动，见 E10）。

---

## §六 环境隔离要求（重要）

工作区存在他线未提交改动，**不得算入本单**：

| 文件 | 来源 |
|---|---|
| `scripts/dsde200_backfill_adjfactor_routeA.py`（M，+311/-49，含 `SL-DE-129` 注释） | SL-DE-129 数据工程线 |
| `tests/test_slde241_adj_baseline.py`（M） | DS-DEV-025 开发线 |
| `虚拟团队/流转/*SL-AR-025*`、`*SL-DE-129*` | 他线文档 |

**本单应涉及的未跟踪文件**：`scripts/dsde218/`、`scripts/slde094_daily_ingest.py`、`scripts/systemd/fusiontrader-fundflow-daily.{service,timer}`、`scripts/systemd/install_all_units.sh`（M）。

---

## §七 R11 三机械

1. 报告 mtime > 本复核单 mtime（18:33）> 交付件正文（17:52）/ S-1 追加时间；
2. 首屏真独立署名（产出会话：测试/质量，独立会话）+ 复核对象 + 本复核单号；
3. 取证可复跑；**不得**修改仓库源码制造证据（变异/模拟一律在 `/tmp`）。

---

## §八 已知限制（不得据此判 FAIL）

1. **真实交易日 16:30 的实跑无法进行**（今天 2026-11-28 是周六，无法制造该时点）。交付已如实声明为**推断**，其证据为「日历解算 + 代码路径 + 离线端到端」三方。复核方应判断该三方证据是否充分，**不得**因「无 16:30 实跑」直接判 FAIL，但**可以**记为 CAVEAT。
2. **目标日回退兜底**（16:30 源端未出全 → 回退上一交易日）的实盘触发概率未测，属已知未验证项。
3. systemd 实机计时未验证（未安装，等 R11 通过后由 PM 统一 install）。

---

## §九 结论口径

| 结论 | 条件 |
|---|---|
| **PASS** | E1–E10 全过 + R1–R6 零触碰 + C1–C5 全过 |
| **PASS_WITH_CAVEAT** | 功能全过，但存在非阻断瑕疵（如 16:30 实跑未做，须列明） |
| **FAIL（打回）** | 任一红线触碰，或 F1/F2 实质未修，或数据被改动 |

---

## §十 边界

- 只读：不改源码、不写库、不装包、不启停服务、不 `git add/commit/push`；
- 可用 `/tmp` 造临时库/模拟日期/变异体，**不得污染** `data/`；
- 报告落 `流转/复核报告-DS-QA-134-独立复核-DS-DE-218-续令1-测试质量.md`。

---

*PM · 2026-11-28 18:33 · PM-694 · DS-QA-134 · R11 · 待复核*
