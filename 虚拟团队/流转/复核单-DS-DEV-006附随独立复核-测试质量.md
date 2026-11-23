# 复核单 · DS-DEV-006 附随独立复核（测试/质量）

> **承接角色**：测试/质量（附随 `DS-DEV-006`，不另占 QA 号）
> **派单角色**：项目经理　|　**派单时间**：2026-11-13 20:3x
> **对象**：`交付-DS-DEV-006-custom因子并入统一入口-开发.md`（17:57，初版 17:14 + 补强 17:5x）
> **性质**：附随独立复核，**不采信交付自述**，可重跑 `parity` 与 `negative` 模式实测。

---

## 〇、复核重点（不采信自述，须自行实测）

本单是**实现单（P0，S9 前必须切）**，核心交付是消除「custom 族静默丢失 + 假 PASS」。测试/质量须独立验证以下 6 项，其中 **N1 为否决项**（假 PASS 未真正消除即否决）：

| # | 项 | 判定方法 | 否决项 |
|---|---|---|---|
| N1 | **负向用例真能抓丢列** | 重跑 `python scripts/indicators_parity.py negative`，确认：新比对 `exact_equal=False` 且点名被丢列 `custom_test_momentum`；旧语义复现 `exact_equal=True`（假 PASS）；`verdict.pass=true`。**必须自跑不得引用交付截图** | **是** |
| P1 | **内置族数值零变化** | 重跑 `python scripts/indicators_parity.py parity`，5 样本全历史逐值 `astype(float)` 精确相等、`mismatched_keys` 为空 | 否 |
| P2 | **custom 不丢失** | 重跑 `baseline` 模式，确认每样本 25 列（23 内置 + 2 custom）、`custom_registered` 含 2 项 | 否 |
| P3 | **两入口直连一致** | 重跑 `data/ds-dev006/verify_entry_equivalence.py`，确认 23→25→23 列、反注册零残留、`pass=true` | 否 |
| P4 | **状态层未被搬进指标层** | 核 `src/factors/custom.py` mtime（应 11-10 15:08，早于派单 3 天、未被触碰）+ `src/indicators/__init__.py` 只有一行 `out.update(custom_module.compute_all(df))` 薄委托，无注册表 CRUD/上限 20/异常填 NaN 逻辑复制 | 否 |
| P5 | **全量测试** | 重跑 `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`，确认 89 passed 不回归 | 否 |

---

## 一、红线/约束逐条（不触碰）

- **R1 不造数**：脚本全部只读生产库 `mode=ro`，不写业务表。核交付时点（17:5x）`data/fusiontrader.db` mtime/字节未变（证据 `entry_equivalence.json` 的 `db_untouched=true`）。
- **R4 双写约束**：本单**只切入口、不改任何指标算法**；核 `src/indicators/`、`src/factors/` 下无单边更新指标函数。
- **R5**：不改生产库、不写验证结论、不判 gate、不进验证层、不发预注册。
- **零越权**：核未把 custom 状态层（注册表 CRUD、上限 20、异常转 NaN）搬进指标层；未放宽容差跳 custom 列（负向用例反证容差仍为零）。

---

## 二、已知无关改动（非本单缺陷，须区分归因）

**`data/fusiontrader.db` 当前 mtime 已变为 20:02:25、字节 3,675,119,616**——这是 `DS-DEV-006` 交付（17:57）**之后**被其他单（`SL-036` Phase 1 建表/灌库）写库所致，**不影响 DEV-006 本身交付时点的零写库声明**（证据文件 `entry_equivalence.json` 记录的是 17:55 时点 `db_untouched=true`）。复核时须**以 17:5x 证据文件为时点基准**，不用当前库 mtime 反推本单写库。

**`src/factors/pipeline.py`（17:12）/ `src/indicators/__init__.py`（17:11）的 mtime 早于交付件初版（17:14）**：属 DEV-006 自身工作（切入口），时序成立（改动 < 交付 < 复核），非跨单污染。

---

## 三、报告要求

- 独立重跑 N1/P1~P5，逐条给 PASS/FAIL + 实测证据（命令 + 关键输出，不引用交付截图）。
- 分列：功能缺陷数 / 红线触碰数 / P2 观察数。
- 报告落 `复核报告-DS-DEV-006附随独立复核-测试质量.md`，**mtime 须晚于本复核单派单时间（20:3x）**。
- **禁止**：写生产库、改 `src/`、改交付原文、代判 gate、代判策略线准入。
- 若 N1 复现不了「新比对 FAIL + 旧语义假 PASS」两项同时成立，**直接否决**，不采信交付自述的 A/B 对照。

---

## 四、边界（R11）

本单不判 gate、不进验证层、不恢复策略线、不接北交所（P1-3）、不写「双源交叉验证通过」（单源≠已验证，`PM-088`）。策略线准入签字仍延后。
