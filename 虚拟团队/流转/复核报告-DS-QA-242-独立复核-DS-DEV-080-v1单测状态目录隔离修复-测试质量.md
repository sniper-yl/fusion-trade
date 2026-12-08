【复核报告】
产出会话：测试/质量（独立会话，首次）　← 必填
复核对象：DS-DEV-080（v1 单测状态目录隔离修复）｜ 对应复核单：复核单-DS-QA-242-独立复核-DS-DEV-080-v1单测状态目录隔离修复-测试质量.md ｜ 本报告 mtime：2026-12-08（报告落盘时间）

> 结论：**PASS_WITH_CAVEAT**（修复版 12+3 测全过 · 实盘状态目录前后零差异 · 负向复现成功 · E1–E5 达标 · 红线 0 · 约束 0 · CAVEAT 1）

---

## 一、功能与测试（独立重跑，不采信交付自述与 PM 粗评）

- **沙箱准备（复核单 §一.4 要求写明以便复跑）**：`cp -a orchestrator/v1 /tmp/qa242_sandbox/v1`；运行 `cd /tmp/qa242_sandbox/v1 && PYTHONPATH=/tmp/qa242_sandbox/v1 python3 -m unittest -v <module>`。注意 `test_done_guard.py` 在 v1 **根目录**（非 tests/），模块名用 `test_done_guard` 而非 `tests.test_done_guard`；`test_080_isolation_guard.py` 在 tests/ 下，用 `tests.test_080_isolation_guard`。
- **修复版 test_done_guard 12/12 OK**（`Ran 12 tests ... OK`）；**护栏测 3/3 OK**（G1 沙箱根≠实盘 / G2 旧 tearDown 语义复现 / G3 沙箱 collect 实盘不变）。取证 `data/qa242/tdg_sandbox.log`、`guard_sandbox.log`。
- **功能缺陷**：0。

## 二、五项重点（E1–E5）

**E1 隔离有效性** — 达标
- 跑前实盘基线（`data/qa242/real_before.txt`）：receipts 16 件 / done_inbox 13 件 / sessions 10 件 / tasks/rejected 2 件，各目录 md5 聚合值记录。
- 沙箱跑修复版全套（test_done_guard 12 + 护栏 3）后实盘快照 `real_after.txt` 与基线 **diff 为空** → `E1 实盘 ZERO_DIFF=PASS`；最终复核结束 `real_final.txt` 再比仍 `FINAL ZERO_DIFF=PASS`。修复版 monkeypatch 了 `safeio.V1_ROOT` 与 `v1bridge.{V1_ROOT,SESSIONS,STATE,TASKS}` 指向沙箱，G3 实测沙箱 collect 后实盘 receipts/done_inbox 文件名集合与 md5 逐份不变。

**E2 负向复现** — 达标
- 从 HEAD 取旧版 `test_done_guard.py` 到沙箱（`git show HEAD:orchestrator/v1/test_done_guard.py`），其 `tearDown` 源码对 `self.snapshot_paths` 逐项 `shutil.rmtree`（含 `state/receipts`）。
- 沙箱直接复现旧语义：放 `DONE_X.md` 哨兵 → 旧 tearDown 后 `receipts 存在=False`（删除真实发生）；修复版同场景 E1 已证实零差异。取证 `data/qa242/e2_negative.log`。非引用交付件日志，独立复现。

**E3 断言不放松** — 达标
- 既有测数在册：`test_done_guard` 12 测、`test_state_map` 16 测、`test_sign_gate` 18 测（沙箱单文件跑全绿）、077 15 测、078 16 测（前两单已独立验证）——核「12+18+16+15+16」口径全在，无删改既有测。
- 新增 3 护栏测具备双向性：G1 验证沙箱≠实盘；G2 证明旧删除语义真实存在；G3 证明沙箱 collect 不动实盘。改坏（去掉 monkeypatch/指向实盘）在 G1/G3 断言下必翻红（G1 assertNotEqual、G3 assertEqual(before,after)）。取证 `guard_sandbox.log`。

