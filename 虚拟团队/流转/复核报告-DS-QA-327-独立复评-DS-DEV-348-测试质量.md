# 复核报告 · DS-QA-327 · DS-DEV-348 R11 独立复评（m6 断言窗口与并发写入者归因）· 测试质量

**产出会话**：测试/质量（独立会话；不判 gate / 不改索引·台账·流水·纲领·派单·粗评 / 不代签）
**复核对象**：DS-DEV-348（索引 #675，状态「待复核」）
**复核单**：`虚拟团队/流转/派单-DS-QA-327-独立复评-DS-DEV-348-测试质量.md`（mtime 2026-12-21 12:04:33）
**报告 mtime**：2026-12-21 12:58:16（晚于复核单 12:04:33，满足 R11.1；实测见文末核验）
**基线**：`a335e44`（345 结案）；patch MD5 `c1f39a1999ef77f50f6093e42c409101` 为界
**取证目录**：`data/dsqa327/`（B4 全 12 轮 stdout + B1/B2/B3 独立探针脚本与结果 + 取证窗首末 mtime 采样；`data/` 不进 git，结案同批删）
**判据范围**：派单 §二 B1–B8 逐项独立实测，QA 加严处已标注

## 独立性声明

本报告全部数字与结论由复核方独立重跑或独立构造探针得到，不采信 dev/PM 自述：B1 自写非 E4 门 FAIL 探针（`data/dsqa327/qa327_b1_probe.py`）、B2 自写四场景沙箱泄漏探针（`qa327_b2_probe.py`，不复用 dev 的 `_sandbox_trees`/`leaking_run`）、B3 自写归因三语义探针（`qa327_b3_probe.py`，自造门表 stdout 喂被测 harness）、B4 `env -i` 净环境全量 pytest 12 轮跨 5 个 cron tick、B5 repeat 1/2/3 语义实测与词表扫描、B6 patch 四重一致（MD5 + 双向 apply + 干净 worktree 逐文件 diff 0）、B7 残留计数、B8 QA-328 证据链与 mtime 独立核对。取证窗内未向 `虚拟团队/流转/` 写入除本报告外的任何文件；沙箱仅落 /tmp；staged 区 0。

## 一、Evidence Matrix（判据 → 命令 → 实测）

