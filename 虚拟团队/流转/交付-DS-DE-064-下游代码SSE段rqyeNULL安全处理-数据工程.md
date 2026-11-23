# 交付 · DS-DE-064 下游代码 SSE 段 rqye NULL 安全处理（数据工程）

> **产出会话**：数据工程
> **产出时间**：2026-11-15 18:2x
> **任务单**：DS-DE-064（系统线数据工程段，用户会话指令指定）
> **线别**：系统线
> **承接角色**：数据工程
> **依据**：用户指令（对下游代码中引用 `rzrqye = rzye + rqye` 的位置做 SSE 段 rqye NULL 安全处理）；DS-DE-062/063 口径（SSE 段 rqye 置 NULL）；R1「禁填 0」

---

## 1. 任务对应

DS-DE-064：对下游代码中引用恒等式 `rzrqye = rzye + rqye` 的位置，做 SSE 段 `rqye` NULL 安全处理（`rqye IS NULL` 时 `rzrqye` 取 `rzye`）；东财段恒等式保持不变；不改生产库数据、不改 registry、不写库。

## 2. 全库排查结论（引用位置清单）

全库搜索 `rzrqye = rzye + rqye` / `rzye + rqye` 计算式，**唯一计算位置**：

| 位置 | 性质 | 处置 |
|---|---|---|
| `scripts/de060_fetch_15days.py:72`（SSE 路径） | 唯一恒等式计算点（原 `rqye=0.0` 硬编码后 `rzrqye = rzye + rqye`） | ✅ 本单已改（NULL 安全） |

**排查过、确认无需改动的位置**：
- `scripts/de036_margin_hist_ingest.py` / `de033_ingest.py` / `de043_load.py` / `de043_fetch.py`：东财灌库脚本，直取接口列映射 INSERT，**不含恒等式计算**（验证 [2] 4 项 PASS）；
- `src/factors/margin.py`：因子计算用 `safe_div`（`np.isfinite` 检查），**已 NaN 安全**——`rqye=NULL` 传播为 NaN 而非假值，正常值不受影响（验证 [3] 3 项 PASS）；东财段恒等式语义未动（R5：因子口径一字未改）；
- `scripts/de060_fetch_15days.py` 对拍部分 `fetch_eastmoney_neighbor`（`row[4] or 0.0`）：读**东财相邻日**数据做对拍（东财段 rqye NULL=0，实测无影响），非恒等式计算，不属本单范围。

## 3. 改了什么

| 项 | 文件 | 变更 | 说明 |
|---|---|---|---|
| 3.1 | `scripts/de060_fetch_15days.py`（SSE 路径 L63~76） | `rqye = 0.0` → `rqye = None`；`rzrqye = rzye + rqye` → `rzrqye = rzye if rqye is None else rzye + rqye` | SSE 段 rqye 置 NULL（R1）；NULL 安全：`rqye IS NULL` 时 `rzrqye` 取 `rzye`；**东财段（rqye 非 NULL）恒等式保持不变** |
| 3.2 | `scripts/de064_verify_null_safety.py` | 新建可复跑验证脚本（只读，13 项检查） | 本单验收依据 |
| 3.3 | `data/de064/` | 留痕：改前副本 + 代码 diff + 验证结果 | 见 §7 |

**不改的东西（严格按要求）**：
- 生产库数据：`store_sys_margin.db` / `fusiontrader.db` 零写入（验证 [4][5] 只读）；
- registry：零改动（验证 [5]：19 行 = de059 三族入库后现行口径，本单未碰）；
- `src/factors/margin.py` 因子口径：一字未动（R5）；
- 东财段恒等式：保持不变（`rqye` 非 NULL 走 `rzye + rqye`）。

## 4. 怎么验收（可复跑）

```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe scripts/de064_verify_null_safety.py
# 预期输出：总结论: ALL PASS (13/13)
```

