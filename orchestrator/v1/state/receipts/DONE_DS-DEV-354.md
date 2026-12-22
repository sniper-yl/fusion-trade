---
task_id: DS-DEV-354
stage: dev
role: dev
created_at: 2026-12-22T09:05:10Z
done_at: 2026-12-22T09:05:10Z
---

# DONE · DS-DEV-354 · 测试基础设施加固（D-3）+ 收取侧加固（D-4）

> 单号 DS-DEV-354　索引 #684　派单回合 PM-1515　R11 预取 DS-QA-335
> 基线 HEAD `e31d637`（目标文件与 `4b118fe` 一致）　方案 D-3=α / D-4=形参 stage 比对

## 改了什么（3 文件，全在 orchestrator/v1）

1. `orchestrator/v1/v1bridge.py` — `validate()` 新增 front-matter stage 一致性：`fm.stage` 存在且 ≠ 期望 → `stage_mismatch:` 拒收（不进 warnings 通道）；`fm.stage` 缺失 → `stage_missing:` 只记 warning 不拒收（legacy 三态）；相等不变。比较基准 = `validate` 形参 `stage`，不推断文件名。
2. `orchestrator/v1/tests/test_m6_346.py` — `LiveWriteExclusion.setUp` 自落临时 `state/zcode_app/dev/status.json` 哨兵（仅当磁盘无任何 status.json 时），新增 `tearDown` 精确清理；`_external_hb` 生产判据与 `TRUE_POLLUTION`/负向断言零改。
3. `orchestrator/v1/tests/test_ds_dev_354_stage.py` — 新增 D-4 单测 T1–T4。

## 验收（亲跑）

- A1 干净 worktree（无 status.json，无 patch）跑 `test_m6_346.py`：`6 failed, 13 passed, 70 subtests`（复现）。
- A2 干净 worktree（apply patch）跑 `test_m6_346.py`+D-4：`18 passed, 75 subtests`，teardown 后 status.json 残留=0。
- A3 探针：F4 三清单代表路径 `_external_hb` 全 `False`（主仓+worktree 一致）。
- A4 主仓跑 `test_m6_346.py`：`14 passed, 75 subtests`；D-4 `4 passed`。
- A5 patch 仅 3 文件（2 改+1 新），`git apply --check` rc=0。
- A6 零写库：`git status --short data/` 空。
- 全量 `pytest orchestrator/v1/tests/`：三轮（干净无 status.json / 干净+status.json / 主仓）均 `3 failed, 411 passed, 89 subtests`，失败集逐项一致；3 red 均为 HEAD 上 PM-1519 提交的 `agents.yaml`（dev 链 bridge 出库）漂移，**HEAD 不 apply 本单 patch 亦同样 3 red**，与本单无关。
- 交付件通过 orchestrator `validate_deliverable_head`（True）与 `validate_evidence_matrix`（True, reasons=[]）。

## 如实登记

- 3 项 agents.yaml 链断言在 HEAD 上红，属 PM-1519 提交漂移，非本单；按 §五.1 不碰 `agents.yaml`，应由 PM 归口。
- 派单基线 `4b118fe` 与当前 HEAD `e31d637`：目标文件逐字节一致，patch 两者均可 apply。
- 回执双落点：本件投 `sessions/dev/`（locate 落点，§十 R7），并同批导出副本至 `state/receipts/`（提示词 ⑤ / §六）。

## 交付物（MD5）

- patch：`虚拟团队/流转/patch-DS-DEV-354-测试基础设施与收取侧加固-开发.patch` → `fd87dd1beb1d762544c4add6f01925a0`
- `orchestrator/v1/v1bridge.py` → `471d16f591ed75c5902d1e177653da35`
- `orchestrator/v1/tests/test_m6_346.py` → `a49e0eacefc1645dabfb5b5a0d465476`
- `orchestrator/v1/tests/test_ds_dev_354_stage.py` → `16c753bf2df46272049a487fdce7bb44`
- 交付件：`虚拟团队/流转/交付-DS-DEV-354-测试基础设施与收取侧加固-开发.md`

## 承诺

未 `git add`/`commit`/`push`；未 apply patch 入主仓；未改索引状态列/台账/粗评/复核；未判 gate、未消耗 R3；未碰 `SL-*`；未改 `done_receipt.py`/`wakeup.py`/`zcode_oneshot.py`/`agents.yaml`；`data/` 零写。