| 判据 | 命令/探针 | 实测结果 | 判定 |
|---|---|---|---|
| **B1 失败可命名（必做）** | `env -i … .venv/bin/python data/dsqa327/qa327_b1_probe.py`（monkeypatch `check_e7`→FAIL + 162 字取证；自实现窗口/门号解析） | rc=1；stdout=4159B（>800B）；窗口=1987B（<全文，不爆量）；`failed_gates=["E7"]`；窗口含 E7 门名与 162 字取证原文；`tail800_has_marker=false`（旧 `out[-800:]` 装不下，正是 348 修复点）；窗口内 13 门表行齐全 | **PASS** |
| **B2 并发写入者归因（必做·最高优先）** | `env -i … .venv/bin/python data/dsqa327/qa327_b2_probe.py`（自建 git 沙箱 + 四类树，patch `REPO_ROOT`，四场景对照） | A 干净沙箱：rc=0/E4=PASS/13 门全 PASS（harness 不误报）；B 注入 drill 自身写 `流转/` 泄漏 + 并发外部写（`流转/x.md`+`05-台账.md`）：rc=1/E4=FAIL/泄漏路径点名；C 仅外部写入者：rc=1/E4=FAIL（白名单零放宽）；D 仅注入泄漏：rc=1/E4=FAIL/泄漏路径点名 | **PASS** |
| **B3 归因重跑三语义 + 路径接线（必做）** | `env -i … .venv/bin/python data/dsqa327/qa327_b3_probe.py`（自造门表 stdout 喂 `run_with_attribution`）+ `inspect.getsource(M6DiagnosticKeepTest._run)` | 持续 E4 FAIL：calls=3/rc=1/用尽标记+指纹标记+非静默；瞬态外部写入者：calls=2/rc=0/归因标记「环境无效-外部写入者命中」+「第 2 次重跑通过」；非 E4（E7）FAIL：calls=1/rc=1/无归因无用尽标记；`_run` 源码确认调用 `run_with_attribution` | **PASS** |
| **B4 全量净环境稳定性（必做）** | `env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q`，12 轮，逐轮 stdout 落 `data/dsqa327/b4_r*.txt` | 12/12 轮 rc=0，每轮 `388 passed, 89 subtests passed`；时间 12:21:20→12:33:38 跨 12:20/12:25/12:30/12:35 四个 tick 边界（≥3 tick）；无 SKIPPED | **PASS** |
| **B5 语义边界** | repeat 1/2/3 实跑 + `grep` 词表扫描 + patch 文本核 | repeat=1/2：rc=1/12 PASS/唯一 FAIL=E8；repeat=3：rc=0/13 PASS/0 FAIL；门表两态（PASS/FAIL）；`check_e4` 全量指纹为只读诊断、不参与判定；`_external_hb` 四类归类零改动（patch 未触及）；生产代码与测试中无 `SKIPPED`/`third_state`/`concurrent_writer` 门态词（仅测试函数名含 `with_concurrent_writer` 作场景名，非门态） | **PASS** |
| **B6 patch 一致性** | `md5sum` + `git apply --reverse --check` + 干净 `a335e44` worktree `apply --check`/`apply` + 三文件 `md5sum` + `diff` | patch MD5=`c1f39a1999ef77f50f6093e42c409101`（与派单一致）；反向 check OK；干净基线正向 check OK + apply OK；三文件 MD5=`69aa0137…`/`bb53cecb…`/`e917eb95…`（与派单 §一 完全一致）；worktree 产物与工作区逐文件 diff=0 行 | **PASS** |
| **B7 残留清理** | `ls` 计数 + `git diff --cached` | `虚拟团队/流转/zz_m6348_probe_*`=0；`/tmp/dsdev348-*`=0；`/tmp/m6drill_explode_*`=0；`/tmp/m6348_hold`=0（dev §六 已清）；staged 区=0 | **PASS** |
| **B8 时序闭环（D-1 判据）** | QA-328 证据三文件 + `stat` mtime 链 + 取证窗首末采样 | 见下节 §二 | **PASS（D-1 属实、已恢复）** |

## 二、B8 时序闭环（D-1 独立核查）

**取证窗首采样**：`data/dsqa327/window_start.txt` = `2026-12-21 12:21:13`（本复核会话开工记录）。
**取证窗末采样**（12:40:08）：`虚拟团队/流转/` 最新 mtime 文件为 `待转发清单.md` 12:30:01（外部 cron 摘要写，非本单探针；派单 mtime 12:04:33、粗评 12:04:19、交付 11:59:06 均在窗前）。窗口内本复核未向 `流转/` 写入任何探针文件；三文件 mtime 稳定在 10:50:09（早于窗口起点）。

**D-1 撞窗事实独立复算**（核对 QA-328 三份 r1/r9/r10 证据 + dev §六 自报 + mtime 链）：
- r1（`data/dsqa328/b1_r1.txt`，mtime 10:33）：`2 failed / 386 passed`，两失败为 `test_m6_348.py::AttributionHarnessTest::test_t3_persistent_e4_fail_exhausts_and_prints_fingerprint` 与 `test_m6_e2e_drill.py::M6DiagnosticKeepTest::test_b1_e4_failure_message_keeps_gate_name`——断言文本恰含 348 归因标记「重跑 3 次用尽仍 FAIL，外部写入者指纹：`changed=['虚拟团队/流转/zz_m6348_probe_00a1ae2a.md', '虚拟团队/流转/patch-DS-DEV-348-m6...', '虚拟团队/流转/派单-DS-DEV-348-m6...']` `hash_changed=[]`」，与 dev §六 自报 10:31–10:33 改两文件、10:34 起跑全量与 QA-328 窗重叠相互印证。
- r9（`b1_r9.txt`，10:42）：`388 passed` 全绿。
- r10（`b1_r10.txt`，10:43）：`380 passed`——348 在途文件被双 CLEAN 移出后回落至 380（QA-328 §判据 1 已登记此 388→380 迁移）。
- QA-328 报告落盘 mtime `10:49:56`；348 三文件 mtime `10:50:09`（晚于报告落盘 13 秒）——dev §六「10:49 报告落盘后重放 patch（MD5 与 §四 一致）」经 mtime 链独立证实。
- r3 一次 E4 FAIL（`qa327_b1` 证据链外的 QA-328 §D-1 已登记）归因于 348 在途探针与交付 patch 文件，非 345 本体缺陷；双 CLEAN 后 r10 全绿恢复。