验证结果落盘：`data/de064/verify_result_de064.json`（13 项检查）：
- [1] de060 SSE 路径源码含 NULL 安全逻辑（2 项）
- [2] 东财灌库脚本不含恒等式计算、未改动（4 项）
- [3] `src/factors/margin.py` `safe_div` NaN 安全实测（NaN 传播为 NaN、非假值；正常值 0.1 不受影响）（3 项）
- [4] 生产库 `store_sys_margin.db` 只读核验（exchange_sse 段 rqye NULL=7,865、zero=0、`rzrqye=rzye` 全等 7,865）（3 项）
- [5] `fusiontrader.db` registry 19 行未动（1 项）

## 5. 自查结果

| 验收条目 | 执行状态 | 结果 |
|---|---|---|
| ① 恒等式引用位置全库排查（唯一计算点确认） | 已执行 | ✅ |
| ② de060 SSE 路径 NULL 安全处理 | 已执行（代码 diff 留痕） | ✅ |
| ③ 东财段恒等式保持不变 | 已执行（`else` 分支保留 `rzye + rqye`） | ✅ |
| ④ 不改生产库数据 | 已执行（全程只读验证） | ✅ |
| ⑤ 不改 registry | 已执行（19 行未动） | ✅ |
| ⑥ 不写库 | 已执行（零写入） | ✅ |
| ⑦ 代码 diff 留痕落 `data/de064/` 可复跑 | 已执行 | ✅ |
| ⑧ 验证脚本 13/13 ALL PASS | 已执行 | ✅ |

## 6. 三个必答字段

**数据口径声明**：本轮未动数据清洗/填充逻辑入库链路；仅改 `de060_fetch_15days.py` 取数代码的 SSE 路径——`rqye` 由硬编码 0.0 改为 `None`（缺失置 NULL，R1），`rzrqye` 增加 NULL 安全分支（`rqye IS NULL` 时取 `rzye`）。该改动只影响**将来重跑** de060 时的产出（不再产假 0），不改任何已落库数据。

**指标来源声明**：本轮未动指标计算。`src/factors/margin.py` 一字未改（R5）；其 `safe_div` 本身已 NaN 安全（实测验证 [3]），NULL 传播为 NaN 不产假值。R4 必答：`src/indicators/` 未改动。

**未成交/未执行记录**：本单不涉及回测或信号执行，无信号触发但未成交/未执行的记录。R9/R10 必答字段：不适用。

## 7. 交付物与落点

| 交付物 | 路径 |
|---|---|
| 改前副本 | `data/de064/de060_fetch_15days_before_de064.py` |
| 代码 diff | `data/de064/code_diff_de064.txt` |
| 验证结果 | `data/de064/verify_result_de064.json` |
| 验证脚本（可复跑） | `scripts/de064_verify_null_safety.py` |
| 交付文件（本文） | `虚拟团队/流转/交付-DS-DE-064-下游代码SSE段rqyeNULL安全处理-数据工程.md` |

## 8. 遗留/风险

| 风险项 | 说明 | 处置建议 |
|---|---|---|
| 库中 exchange_sse 段 `rzrqye` 数值 | 库里 `rzrqye == rzye` 全等（灌库时按 `rzye + 0` 写入，数值上等于 `rzye`），与 NULL 安全口径（`rqye IS NULL` 时取 `rzye`）**数值吻合、无冲突**；但若未来东财段重灌，须走本单新逻辑 | 无需改库；DS-DE-062 已把 rqye 置 NULL，rzrqye 数值未动且语义正确 |
| de060 对拍部分 `row[4] or 0.0` | 读东财相邻日数据（东财段 rqye NULL=0，实测无影响），非恒等式计算，不属本单范围 | 如未来东财段出现 NULL 需另立单 |

---

**下一步**：等待 PM 独立只读核验 + 测试/质量会话附随独立复核。本会话不创建/修改任何复核报告（R11）。
