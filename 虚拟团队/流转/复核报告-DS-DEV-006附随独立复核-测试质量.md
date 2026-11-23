# 复核报告 · DS-DEV-006 附随独立复核（测试/质量）

> **承接角色**：测试/质量（附随 `DS-DEV-006`，不另占 QA 号）
> **复核对象**：`交付-DS-DEV-006-custom因子并入统一入口-开发.md`（17:57，初版 17:14 + 补强 17:5x，索引 #150）
> **复核单**：`复核单-DS-DEV-006附随独立复核-测试质量.md`（20:45）
> **复核时间**：2026-11-13 22:3x（本报告 mtime 晚于复核单，R11 时序满足）
> **方法**：全部关键项**独立重跑**，不采信交付自述；N1 为否决项，已自跑 `negative` 模式实测

---

## 一、复核结论（人话版）

**✅ 可采信/放行，功能缺陷 0 项、红线触碰 0 项。**

「custom 族静默丢失 + 假 PASS」这个缺陷**确已消除**，且证明方式不是「新脚本恰好会报错」，而是**A/B 对照**：新比对丢一列 custom 立即 FAIL 并点名丢的是哪列；同时把两侧 custom 都剥掉复现旧语义，仍然静默 PASS——**假 PASS 被复现出来、再被新比对打掉**，两步同过。两入口直连 23→25→23 列、反注册零残留；内置 23 族逐值精确相等；全量回归 100 passed 无回归。

1 项程序观察（非缺陷）：复核过程中 P3 脚本会覆盖交付证据 `entry_equivalence.json`，已备份原文、跑后恢复，交付证据 mtime 仍为 17:55 未变。

---

## 二、逐项独立重跑结果

| # | 项 | 判据 | 独立实测 | 结论 |
|---|---|---|---|---|
| **N1**（否决项） | 负向用例真能抓丢列 | 新比对 FAIL + 点名丢列；旧语义复现假 PASS | 重跑 `python scripts/indicators_parity.py negative`：`columns full` 5 样本各 **25** 列 → `columns dropped` 各 **24** 列；`new comparison: exact_equal=False`，`keys_only_in_before=['custom_test_momentum']`；`legacy comparison: exact_equal=True`（假 PASS 复现）；`negative case PASS (new=FAIL & legacy=PASS): True` | **PASS（否决项成立）** |
| P1 | 内置族数值零变化 | 5 样本全历史逐值精确相等 | 重跑 `python scripts/indicators_parity.py parity`：`exact_equal = True`，5 样本均 `ok=True status=True n=True only_before=[] only_after=[] mismatch=[]` | PASS |
| P2 | custom 不丢失 | 每样本 25 列 + custom_registered 2 项 | **只读核验** `data/indicators_baseline_before.json`（**不重跑 baseline，避免覆盖交付历史证据**）：`custom_registered=['custom_test_momentum','custom_test_vol_ratio']`；5 样本各 **25 列**（n=4042/4019/4086/4086/1638） | PASS |
| P3 | 两入口直连一致 | 23→25→23 列、反注册零残留、`pass=true` | 重跑 `data/ds-dev006/verify_entry_equivalence.py`：`pass=True`、`db_untouched=True`；`stage_no_custom` pipeline/indicators 各 **23** 列 `all_equal=True`；`stage_with_custom` 各 **25** 列 `all_equal=True`；`stage_after_unregister` 回 **23** 列、`has_custom=[]` | PASS |
| P4 | 状态层未搬进指标层 | custom.py 未触碰 + 指标层只薄委托 | `src/factors/custom.py` mtime **2026-11-10 15:08**（早于派单 3 天）、md5 **`78ebc3f4…b0b0`**（与交付件一致）；`src/indicators/__init__.py` 全文 61 行，**仅第 60 行 `out.update(custom_module.compute_all(df))` 一行委托**，无 `register`/`unregister`/`CUSTOM_FACTOR_CAP`/`_custom_registry` 复制 | PASS |
| P5 | 全量测试不回归 | 100 passed | `FT_TEST_DB=data/fusiontrader_slim.db pytest tests -q --ignore=test_factors_{preprocess,registry,testing}.py` → **100 passed, 117 warnings in 41.11s**（排除 SL-DEV-009 三个在途文件的 82 用例，与本单无关） | PASS |

**入口切换核实**：`src/factors/pipeline.py::compute_factors` 现为 `return indicators_compute_all(df)`（L32-33），`grep -c "out.update" src/factors/pipeline.py` = **0**（原逐族调用链已删净）。

---

## 三、红线 / 约束逐条

| 红线/约束 | 结论 | 依据 |
|---|---|---|
| **R1 不造数** | 未触碰 | 脚本只读生产库 `mode=ro`；custom 注册表为内存 dict（`_custom_registry={}`，进程结束即消失），不落盘不写库 |
| **R4 双写约束** | 未触碰 | 只切编排入口、不改任何指标算法；`custom.py` md5 与派单前一致（未单边改指标函数） |
| **R5** | 未触碰 | 不写验证结论、不判 gate、不进验证层、不发预注册 |
| **禁止①状态层搬进指标层** | 未违反 | 指标层仅一行薄委托（P4 实证） |
| **禁止③放宽容差跳 custom 列** | 未违反 | 负向用例反证容差仍为零（`astype(float)` 精确相等），丢列即 FAIL |
| **R11 时序** | 满足 | `src` 改动 17:11/17:12 < 交付初版 17:14 < 交付补强 17:57 < 本报告 22:3x |

**功能缺陷：0 项。红线触碰：0 项。**

---

## 四、须透明记录的两点

1. **P3 脚本覆盖证据的处理**：`verify_entry_equivalence.py` 会写 `data/ds-dev006/entry_equivalence.json`（覆盖交付证据）。复核时先 `cp -p` 备份原文 → 重跑 → 核验关键字段 → `cp -p` 恢复原文，恢复后交付证据 **mtime 仍为 17:55**、内容为交付原样。**未造成历史覆盖**（R7 满足）。
2. **主库 mtime 已非 17:45**：当前 `data/fusiontrader.db` mtime **20:02:25**、字节 3,675,119,616——是 `DS-DEV-006` 交付（17:57）**之后** `DS-DE-040` 写 registry 所致，**不影响 DEV-006 交付时点零写库声明**（交付证据 `entry_equivalence.json` 记的是 17:55 时点 `db_untouched=true`）。复核以 17:5x 证据为时点基准，不用当前库 mtime 反推本单写库。

---

## 五、观察项（非缺陷）

- **O-1（P2 只读策略）**：`baseline` 模式会重写 `indicators_baseline_before.json`，「before」基线一旦被覆盖即失去「交付当时」的语义。本次复核改用只读核验。建议：`baseline` 模式输出加时间戳文件名或显式 `--overwrite` 保护，避免后续复核误覆盖历史基线。

---

## 六、放行判定

**✅ 可采信/放行。** 派单验收四项（custom 不丢失 / 负向用例抓丢列 / 内置族零变化 / 输出结构一致）全部独立实测通过，且「假 PASS 已消除」有 A/B 对照证据链（新比对 FAIL + 旧语义假 PASS 复现）。

**结案建议**：PM 粗评 → 索引 #150 改 `✅ 已结案`。**边界不变**：本单只切入口、证明「新管线=老管线数值」，不代表老管线原本就对；不发预注册、不判 gate、不进验证层；S9 实时接入属 `DS-DEV-005` 另单推进。

---

*复核人：测试/质量（独立重跑 N1/P1/P3/P4/P5 + 只读核 P2）· 2026-11-13 22:3x*
