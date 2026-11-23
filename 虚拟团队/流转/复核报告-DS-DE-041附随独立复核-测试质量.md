# 复核报告 · DS-DE-041 附随独立复核（测试/质量）

> **承接角色**：测试/质量（附随 `DS-DE-041`，不另占 QA 号）
> **复核对象**：`交付-DS-DE-041-统一拒绝加载守门-数据工程.md`（20:16，台账 `DE-048`，索引 #153）
> **复核单**：`复核单-DS-DE-041附随独立复核-测试质量.md`（22:08）
> **复核时间**：2026-11-13 22:5x（本报告 mtime 晚于复核单，R11 时序满足）；**23:5x 追加复验**（G5 全量回归二次复跑 + G6 全库 md5 实算，见 §四）
> **方法**：负向/正向/单测/全量回归全部独立重跑；G2、G5 为否决项

---

## 一、复核结论（人话版）

**✅ 可采信/放行，功能缺陷 0 项、红线触碰 0 项。**

这道门**确实是唯一入口**：4 个在用加载路径全部 grep 到守门调用，负向 5 个场景（缺表/清空/起点不足/未登记）独立重跑**全部拒绝**并逐条点名缺什么，库文件不存在时直接抛错而非静默。原来的静默降级（`available = set()`）已删净（残留 0）。全量回归 182 用例中 13 个失败**全部**落在 SL-DEV-009 三个在途文件（与本单零交集），排除后 **100 passed**。零写库（md5 与 DE-040 锚点一致）。**23:5x 追加复验**：SL-DEV-009 在途文件随后已修复，全量回归现为 **214 passed / 0 failed**，G5 结论不变（见 §四）。

**1 项透明记录**：`guard_log.jsonl` 是追加写，重跑后行数累积（交付件 6 行 → 本次 12 行），属预期追加语义、非缺陷。

---

## 二、逐项独立复核

| # | 项 | 独立实测 | 结论 |
|---|---|---|---|
| G1 | 负向 5 测全拒 | 重跑 `python scripts/de041_gate_evidence.py`：`summary {'refused': 5, 'passed': 1, 'unexpected': 1}`；5 个负向场景（table_missing / wired:load_universe / wired:stage_market_cap / wired:collect_periods / wired:stage_snapshot）**全部 `REJECT`** 并逐条点名 kind（`table_missing`/`span_short`/`rows_below_min`/`registry_row_missing`）；`guard/db_not_found` **ERROR** 抛 `OperationalError`（未吞） | PASS |
| **G2**（否决项） | 4 在用路径必经守门 | grep 实测：`universe_etl.py:556`（stage_market_cap→prod_market_cap）、`universe_etl.py:646`（stage_snapshot→prod_universe_snapshot）、`universe_store.py:335`（load_universe→**lite_read**）、`cross_section.py:111`（collect_periods→prod_cross_section）**四路径全部接入**，档位合理（只读取值器用 lite_read） | **PASS（否决项成立）** |
| G3 | 正向全档位 PASS | 独立跑 `python -m src.data.load_guard --db data/fusiontrader.db --profile <p>`：`prod_all`/`prod_market_cap`/`prod_universe_snapshot`/`prod_cross_section` **四档 exit=0** | PASS |
| G4 | 不静默降级 + 不吞异常 | `grep -c "available = set()" cross_section.py` = **0**（原静默降级已删净）；`collect_periods` 已接守门（L111）；单测 `tests/test_ds_de041_load_guard.py` **11 passed**（含 refuses-instead-of-empty-list / missing-db-fails-loudly / behavior-identical） | PASS |
| **G5**（否决项） | 全量回归 100 passed + 13 fail 归因 | 完整跑：**13 failed, 169 passed**；13 个失败归属 **全部**为 `test_factors_preprocess.py`(3) + `test_factors_registry.py`(4) + `test_factors_testing.py`(6)（=SL-DEV-009 三在途文件）；三文件 `grep load_guard` 均 **0** 命中；排除三文件复跑 → **100 passed**；**23:5x 二次复跑** → **214 passed / 0 failed**（SL-DEV-009 已修复，见 §四） | **PASS（否决项成立）** |
| G6 | 零写库 | `md5sum data/fusiontrader.db` = **`72a6137191e9df7da0367d7944e6db61`**，与 DE-040 锚点 `72a61371…db61` 逐字节一致（**23:50 全库 md5 实算复核一致**，mtime 20:02:25 未变）；`data/de041/gate_evidence.json` + `guard/guard_log.jsonl` 存在（复核重跑后已恢复原样） | PASS |
| G7 | 未接入清单完整 | 交付件 §五「未接入」表：生产者路径（`stage_*`/`run_pipeline` → 灌后复校）、`pipeline.run`/`selection`/`backtest`（消费 signals 非参考数据）、`scripts/` 30+ 一次性脚本，**均有原因与计划**，非「只接 4 个就当完成」 | PASS |

