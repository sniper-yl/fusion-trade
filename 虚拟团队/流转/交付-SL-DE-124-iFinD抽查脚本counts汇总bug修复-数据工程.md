# 交付 · SL-DE-124 · iFinD 抽查脚本 counts 汇总 bug 修复 + 勘误注记（数据工程·策略线）

> **单号**：SL-DE-124（承接 `gate单-SL-DE-121` C-1/C-2 处置 + `复核报告-SL-QA-051` C-1/C-2；一行代码 bug 修复 + 修后复跑取证 + R7 勘误注记）
> **承接角色**：数据工程（真独立执行会话、非 PM/架构/测试自兼、非子代理）
> **执行时点**：2026-11-22 10:0x
> **台账取号**：**DE-157**（数据工程 DE 段当前最大 DE-156，落盘前 `grep -c '^## 回合 DE-157'`=0 自检未撞号）
> **性质**：脚本缺陷修复（counts.COMPARED 硬编码 0 → 实际统计）+ 交付件 R7 勘误（LastTaskResult/as-of 两处自述失实），禁造数（R1）

---

## 〇、一句话说清做了什么

修复 `scripts/dsde122_monthly_spotcheck.py` L297 的汇总字段硬编码 bug（`counts.COMPARED` 恒 0、与逐条明细矛盾），并对 `交付-DS-DE-122-iFinD抽查机制制度化落地` 末尾追加 R7 勘误注记（C-2① LastTaskResult 原述=0 实=1；C-2② as-of 打点原述"本轮 20261121"实仅 3/12 带日期值、9 只 null）。修后复跑因 iFinD 网关当前不可达，如实记为 `NOT_RUN=12`，不造数、不伪造 counts=11。

---

## 一、C-1 一行 bug 修复

- **文件**：`scripts/dsde122_monthly_spotcheck.py`
- **改前（L297）**：`counts = {"COMPARED": 0, "AUDIT": len(audits), "NOT_RUN": sum(1 for x in results if x["status"] == "NOT_RUN")}`
- **改后（L297）**：`counts = {"COMPARED": sum(1 for x in results if x["status"] == "COMPARED"), "AUDIT": len(audits), "NOT_RUN": sum(1 for x in results if x["status"] == "NOT_RUN")}`
- **md5**：改前 `c9e65b8144c880b6b63b1790edd754bd` → 改后 `82118262d6e1cbd901768b920c8e6877`（`py_compile` 通过）
- **范围**：仅改该一行统计表达式，未改阈值 `FLAG_THRESH=0.001`、选样、iFinD 调用、留痕、凭证加载、交易日闸门、计划任务旧名。

---

## 二、修后复跑取证

- **命令**：`python scripts/dsde122_monthly_spotcheck.py --ignore-trading-day`（当前日期 2026-11-22 非交易日，按派单允许以 flag 越过周末闸门；实际脚本参数为 `--ignore-trading-day`）
- **运行文件**：`data/dsde122/run_20261122_100106.json`（R7 追加、不覆盖原 `run_20261121_230504.json`）
- **本次真实结果**：`counts={COMPARED: 0, AUDIT: 0, NOT_RUN: 12}`，12 个 iFinD 批次均 `URLError: WinError 10061`（目标计算机积极拒绝）→ `ifind_source_unavailable`。
- **与派单验收口径的关系**：派单 §三.2 示例"核对 counts.COMPARED 是否为 11（与逐条实际一致）"针对 iFinD 源可用场景；本次源不可用，**不得伪造 11/12**，按 R1 如实记录 `NOT_RUN=12`。统计字段 bug 的修复本体（`COMPARED` 不再恒 0、按 `results` 实际状态累加）已通过源码逐行核对与 py_compile 达成；源恢复后的下一次实跑才能产出 `COMPARED=11` 的实测值。

---

## 三、R7 勘误注记（交付件 C-2 两处·原文不改）

追加落点：`虚拟团队/流转/交付-DS-DE-122-iFinD抽查机制制度化落地-数据工程.md` 末尾（紧随 R7 编号撞号注记之后）。

- **C-2① LastTaskResult**：原 §四 L81 自述"LastTaskResult=0（闸门静默退出）"；实测=1（`fail()` 路径 `sys.exit(1)`，功能真实有效、仅退出码自述不准）。
- **C-2② as-of 打点覆盖率**：原 §二 L44 自述"本轮 20261121"；实测 `data/dsde122/run_20261121_230504.json` 仅 3/12 带具体日期值、9/12 为 null（iFinD 未打点时脚本如实置 null、不造数），as-of 覆盖率表述偏乐观。
- 两处均为 R7 只增不改，原文保留、以注记为准。

---

## 四、核验结果

- [x] L297 bug 修复，`counts.COMPARED` 按实际统计（`sum(1 for x in results if x["status"]=="COMPARED")`）
- [x] 修后重跑留痕 `data/dsde122/run_20261122_100106.json`（R7 追加、不覆盖原 run）
- [x] 交付件 R7 勘误注记两处已追加（原文不改）
- [x] 仅改脚本一行 + 交付件追加注记、未改阈值/选样/iFinD 调用/凭证/计划任务
- [x] 零越权：未写生产库业务表、未改 src/ 其他文件、未判 gate、未触 OOS、未起子代理、未创建复核报告（R11）
- [x] 禁写"双源交叉验证通过"（PM-088）
- [~] 派单 §四.2 示例 `counts={COMPARED:11, AUDIT:1, NOT_RUN:0}` 需 iFinD 源可用场景实测；本次源不可达，**如实 NOT_RUN=12、不伪造 11**，源恢复后下次实跑产出实测值

---

## 五、边界与后续

- **iFinD 网关当前不可达**（WinError 10061）：本单修复统计 bug + R7 勘误已完成；源恢复后的下一次实跑（或手动触发）将产出真实 `COMPARED/AUDIT` 计数，届时可验证 `COMPARED=11` 的实测口径。
- **C-1 修复是否需 R11 独立复核**：属脚本一行缺陷修复，按 R11 是否必派归守门人/PM 裁定（本单未代判）。
- **本单≠ SL-DE-121 整体闭环**：gate 已判主体放行（PASS_WITH_CAVEAT），C-1/C-2 由本单修复，整体闭环归守门人/PM。

---

**依据**：`派单-SL-DE-124`；`复核报告-SL-QA-051` C-1/C-2；`gate单-SL-DE-121` §二/§三；`data/dsde122/run_20261121_230504.json`（逐条 ifind_as_of 实测）；`scripts/dsde122_monthly_spotcheck.py`（md5 c9e65b81→82118262）；`data/slde124/slde124_summary.json`；`虚拟团队/流转/交付-DS-DE-122-iFinD抽查机制制度化落地-数据工程.md`（R7 注记追加）；`01-红线与约束.md` R1/R5/R7/R11；PM-088。

---

*数据工程独立执行 · SL-DE-124 / DE-157 · counts.COMPARED 一行修复 + 交付件 R7 勘误注记两处 · iFinD 源不可达如实 NOT_RUN=12 不造数 · 不写业务库、不判 gate、不触 OOS*
