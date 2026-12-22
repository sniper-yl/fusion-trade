---
task_id: DS-DEV-353
stage: dev
role: dev
status: done
line: DS
index_row: 682
delivered_at: 2026-12-22
r11_prefetch: DS-QA-334
baseline: d5864b1
head_at_delivery: ed5acf8
---

# DONE：DS-DEV-353 · 因子准入账务口径根治（O-1 + O-2）

## 交付三件套（同批已导出，PM 可读）

| 件 | 落点 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.md` |
| patch | `虚拟团队/流转/patch-DS-DEV-353-因子准入账务口径O1O2-is_latest与admitted判据-开发.patch`（md5 `b73d0214cf07b6c5e86103c1d1ba4953`，已逐段核验与工作区 `git diff` 10/10 等价） |
| 本回执 | `orchestrator/v1/sessions/dev/DONE_DS-DEV-353.md` |

> 回执落点按派单 §十④ **R7 更正注记（PM-1518）**投 `sessions/dev/`（非 `state/receipts/`——后者为 `v1bridge.collect` 收取后的归档目录，投那里 `locate` 不可见）。

## 现场处置说明

接手时工作区已有本单 8 文件未提交改动 + 2 新增文件（即 §十-4 所述 13:20–13:29 那批）。已核验归属＝本单实现（diff 内嵌 `DS-DEV-353` 标记、文件集合全落 O-1/O-2 范畴、零越界件），据此补齐交付件并完成 R11 前置实证，未重复造轮子。

## 结果摘要

- **本单单测**：`tests/test_ds_dev_353_admission_caliber.py` → **13 passed**（A1–A7 + R1–R6 逐条对应）
- **全量回归**：基线 27 failed / 558 passed / 11 errors → 现 **23 failed / 586 passed / 0 errors**；规范化集合差 **新增失败 = 0**，且顺带修复 4 条基线失败
- **零写库**：主库 mtime 停在 `14:03:29`（早于开工），全程只读 URI + `tmp_path`；分钟库未触碰
- **文档自检**：`doc_maintenance_check.py` rc=0（1 项常态 WARN：审计证据待 PM 入库）

## 待 R11（DS-QA-334）裁定的 4 点

1. **O-1② 接入范围**：`validation_reader` 已提供单一入口，但既有消费方（`engine.load_icir_from_validation` / `pipeline`）尚未切换——A3 判据字面满足，§一-甲②「统一」语义未落地，建议另单接入。
2. **C5 过期断言**：`test_window_end_caliber.py::test_C5` 前提（prod 仅 12 行 window_end）已被 607 行回填取代；实现行为符合 AR-068，错在测试假设。本单未改该断言。
3. **registry admitted 语义**：实库 `custom_factor_registry` 无 `admitted` 列，实现按「登记一行即准入」；若架构需显式布尔列则属表结构变更（会与 A1 冲突）。
4. **派单 F1 列数口径**：派单写 30 列，实测 **29 列**（A1 仍通过，因两侧集合相等）。

## 边界声明

未写 `复核报告-*` / `粗评-*`；未改索引状态列、未改台账；未 apply patch；未判 gate、未消耗 R3；未碰 `agents.yaml` / orchestrator 逻辑 / `SL-*` / `scripts/slde127_schema_backfill.py`。状态推进与结案由 PM 执行（结案号 ≥PM-1519）。