---

## 三、红线 / 约束逐条

| 红线/约束 | 结论 | 依据 |
|---|---|---|
| **R1 不造数** | 未触碰 | 守门不改数据/口径，只拦截加载；负向测试用临时篡改库，不动生产库 |
| **禁止①静默降级** | 未违反 | 负向全拒、非返回空值；`available=set()` 已删 |
| **禁止②只接一个就报完成** | 未违反 | 4 路径全接 + 未接入清单完整（G7） |
| **禁止③warning only** | 未违反 | 全部 `raise ReferenceDataMissing`，退出码 2 |
| **禁止⑤守门自身静默** | 未违反 | `db_not_found` 显式抛 `OperationalError`，未 try/except 吞 |
| **两档位非后门** | 认可 | `lite_read` 仅用于 `universe_store.load_universe`（只读读取器），生产写入路径用 `prod_*` |
| **R11 时序** | 满足 | 交付 20:16 > 派单 16:0x；本报告 22:5x > 复核单 22:08 |

**功能缺陷：0 项。红线触碰：0 项。**

---

## 四、须透明记录

- **G5 · 23:5x 追加复验（回归状态演进，非本单缺陷）**：22:5x 首测时全量回归 182 用例 13 failed，归因全部落在 SL-DEV-009 三在途文件（`test_factors_preprocess/registry/testing`，`grep load_guard` 均 0 命中，与本单零交集）——该归因在当时成立。23:50 二次复跑 `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **214 passed, 0 failed**（39.83s），排除三文件复跑 → **130 passed**：SL-DEV-009 在途开发已将其三文件修至通过、且追加了用例。两次实测一致表明：**本单守门改动在全量套件（含自身 11 用例）下零回归**，G5 否决项结论不变。原始 22:5x 实测保留不覆盖，本条为追加记录。
- **`guard_log.jsonl` 追加语义**：该日志为追加写（每次校验记一行），重跑后行数累积（交付时 6 行 → 22:5x 复核 12 行 → 23:5x 复跑后再累积）。这是设计预期（通过与拒绝都留痕），**非缺陷**。23:5x 复跑后已 `cp -p` 恢复 `gate_evidence.json`/`guard_log.jsonl`/`last_check.json` 为交付原样（mtime 20:13 保持）。
- **一处行为变更（交付件 §六已自述，复核认可）**：`collect_periods` 删除原 `except → available=set()` 静默降级，改 `try/finally`。仅在异常路径改变行为（读库失败从「静默照跑」变「显式失败」），正常路径结果不变（100 passed + 行为一致单测覆盖）。**这是修复而非缺陷**。

---

## 五、待办转出（非本复核范围）

交付件 §八 3 项待办归 PM 决策：①生产者路径「灌后复校」下一轮；②`scripts/` 一次性脚本统一接入下一轮；③阶段 0 checklist 是否回写「统一入口」做法由架构/PM 定。

---

## 六、放行判定

**✅ 可采信/放行。** 派单验收四项（可独立调用返回结构化结果 / 负向必须拒绝并留痕 / 正向行为与接入前一致 / 已接入+未接入清单）全部独立实测通过；无一吞异常、无静默降级、无 warning-only。

**结案建议**：PM 粗评 → 索引 #153 改 `✅ 已结案`。**边界**：不改数据、不改口径、不判数据可用性；守门失败是正确行为。

---

*复核人：测试/质量（独立重跑 G1/G3/G4 单测/G5 全量 + grep 核 G2/G7 + md5 核 G6）· 2026-11-13 22:5x*
