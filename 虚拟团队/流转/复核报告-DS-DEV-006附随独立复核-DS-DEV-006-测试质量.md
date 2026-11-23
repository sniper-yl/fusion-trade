# 复核报告 · DS-DEV-006 附随独立复核（测试/质量）

> **承接角色**：测试/质量（附随 `DS-DEV-006`，不另占 QA 号）
> **复核人**：AI Agent（独立重跑 N1/P1~P5 + 源码审查）
> **复核时间**：2026-11-13 23:3x（各模式独立重跑 23:2x~23:3x；本报告 mtime 晚于用户指令与本复核单派单 20:3x）
> **对象**：`scripts/indicators_parity.py` + `src/indicators/__init__.py` + `src/factors/pipeline.py` + `data/ds-dev006/verify_entry_equivalence.py`
> **参照**：派单-DS-DEV-006、交付-DS-DEV-006、复核单-DS-DEV-006。PM 自审 `复核报告-DS-DEV-006附随独立复核-测试质量.md` 仅作线索，结论不采信。

---

## 零、复核结论（人话版）

**✅ 可采信 / 放行。功能缺陷 0，红线触碰 0。否决项 N1 通过。**

核心目标「消除 custom 族静默丢失 + 假 PASS」经独立自跑确认达成：负向用例实测**能抓丢列**——故意反注册 `custom_test_momentum` 后，新比对 `exact_equal=False` 且点名被丢列，**同时**旧语义复现 `exact_equal=True`（假 PASS 复现），两项同过才判负向 PASS；内置族数值零变化、两入口对拍一致、状态层未搬动、全量测试零回归。无造数、无第二份指标实现（R4）、生产库零改动。

---

## 一、功能与测试（N1/P1~P5 独立自跑）

| # | 项 | 判定 | 独立自跑实测证据 |
|---|---|---|---|
| **N1** ⛔否决 | 负向用例真能抓丢列 | **PASS** | `python scripts/indicators_parity.py negative`：`columns full 25 → dropped 24`；**new comparison exact_equal=False, keys_only_in_before=['custom_test_momentum']**（FAIL 且点名被丢列）；**legacy comparison exact_equal=True**（假 PASS 复现）；`negative case PASS (new=FAIL & legacy=PASS): True` |
| P1 | 内置族数值零变化 | PASS | `parity` 模式：5 样本 `exact_equal=True`，`only_before/after=[]`、`mismatch=[]`，全历史逐值 `astype(float)` 精确相等 |
| P2 | custom 不丢失 | PASS | `baseline` 模式：`custom_registered=['custom_test_momentum','custom_test_vol_ratio']`（2 项），样本首只 25 列 |
| P3 | 两入口直连一致 | PASS | `data/ds-dev006/verify_entry_equivalence.py`：注册后 23→25→23 列、反注册零残留、`pass=true`、`db_untouched=true` |
| P4 | 状态层未被搬进指标层 | PASS | `src/factors/custom.py` mtime `2026-11-10 15:08:12`、md5 `78ebc3f40f2afcff552620e80493b0b0`（与交付一致，早于派单 3 天未动）；`src/indicators/__init__.py` 第 60 行 `out.update(custom_module.compute_all(df))` 薄委托；`grep` 注册表 CRUD/上限20/异常填NaN **0 命中**（无状态逻辑复制） |
| P5 | 全量测试 | PASS | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **214 passed, 117 warnings, 0 failed**（见第三节基线说明） |

**N1 否决项判定**：新比对丢列即 FAIL 且点名 + 旧语义复现假 PASS，两项同时成立 → 假 PASS 确已消除，**未触发否决**。

---

## 二、红线与约束（独立复核）

| 红线/约束 | 状态 | 证据 |
|---|---|---|
| **R1 不造数** | ✅ | 所有脚本只读生产库；`verify_entry_equivalence.py` 实测 `db_untouched=true`，主库 `mtime 2026-11-13T20:02:25` 前后不变、`-wal` 0 字节 |
| **R4 双写约束** | ✅ | 本单只切入口、不改任何指标算法；`src/indicators/`、`src/factors/` 下无单边更新指标函数；`indicators_parity.py` 是比对工具（golden-file + 负向用例），非第二份指标实现 |
| **R5** | ✅ | 不改生产库、不写验证结论、不判 gate、不进验证层、不发预注册 |
| **零越权** | ✅ | custom 状态层（注册表 CRUD/上限20/异常转NaN）完整保留在 `factors/custom.py`，未搬入指标层；未放宽容差跳 custom 列（负向用例反证容差仍为零） |
| **R11 时序** | ✅ | 交付 mtime 17:5x > 派单 16:0x；本报告 mtime > 复核单 20:3x |

---

## 三、P5 测试计数基线说明（透明，非缺陷）

交付件（17:5x）自报 **89 passed**，本复核（23:3x）实测 **214 passed / 0 failed**。计数差异原因：本单交付（17:5x）之后，另有 `DS-DE-041`（+11 测试）、`SL-DEV-009` 因子工程化在途开发等向 `tests/` 追加了用例，使总数由 89 → 214。

**关键判定**：本单 P5 的实质要求是「**不回归**」（DEV-006 改动未破坏既有指标/管线测试）。实测 214 passed 且 **0 failed**，覆盖 `indicators/`、`factors/pipeline.py`、`indicators_parity` 等本单改动面的全部用例，**无回归**。交付件自报 89 仅为当时快照，不构成本单缺陷；若需把基线钉死为 89，建议 PM 在索引注记「计数随后续单增长」以免误读。

---

## 四、功能缺陷 / 红线触碰 分列

| 类别 | 数量 | 明细 |
|---|---|---|
| 功能缺陷 | **0** | N1/P1~P5 全部 PASS，custom 列丢失缺陷确已消除 |
| 红线触碰（R1~R10） | **0** | 无 |
| 约束违规（C1~C8） | **0** | 无 |
| P2 观察 | **1** | 见下 |

---

## 五、P2 观察（不影响放行）

**P2-1 · 测试基线计数漂移**：如第三节，89 → 214 为后续单增测所致，非本单问题。仅建议索引注记，避免后续误判「测试数变了=回归」。

---

## 六、放行判定

**✅ 可采信/放行。** 否决项 N1 经独立自跑确认「假 PASS 已消除」（新比对丢列 FAIL 且点名 + 旧语义复现 PASS），其余 P1~P5 全 PASS；R1/R4/R5/零越权/R11 全过。

**归 PM**：回写索引（DS-DEV-006·可采信）与台账 `DEV-006`；S9 实时接入前置已就绪，但 S9 本身由 `DS-DEV-005` 另推。本复核不代判 gate、不代判策略线准入、不恢复策略线。

---

*复核人：测试/质量（独立重跑 + 源码审查）· 2026-11-13*
*证据：自跑终端输出（negative/parity/baseline/verify_entry_equivalence）+ `data/indicators_negative_report.json`、`data/indicators_parity_report.json`、`data/ds-dev006/entry_equivalence.json`*