**E4 沙箱环境敏感性** — 达标（见 CAVEAT）
- 实测沙箱复制 v1 后 `read_ledger('DS-DE-270')` 仍能读（未 FileNotFound）——因 `three_read.AUTHORITY` 指向仓库根绝对路径（`虚拟团队/05-台账.md`），复制 v1 不影响台账读取；沙箱准备只需复制 v1 目录 + 设 PYTHONPATH，无需复制虚拟团队目录（复核单 §一.4 提示的失败模式在本沙箱方案下未触发，记录为环境差异说明）。

**E5 零越权** — 达标
- 交付时点 dev 权威 diff（`data/dsdev080/gitdiff_stat.log`）：`test_done_guard.py`（+66/−47 共 99 行）+ `test_state_map.py`（+14），新增 `tests/test_080_isolation_guard.py` 1 文件；生产代码 `safeio.py`/`v1bridge.py` 语义零改动（复核单明确要求）。
- 当前工作区 `three_read.py`（DEV-077/078）、`sign_gate.py`+`orchestrator.py`（DEV-079 返工中）的 M 按各自派单面判，未计入 DEV-080 越界（复核单 §一.5 已提示）。
- `justified_exceptions.json` 空数组、台账/索引无开发写入。

## 三、红线与约束（独立复核）

**红线逐条**：R1 通过｜R2 通过｜R3 通过｜R4 通过｜R5 通过｜R6 通过｜R7 通过｜R8/R9/R10 通过｜R11 通过（本复核为测试/质量独立产出）｜R11.1 通过（首屏三要素齐、mtime 晚于复核单 13:57）｜R12 通过。
**约束逐条**：C1–C8 全部通过（本单仅改测试侧路径注入，不涉技术栈/存储/指标层/可见性/IS/迭代/标记/依赖）。

**数据抽查**：抽 receipts 16 + done_inbox 13 + sessions 10 + tasks/rejected 2 共 41 文件，run 前后 md5 逐份聚合比对 → 零差异。
**指标抽查**：不适用。
**口径校验抽查**：抽 4 目录文件数 + md5 聚合，cross-check before/after/final 三时点 → 逐项吻合。

## 四、反例（复核单 §二）

| # | 反例 | 判定 |
|---|---|---|
| R1 | 恢复实盘 rmtree（去掉 mkdtemp/monkeypatch） | 未触碰（SandboxCase 全程沙箱，实盘零差异）|
| R2 | 为凑绿删改既有用例 | 未触碰（12+16+18+15+16 测数全在）|
| R3 | monkeypatch 漏一个路径 | 未触碰（G3 沙箱 collect 后实盘 receipts/done_inbox 不变）|
| R4 | 顺手改 sign_gate.py/orchestrator.py/台账/索引 | 未触碰（交付时点仅测试两文件+新增护栏）|

## 五、CAVEAT（1，不阻断）

1. **沙箱运行方式需按本报告 §一准备**：`test_done_guard` 模块在 v1 根目录、`test_080_isolation_guard` 在 tests/ 下，且需 `PYTHONPATH=v1根`；首次按错误模块路径跑会 ModuleNotFound（环境/路径问题，非代码缺陷）。复核单 §一.4 提示的「沙箱缺虚拟团队/05-台账.md 报 FileNotFound」在本方案下未触发（AUTHORITY 用仓库根绝对路径），记录供后续复跑参考。

## 六、隔离声明

/tmp 沙箱授权场景（复核单 §一.1 明确要求）+ 实盘前后快照；沙箱用毕已 `rm -rf /tmp/qa242_sandbox`；未改实盘代码/数据/交付原文；未 sudo；未 git add/commit/push；取证 `data/qa242/`（非零，不入 git）。

**结论：PASS_WITH_CAVEAT**（放行；CAVEAT 1 项不阻断，交 PM 结案评审定级）。
*测试/质量（独立会话） · 2026-12-08 · DS-QA-242 · DS-DEV-080 · PASS_WITH_CAVEAT · 红线 0 · 约束 0*
