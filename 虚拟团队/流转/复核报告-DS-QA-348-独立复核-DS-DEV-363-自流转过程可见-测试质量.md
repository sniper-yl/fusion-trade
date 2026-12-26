# 复核报告：DS-QA-348

产出会话：测试/质量（独立会话，第 1 次）
复核对象：DS-DEV-363（#710）｜ 派单：`虚拟团队/流转/派单-DS-QA-348-独立复核-DS-DEV-363-自流转过程可见-测试质量.md`（PM-1627）｜ 基线 `197ca8c`｜报告 mtime：2026-12-26 13:43

> 性质：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰数据目录）。所有结论由本会话独立重跑得出，未采信 PM/开发自述。

## 三必答声明

- **数据口径声明**：全部字段直读卡片 JSON、索引行、hold 文件、票盘 frontmatter、日志行原文与独立重跑输出；状态列只按受控六词识别，未命中则不臆测。
- **指标来源声明**：用例通过数（14 passed）、全量 pytest 通过/失败/错误数、`^FAILED`/`^ERROR` 集合 diff、快照文件数（1351）与 diff 数（0）、MD5 均来自本会话实际命令输出；C9 只读性以跑工具前后 mtime+size+SHA256 快照比对实证。
- **未成交·未执行记录声明**：本次零写库、零改码、零 commit、零状态文件改动；验证均在 `/tmp/qa348_*` 干净归档树与只读快照上完成，未改动主仓工作区与票盘（仅落本报告与回执到 outbox）；未执行联网、未执行策略线任何单。

## 一、C1–C11 逐条独立复核

| # | 判据 | 实测结果 | 判定 |
|---|---|---|---|
| C1 | 交付件 MD5 `b1109633…` + patch MD5 `ed4a4e3e…` + DONE + 台账 PM-1626 | 实算交付 `b1109633f62db9486cc33295030091da`（6,323 B）、patch `ed4a4e3ef1398020381a98f6b886122e`（40,668 B）、DONE `255 B`；台账 PM-1626 三件一致；E1 证据 | PASS |
| C2 | clean HEAD 归档 `git apply --check` rc=0；应用后 2 文件与 outbox 声明一致 | `git archive HEAD` 独立解包 `/tmp/qa348_check` 后 `git apply --check` rc=0，`git apply` rc=0；2 文件 958 行新增，patch 与 `_queue/outbox/DS-DEV-363.2` 归档 `cmp` 逐字节相等；E5 证据 | PASS |
| C3 | 禁改域 0 改动 | `git apply --stat` 仅 `scripts/task_progress.py` + `scripts/test_dev363_unit.py` 两文件；数据目录 0、纲领 0、角色定义 0、队列监控脚本 0、编排目录 0；导入全为标准库，无新依赖 | PASS |
| C4 | 三必答字面齐 | `sign_gate.validate_deliverable(..., role='DEV')` = `(True, [])`；数据口径声明 / 指标来源声明 / 未成交·未执行记录声明三字段齐 | PASS |
| C5 | 证据矩阵段字面与 7 列 | `orchestrator.validate_evidence_matrix` = `(True, [])`；交付件 E1–E5 五行七列齐 | PASS |
| C6 | 首行 `# 交付：DS-DEV-363 …` | 实读首行 `# 交付：DS-DEV-363 · 自流转过程可见（进度视图 + 活跃度 + 停滞提示） · 开发 · 第 2 次` | PASS |
| C7 | E1–E4 可复现：独立重跑单测（≥14 例）+ `--all` 只读冒烟 + 证据 MD5 对拍 | 干净归档树重跑 `scripts/test_dev363_unit.py`：**Ran 14 tests … OK**；`task_progress.py --all` / `--all --json` / 单号视图 rc=0；交付件 E1–E5 主证据 MD5 五件逐一实算全等（E1 `9fb441b7…`、E2 `e292eaf6…`、E3 `f7ff3e12…`、E4 `d49af0c5…`、E5 `0b220bc2…`）；E2/E3 证据 | PASS |
| C8 | 全量回归 0 新增失败：失败集 diff 为空（基线 vs 基线+patch） | 两棵干净归档树各跑 `python -m pytest -q`：基线 57 failed / 1180 passed / 31 errors，patch 侧 57 failed / **1194 passed** / 31 errors（+14 恰为新增单测）；`^FAILED` sort 后 diff 空、`^ERROR` sort 后 diff 空（E4 证据）。环境基线红两侧同，非本单引入 | PASS_WITH_CAVEAT |
| C9 | 只读性实证：跑工具前后卡片/索引/票盘/state 快照比对零写入 | 1,351 个文件（含 mtime_ns、size、SHA256）前后比对 **DIFF_COUNT=0**；四次调用（`--all`/`--all --json`/单号/单号 `--json`）全部 rc=0；E3 证据 | PASS |
| C10 | outbox 一致性：`cmp` 逐字节相等 | outbox `DS-DEV-363.2` 下交付件、patch、DONE 与主仓导出件三件 `cmp` 全 OK；E5 证据 | PASS |
| C11 | 受理闸门：卡片 `pm-review` + 五步子步齐 | 读卡片 JSON：E3 证据 `e3_361.txt` 捕获时点 `DS-DEV-361` 卡片 `state=pm-review pm_step=accept`、`last_check.ok=True`、`hold=await_sign`，`e3_all.txt` 同刻列 `card=pm-review`；卡片 history 含 `pm_accept` / `pm_reviewed` / `pm_r11_dispatched` 及后续独立复核、结案事件，五步语义（accept→review→r11→独立复核→close）齐；工具 T1 视图实出 `state=pm-review pm_step=accept` 与最近 3 条 history。`pm-review` 为时点态（361 于 13:00 结案转 done），E3 为 12:56:31 快照，与台账一致 | PASS_WITH_CAVEAT |

