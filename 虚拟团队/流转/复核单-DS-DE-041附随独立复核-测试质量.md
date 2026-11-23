# 复核单 · DS-DE-041 附随独立复核（测试/质量）

> **承接角色**：测试/质量（附随 `DS-DE-041`，不另占 QA 号）
> **派单角色**：项目经理　|　**派单时间**：2026-11-13 21:2x
> **对象**：`交付-DS-DE-041-统一拒绝加载守门-数据工程.md`（20:1x，台账 `DE-048`）
> **性质**：附随独立复核，**不采信交付自述**，负向/正向测试须独立重跑。

---

## 〇、复核重点（不采信自述，须独立重跑）

本单是「统一拒绝加载守门」实现单，核心风险＝**「守门是否真的所有路径必经」「有无吞异常/静默降级残留」「回归是否真 100 passed」**。测试/质量须独立验证以下 7 项，其中 **G2、G5 为否决项**：

| # | 项 | 判定方法 | 否决项 |
|---|---|---|---|
| G1 | **负向 5 测必须全拒** | 独立重跑 `python scripts/de041_gate_evidence.py`，核 5 个负向场景（table_missing / wired:load_universe / wired:stage_market_cap / wired:collect_periods / wired:stage_snapshot）**全部 REJECT 且点名缺失 kind**，非 warning、非返回空值 | 否 |
| **G2** | **4 个在用路径 grep 验证必经守门** | `grep -rn "load_guard" src/data/universe_etl.py src/data/universe_store.py src/factors/cross_section.py`：确认 `stage_snapshot`/`stage_market_cap`/`collect_periods`/`load_universe` 四处确实插了 `require_reference_data`/`require_cached` 调用；且 `universe_store.load_universe` 用的是 `lite_read`（只读读取器，档位合理） | **是** |
| G3 | **正向全档位 PASS + 行为一致** | 独立重跑 `python -m src.data.load_guard --db data/fusiontrader.db --profile prod_all`（及 `prod_market_cap`/`prod_universe_snapshot`/`prod_cross_section`），退出码 0、6/6 表 PASS；核 `tests/test_ds_de041_load_guard.py::test_behavior_identical_before_after_wiring` 过 | 否 |
| G4 | **不静默降级 + 不吞异常** | 核交付件 §六移除的 `collect_periods` 原 `except → available=set()` 静默降级确已改 `try/finally`；重跑 `test_wired_load_universe_refuses_instead_of_empty_list`（缺表抛 `ReferenceDataMissing` 不退 `[]`）+ `test_missing_db_file_fails_loudly`（库不存在直接 `OperationalError`） | 否 |
| **G5** | **全量回归 100 passed + 13 fail 归因正确** | 独立重跑 `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`，并单独复跑 `pytest tests -q --ignore=tests/test_factors_preprocess.py --ignore=tests/test_factors_registry.py --ignore=tests/test_factors_testing.py` 确认 **100 passed**；核 13 个失败**全部**落在 SL-DEV-009 三个在途文件（`test_factors_preprocess/registry/testing`）、这三个文件 `grep load_guard` 均 0 命中（与本单无关） | **是** |
| G6 | **零写库** | 核生产库 `data/fusiontrader.db` md5 仍 `72a61371…db61`（与 DE-040 锚点逐字节相同）；`data/de041/gate_evidence.json` + `data/de041/guard/guard_log.jsonl`（6 行留痕含 caller/impacts）存在 | 否 |
| G7 | **未接入清单完整** | 核交付件 §五「未接入」表：生产者路径（`stage_*`/`run_pipeline` 灌后复校）、`pipeline.py::run`/`selection`/`backtest`、`scripts/` 30+ 一次性脚本均有原因与计划，**非「只接 4 个就当完成」**（派单禁止②） | 否 |

---

## 一、红线/约束逐条（不触碰）

- **R1 不造数**：守门不改数据内容/口径，只拦截加载；核无「为了跑通而放宽判据」的改动。
- **禁止⑤ 守门自身不静默**：守门异常须显式失败，核 `G4` 无 `try/except` 吞掉 `ReferenceDataMissing`。
- **两档位非后门**：`prod_*`（含历史起点 + registry 覆盖校验）与 `lite_read`（仅结构校验，只读读取器/测试夹具用）档位区分须复核认可——核 `lite_read` 未被用于生产写入路径。
- **C7 批次标签**：守门留痕 `guard_log.jsonl` 含 `checked_at`/`caller`/`impacts`。

---

## 二、报告要求

- 独立重跑 G1/G3/G5（贴命令 + 关键输出，不引用交付截图）。
- 分列：功能缺陷数 / 红线触碰数 / P2 观察数。
- 报告落 `复核报告-DS-DE-041附随独立复核-测试质量.md`，**mtime 须晚于本复核单派单时间（21:2x）**。
- **禁止**：写生产库、改 `src/`、改交付原文、代判 gate。
- 若 G2 发现某在用路径未经守门、或 G5 发现 13 个失败有任一不在 SL-DEV-009 三个在途文件内，**直接否决**，不采信交付自述。

---

## 三、边界（R11）

本单不判 gate、不进验证层、不恢复策略线、不接北交所（P1-3）。DE-041「待办」3 项（生产者灌后复校 / scripts 批量接入 / 阶段 0 checklist 是否回写规范）归 PM 后续决策，非本复核范围。
