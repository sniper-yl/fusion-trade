# 交付 · DS-DE-129 · 调度器 S5 自检 + conflicts 落盘（承接 AR-054 Q3+Q4）· 数据工程

> **署名**：数据工程 **真独立会话**（非 PM / 架构 / 测试自兼、非子代理）
> **任务性质**：实施单（承接架构裁定 DS-AR-054 Q3+Q4，改调度脚本 + 造端到端验证，**不写业务库**）
> **承接角色**：数据工程
> **派单回合**：PM-431（台账）
> **交付时点**：2026-11-22 09:1x
> **台账**：数据工程段自取 **DE-155**（落盘前 `grep -c '^## 回合 DE-155'`=0 自检未撞号；**注**：派单 §四 写「前最大 DE-148 → 149」系派单时点口径——DE-149~154 已被 SL-DE-119/SL-DE-118 R7/DS-DE-125/DS-DE-126/DS-DE-127/DS-DE-128 占用，按"只增不复用"顺延至 DE-155，与 DS-DE-128（DE-154）协调取号）
> **取证/留痕目录**：`data/dsde129/`

---

## 〇、一句话说清做了什么

按 AR-054 Q3 在调度器 `scripts/dsde118_disclosure_scheduler.py` 新增 **S5 自检门**（`actual_disclosure_date` 非空率 ≥95%、本批更新行 `WHERE change_count>0`、准入硬门——不满足即不启用调度），纳入 S1~S5 全绿才放行的判定；按 Q4 把两源冲突落盘**独立 JSON**（统一至裁定路径 `data/slde090r/conflicts/conflicts_YYYYMMDD_HHMMSS.json`，每条 8 字段含 `run_id`/`ts`，run log 留 `conflicts_count`+`conflicts_file` 引用）。**造一个 conflicts>0 场景在隔离表副本上跑通端到端**（生产库零写入），验证落盘文件可读/可追溯/与 run log 引用一致。**S5 单测 7/7 PASS、Q4 端到端 PASS。**

---

## 一、块 A（Q3）：新增 S5 自检门

**代码差异**（`selfcheck_s4` 之后新增 `selfcheck_s5`）：

```python
# ========== S5 自检门（DS-DE-129/DE-155 · AR-054 Q3 新增）==========
def selfcheck_s5(conn, threshold: float = 0.95):
    """本批更新行（change_count>0）actual_disclosure_date 非空率 ≥ threshold。
    历史 NULL 不在作用域（不计入分母），不稀释本批。actual NULL/NaN/空串 均计空。"""
    total   = ... COUNT(*) WHERE change_count > 0
    nonnull = ... COUNT(*) WHERE change_count>0 AND actual IS NOT NULL AND TRIM<>''
    rate    = nonnull/total if total else 1.0   # 本批 0 行 → 真空通过（如实标注 batch_updated_rows=0）
    failed  = [ {code, report_period} ... WHERE change_count>0 AND actual 空 ]
    return {"S5": {"batch_updated_rows","actual_nonnull","actual_nonnull_rate","threshold","failed_count"},
            "pass": rate >= threshold, "failed_codes": failed}
```

- **口径（AR-054 Q3 裁定参数逐字落地）**：检查列 `actual_disclosure_date`；阈值 ≥95%；作用域＝本批更新行（`WHERE change_count>0`，历史 NULL 不入分母、不稀释）；NULL/NaN/空串均计空；不满足 → `pass=False`、记 `failed_codes` 清单；**门性质＝准入硬门**。
- **主流程纳入**：`main()` `[6/6]` 在 S4 后调 `s5 = selfcheck_s5(pc)`，打印 S5 结果；`all_pass = S1 and S2 and S3 and S4 and S5`——**S5 不达标即 `status=selfcheck_fail`、不启用调度**。S5 失败标的清单前 10 条打印。
- **口径同步（不改 裁定-DS-AR-051 原文）**：脚本注释补「S1~S5 自检门」描述（AR-054 Q3「同步改 AR-051 §四条款 7」目标表述，写入脚本注释，架构裁定原文未动）；run log 增 `S5`/`S5_detail`/`S5_failed_count` 键。

### S5 单测（`data/dsde129/test_selfcheck_s5.py`，7/7 PASS，EXIT=0）

| 用例 | 覆盖 | 结果 |
|---|---|---|
| T1 | 本批全非空 → PASS、failed=0 | ✅ |
| T2 | 含 >5% 空 → FAIL + 列出失败标的 | ✅ |
| T3 | 历史 NULL（cc=0）不入分母、不稀释本批 | ✅ |
| T4 | 本批 0 行 → 真空通过（rate=1.0、batch=0） | ✅ |
| T5a/T5b | 阈值边界：恰 95%→PASS、90%→FAIL | ✅ |

复跑：`"C:/.../pythoncore-3.14-64/python.exe" data/dsde129/test_selfcheck_s5.py` → `PASS=7 FAIL=0 ALL PASS EXIT=0`（结果 `test_selfcheck_s5_result.json`）。

---

## 二、块 B（Q4）：conflicts 落盘独立 JSON + 端到端验证

### 2.1 代码差异