**判定**：D-1 撞窗事实成立（dev 在 QA-328 取证窗内写入在途文件违反 PM-1493 §七 约束），但（a）348 本单不主张该窗口内 QA-328 证据有效（dev §六 自报 + QA-328 §D-1 双向登记一致），（b）QA-328 报告已在 10:49:56 落盘并撤回相关 FAIL 结论，（c）patch 重放后三文件 MD5 与派单吻合、本复核 B4 12 轮全绿、三文件 mtime 早于本单取证窗——恢复链完整、不影响 348 本单交付有效性。**D-1 记为过程违规留痕，不构成本单 FAIL**。

## 三、关键发现

1. **B2 是本次核心收紧点，实测成立**：外部写入者在场（并发写 `流转/x.md` + `05-台账.md`）并未成为 drill 自身写泄漏的豁免——B 场景 E4 仍 FAIL 且泄漏路径点名；仅外部写入者（C 场景）E4 同样 FAIL，证明 `_external_hb` 白名单零放宽；对照 A 场景干净沙箱 13/13 PASS，证明探针 harness 本身不误报。DS-QA-325 §三 接受条件②（外部写入者不得掩盖真缺陷）已被独立证实兑现。
2. **B1 修复点确证**：旧 `assertEqual(rc, 0, out[-800:])` 在 4159B 输出下会截掉 162 字取证（`tail800_has_marker=false`），新 `gate_window` 从门表头截取 1987B 窗口，门名 + 该行取证完整保留且不爆量。
3. **B3 归因不静默、不放宽**：瞬态外部写入者重跑通过时附「环境无效-外部写入者命中」标记（非静默 PASS）；持续 E4 FAIL 用尽 3 次仍 FAIL 并附全量指纹；非 E4 失败立即返回不重跑，不掩盖真缺陷；harness 已接入 `M6DiagnosticKeepTest._run` 真实路径（非仅孤立单测）。
4. **B6 四重一致**：patch 未在工作区被旁路修改，基线+patch 产物与工作区逐字节相同，判据以 patch MD5 为界成立。
5. **D-1 过程违规已闭环**：撞窗属实但恢复链完整（QA-328 报告落盘 → patch 重放 → mtime 稳定 → 本复核全绿），不构成本单 FAIL；已按派单 §二 B8 独立登记。

## 四、裁定

**结论：PASS（无保留意见）**

- B1–B8 全部成立；必做项 B1/B2/B3/B4 均以复核方独立构造探针或独立重跑验证，未采信 PM/dev 自述。
- 无新增 D 项需升级；D-1（dev 撞 QA-328 取证窗）已核属实并确认恢复链完整，按派单 §二 B8 登记为过程违规留痕，不影响本单交付有效性。
- 取证窗自证：窗口起 12:21:13 → 末 12:40:08，`流转/` 无本单探针写入；staged 区 0；沙箱仅 /tmp。
- R11.1 满足：本报告 mtime 晚于派单 12:04:33。

**D 项登记**：
- **D-1（dev 过程违规，已恢复）**：10:31–10:34 dev 在 QA-328 取证窗内写入在途文件，违反 PM-1493 §七 写动作时序约束；经 QA-328 报告落盘（10:49:56）+ patch 重放（10:50:09）+ 本复核 B4 全绿闭环，不升级、不构成本单 FAIL。
- **D-2（复核方自查）**：本会话全程只读实盘；证据仅写 `data/dsqa327/` 与 /tmp 沙箱；未写索引/台账/派单/粗评/纲领；staged 区 0；未判 gate、未代签。

*测试/质量（独立会话） · 2026-12-21 · DS-QA-327 · DS-DEV-348 R11 独立复评*
