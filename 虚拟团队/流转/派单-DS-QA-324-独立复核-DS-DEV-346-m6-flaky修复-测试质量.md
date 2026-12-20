# 派单：DS-QA-324 · DS-DEV-346 m6_e2e_drill explode--keep rc=1 历史 flaky 修复 · R11 独立复核

> **单号**：DS-QA-324　**复核对象**：DS-DEV-346（索引 #673，状态「待复核」）
> **派发角色**：PM（台账 PM-1486）　**承接角色**：测试/质量　**性质**：R11 独立复核（必派，粗评成立已签）
> **骨架卡**：DS-DEV-346 交付已落盘（DEV-095）；受理+粗评+派 R11 已按台账/索引/流水落账为权威。卡片停在 `check/await_done`（PM 不代签、不伪造卡片状态）；R11 按本派单+台账+索引生效，QA 报告落 `虚拟团队/流转/` 即为交付。
> **独立性要求（R11）**：本报告须由**独立会话**产出，不采信开发/PM 自述；所有数字/结论均须复核方**独立重跑或构造探针**，附可复跑证据。

---

## §一 复核对象与基线

| 项 | 值 |
|---|---|
| 代码 | `orchestrator/v1/drill/m6_e2e_drill.py`（`_external_hb` 白名单补齐 + E4 诊断显式列 `changed_files` + `tasks/archive/**` git 侧排除，+47/−7） |
| 测试 | `orchestrator/v1/tests/test_m6_346.py`（新增 4 例 / 20 subtests，untracked） |
| patch | `虚拟团队/流转/patch-DS-DEV-346-m6-explode-keep-rc1修复-开发.patch`（MD5 `7ed99246bec6a9c05e7092159b61aa5c`） |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-346-m6-explode-keep-rc1修复-开发.md`（11441B，16:17） |
| 粗评 | `虚拟团队/流转/粗评-DS-DEV-346-m6-explode-keep-rc1修复-PM.md`（PM-1486） |
| 基线 | 派单时水位 `1975d81`；交付时 dev 报基线 `1975d81`；结案签批前由 PM 重算 |
| 上游 | DS-QA-323 R11 裁定 FAIL 的判据 1（`test_explode_keep_diagnostic_no_keyerror` repeat=1/2 rc=1）——本单修复对象 |
| **未动** | `wakeup.py`/`orchestrator.py`/`test_m6_e2e_drill.py`/`safeio.py`/`writeback.py`/DS-DEV-345 现场/纲领/索引/流水/data |

## §二 复核判据（逐项独立重跑，给 Evidence Matrix）

> **判据 1/2/3 的 A2/A3 口径已由 PM 裁决修正**（PM-1486 裁决 1）：原派单字面「`--repeat 1/2` rc=0」与 E8 门设计口径（`repeat<3 → FAIL`，HEAD `m6_e2e_drill.py:723` 原样）互斥，属 PM 派单错误。**修正后口径见判据 3**，R11 不得按原字面判 FAIL。

1. **标准 pytest 全量**：`env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` → 收集零 error、全量 passed、0 失败（PM 独立实测 **365 passed / 35 subtests**，串跑 5 轮全绿；请复核方独立重跑 ≥2 轮）。
2. **flaky 根因消除（决定性，最高优先级）**：**并发 2 进程同跑全量 pytest**（复现原 flaky 场景：两进程同时对拍生产 `state/` 树）→ 双双 rc=0 / 365 passed。修复前此场景必现 E4 FAIL（12/13）。PM 实测通过，请独立构造并发复现并留证。
3. **repeat 与门表一致（修正后口径）**：真实 root `m6_e2e_drill.py --mode explode --keep --repeat 3` → **rc=0 且 13/13 PASS**；`--repeat 1/2` → rc=1 且**唯一 FAIL 门必须是 E8「需 --repeat ≥3」**（E4 必须 PASS，不得再出现 E4 误判 FAIL）。**不得**要求 `repeat=1/2 rc=0`（那是 E8 设计口径，改动 E8 属越界）。
4. **新测试有效性（防放宽）**：`test_m6_346.py` 4 例——T1 白名单 14 路径全放行；T2 **真泄漏路径 5 条（`m6_leak.jsonl`/`evil.jsonl`/`DONE_X.md`/`tasks/test/`/索引行）必须被拒**（防「白名单扩成全放行」）；T3 `/tmp` 假仓库 mock 双层证据（外部活写入 PASS + 本单泄漏 FAIL）；T4 E8 设计口径锁定。逐例独立跑 + 读断言确认无放宽。
5. **patch==工作区 + 干净基线可应用**：`git apply --check`（对 HEAD 版 drill 干净基线）rc=0；已应用态 `git apply --check -R` rc=0；`git diff orchestrator/v1/drill/m6_e2e_drill.py` 与 patch drill 段逐字一致；patch MD5=实件。
6. **范围边界（不改业务语义）**：逐行读 diff——13 门判定逻辑、`main()` rc 聚合（`all_ok = all(ok for _,(ok,_) in gates)`）、E8 口径、`--keep` 保留/清理语义零改动；`wakeup.py`/`orchestrator.py`/`test_m6_e2e_drill.py`/`safeio.py`/`writeback.py`/DS-DEV-345 现场未动；纲领/索引/流水未动。
7. **A5 `--keep` 语义**：`--keep --repeat 3 --root $R` → rc=0 且 root 保留（PM 实测 57 文件）；无 `--keep` → rc=0 且 root 清理（PM 实测 0 文件残留）。
8. **红线核**：R1–R12 + R11.1（04-红线唯一源）；无 `git add .`/`-A`、无生产库复制、无分钟库全表扫、`data/` 未进 git。

## §三 产出与落点

1. **复核报告**：`虚拟团队/流转/复核报告-DS-QA-324-独立复核-DS-DEV-346-测试质量.md`（Evidence Matrix 逐项给命令+实测+结论；末尾给总裁定 PASS / FAIL / PASS_WITH_CAVEAT）。
2. **R11 裁定效力**：报告落盘即为交付；PM 据报告裁定走结案链（PASS → 结案评审；FAIL → 按回边表打回执行中）。
3. **不代判**：QA 只出独立复核报告，不写索引状态、不写台账 PM 回合、不判 gate、不代签。

## §四 执行约束

- **只读复核**：不改生产代码、不写真实 `state/`、不碰 `data/`、不改纲领/索引/流水/台账。
- **探针留痕**：所有并发复现、repeat 连跑、patch check 的命令+输出写进报告 Evidence Matrix。
- **独立会话**：R11 由独立测试/质量会话产出，不与开发/PM 同会话。
- **编号水位**：DS-QA-324 为预取号（索引 QA 号写在 #673 行备注，不建独立索引行）；如已被占用立即停手报 PM。
- **残留物不清理**：`D:/` 空壳、`m6drill_explode_*` 目录、`test_writeback.py` 工作区改动（属 345）均登记不清理，复核时只登记不处置。

## §五 五要素提示词（05 §一 场景 B）

```
📌 提示词（给 测试/质量，DS-QA-324）：
① 身份：你是 FusionTrader 的测试/质量
② 背景：DS-DEV-346 已交付 m6_e2e_drill explode--keep rc=1 历史 flaky 修复（根因=E4 白名单漏活写文件），PM 粗评通过（PM-1486），本单为其 R11 独立复核
③ 任务：按派单 §二 判据 1–8 独立重跑（重点：判据 2 并发复现、判据 3 修正后 repeat 口径、判据 4 防放宽），产出复核报告 `复核报告-DS-QA-324-独立复核-DS-DEV-346-测试质量.md`（Evidence Matrix + 总裁定）
④ 边界：只读复核，不改代码/纲领/索引/台账，不代判 gate，不清理残留物；判据 3 按 PM 修正口径（不得要求 repeat=1/2 rc=0）
⑤ 产出：复核报告落 `虚拟团队/流转/`；报告落盘即交付，不写索引状态/台账 PM 回合
```

---
**派单状态**：DS-QA-324 · 承接角色=测试/质量 · 提示词已附 · 索引 #673 标「待复核」· R11 适用（代码改动必派）。