- **路径统一（裁定口径）**：新增模块常量 `CONFLICTS = data/slde090r/conflicts/`；`main()` 原落盘 `EVID/conflicts`（=`data/dsde118/conflicts/`）改为 `write_conflicts(...)` → `CONFLICTS`。**路径矛盾处置**：派单 §一 记录「裁定写 `data/slde090r/conflicts/`、实落代码可能用 `data/dsde118/conflicts/`」——本单**按裁定路径 `data/slde090r/conflicts/` 为口径标准实现**（旧 `EVID/conflicts` 分支删除，统一收敛到裁定路径）。
- **新增 `write_conflicts(conflicts, run_id, as_of, ts)`**：落盘 `conflicts_<ts>.json`，每条字段＝`code/report_period/old_actual/new_actual/source/reason/ts/run_id`（`ts`＝ISO 秒级东八区，落盘时注入）；run log 仅留 `conflicts_count`+`conflicts_file` 引用，详情全在独立文件。
- **`do_upsert` 冲突记录补 `run_id` 字段**：原 6 字段 → 7 字段（+`run_id`，由 `main` 传入调度 run log id）；`old_actual != actual`（含一方 NULL）触发逻辑不变。

### 2.2 端到端验证（造 conflicts>0，生产库零写入）

`data/dsde129/e2e_conflicts_verify.py`（**PASS · EXIT=0 · 3.69s**，留痕 `full_run_receipt.json`）：
- 生产库 `stock_disclosure_schedule`（241,314 行）`mode=ro` 单表副本 → 隔离库；seed 行 `sh.600519/20260630 old_actual=2026-08-15`。
- 造一条 `source_tag=cninfo、actual=2026-09-30`（≠旧值）记录喂 `do_upsert` → **产出 1 条冲突**（`ins=0 upd=1 conf=1`）。
- `write_conflicts` 落盘 `data/slde090r/conflicts/conflicts_20261122_090402.json`（1 条、8 字段全、`ts=2026-11-22T09:04:02+08:00`）。
- **读回一致**：run log `conflicts_file=conflicts_20261122_090402.json` == 落盘文件名、`conflicts_count=1` == 读回条数 → PASS。
- **生产库零写入**：`data/fusiontrader.db` mtime=00:24:40 全程未变（本单只写 `data/slde090r/conflicts/` 验证样本与脚本）。

---

## 三、脚本 md5 前后 + 硬边界

| 版本 | md5 |
|---|---|
| 改前（DS-DE-126 留痕基线） | `827ad857a16ea94281a3475500fcbfb3` |
| 改后 | `fc2b4c5fe1f310075075b1f34c5d9341`（`py_compile` 通过） |

**硬边界遵守**：
- **零写业务库**：仅改 `scripts/dsde118_disclosure_scheduler.py` + 新增验证文件；业务库全程 `mode=ro`（生产库 mtime=00:24:40 未变）。
- **R7 只增不改**：脚本**新增** S5/conflicts 代码、`do_upsert` 仅给冲突记录追加 `run_id` 字段（原 6 字段逻辑不动）、原 `selfcheck_s1~s4`/`do_upsert` 判定逻辑未删改；裁定 `DS-AR-054`/`DS-AR-051` 原文未动（仅脚本注释同步口径表述）。
- **不改调度阈值 0.001/分母/双条件过滤**（那是 DS-DE-124/127 事）、不改抽查源四常量/PM-088/计划任务、不改 `de038_parity_check.py`（DS-DE-127 事）、不改 `data/底座-数据资产台账.json`（DS-DE-128 事）。
- **不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表**（DE 段自取 DE-155）。
- **Q5 11-23 首跑放行前置**：触发式任务、11-23 首跑后再做，本单不预造、不提前执行。

本单 ≠ 11-23 首跑放行 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission；admission 复签权归守门人，本单不代签。

---

## 四、交付物与落点

1. `scripts/dsde118_disclosure_scheduler.py`：新增 `selfcheck_s5` + `write_conflicts`、`do_upsert` 补 `run_id`、`CONFLICTS` 常量（裁定路径）、main 纳入 S5 硬门 + conflicts 引用（md5 `827ad857…→fc2b4c5f…`）。
2. `data/dsde129/`：`test_selfcheck_s5.py`（7/7）+ `test_selfcheck_s5_result.json`、`e2e_conflicts_verify.py`、`full_run_receipt.json`、`conflict_sample_e2e.json`、`run_log_fragment.json`。
3. `data/slde090r/conflicts/conflicts_20261122_090402.json`：Q4 裁定路径端到端验证样本（1 条、8 字段）。
4. 本交付件；台账 DE-155 自取，不改索引主表。

---

## 五、依据清单

- 派单 `派单-DS-DE-129-调度器S5自检与conflicts落盘-AR054-Q3Q4-数据工程.md`（块 A/块 B/块 C/硬边界）
- 裁定 `裁定-DS-AR-054` §二 Q3（S5 参数表：门编号/检查列/阈值≥95%/作用域本批更新行/门性质准入硬门）+ §二 Q4（落盘口径表：路径/命名/字段/触发条件/与 run log 关系）
- `scripts/dsde118_disclosure_scheduler.py`（改前 md5 `827ad857…`，`selfcheck_s1`/`do_upsert`/`main`）
- 生产库 `stock_disclosure_schedule`（241,314 行、1 行 cc>0）`mode=ro`
- 台账 AR-056、PM-431；`01-红线与约束.md` R7/R11

---

*数据工程真独立会话 · 2026-11-22 09:1x · DS-DE-129 / DE-155 · 调度器 S5 自检门 + conflicts 裁定路径落盘 · 生产库零写入 · S5 单测 7/7 + Q4 端到端 PASS*