## 二、红线 R1–R12 + R11.1 与约束 C1–C8 核对

- **R1 数据不得造数**：PASS（只读聚合，字段直读原文，未写库/未造数）。
- **R2 / R3 / R5 / R6 / R8 / R9 / R10**：N/A（本单纯只读过程可见工具，无交易/滑点/策略/样本外/计划字段/模拟盘逻辑）。
- **R4 指标不得双管线**：N/A（无指标计算）。
- **R7 未提交=未交付、无实测证据不采信自述**：PASS（clean HEAD 归档 apply + 独立重跑单测 + 双树全量回归 + 快照 diff，全为实测）。
- **R11 不得越权代写复核报告**：PASS（本报告由 QA 独立产出，未代写开发/PM 件）。
- **R11.1 批量更新索引同步**：PASS（本单未做批量索引更新；#712 已派发、#710 待复核）。
- **R12 策略线编号禁 DS 前缀**：PASS（系统线 DS-QA-348 / DS-DEV-363 归属正确）。
- **约束 C1–C8**：C1–C7 N/A（无技术栈/存储/指标层/接口/前端/交易/数据域变更）；C8 不引新依赖 PASS（两文件仅标准库）。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum` + `sign_gate.validate_deliverable` + `validate_evidence_matrix` + `head -1` | C1/C4/C5/C6/C10 实算：交付 `b1109633…`、patch `ed4a4e3e…`；三必答 (True,[])、矩阵 (True,[])、首行合规 | `虚拟团队/流转/_evidence/DS-QA-348/e1_md5stat.log` | 2026-12-26 13:41:00 | 437 | 25f7ba27ce3f52ab2aa334b7ba6440ae |
| E2 | `python scripts/test_dev363_unit.py -q`（`/tmp/qa348_patched`） | C7：Ran 14 tests in 2.305s — OK；`--all` 与单号视图 rc=0；E1–E5 主证据 MD5 五件全等 | `虚拟团队/流转/_evidence/DS-QA-348/e2_unit.log` | 2026-12-26 13:41:03 | 98 | 5a96a758394f66d059fb95ef217e51dc |
| E3 | 工具前后 1,351 文件 mtime_ns+size+SHA256 快照比对 | C9：四次调用 rc=0，`C9_SNAPSHOT_FILES=1351 DIFF_COUNT=0`；卡片/索引/票盘/state 零写入 | `虚拟团队/流转/_evidence/DS-QA-348/e3_readonly.log` | 2026-12-26 13:41:17 | 217 | 55bdfb296aeab607bf944875172ced50 |
| E4 | 双树 `python -m pytest -q` → `grep ^FAILED\|^ERROR \| sort \| diff` | C8：基线 57F/1180P/31E，patch 57F/1194P/31E（+14）；`FAILSET_DIFF_EMPTY` + `ERRORSET_DIFF_EMPTY` | `虚拟团队/流转/_evidence/DS-QA-348/e4_failed_diff.log` | 2026-12-26 13:41:03 | 39 | f097439294641cb5631acb5e148b6f9f |
| E5 | clean HEAD `git apply --check` / `--stat` + 三件 `cmp` | C2/C3/C10：`C2_clean_apply_check_rc=0`、仅 2 文件 +958 −0、outbox 交付/patch/DONE `cmp` 全 OK | `虚拟团队/流转/_evidence/DS-QA-348/e5_apply_check.log` | 2026-12-26 13:41:48 | 250 | 1b6415e557a09747e4440a8ec29cf219 |

## 结论

**PASS_WITH_CAVEAT**（C1–C11 无 FAIL，C8/C11 两项带环境/时点说明）：

1. **C8 环境基线红**：干净归档树缺少未跟踪运行时数据，两侧均 57 failed / 31 errors（PM-1626 粗评环境为 521/5 vs 617/0，数字口径因运行树不同而异），**失败集与错误集 diff 均为空**，patch 仅新增 14 个通过用例，0 新增失败，满足判据。
2. **C11 时点态**：`pm-review` 为受理闸门瞬态，E3 证据捕获于 12:56:31（361 于 13:00 结案），卡片 JSON 五步子步事件齐；复核的是工具对受理闸门的可见性，非要求卡片永久停留 `pm-review`。

建议 PM 按 PASS_WITH_CAVEAT 进入结案评审；无打回项。

> 注：打回 = 退回原交付方修复、重走粗评→独立复核，非任务终止。
