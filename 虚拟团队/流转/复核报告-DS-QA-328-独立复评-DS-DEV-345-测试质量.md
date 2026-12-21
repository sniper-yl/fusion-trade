# 复核报告 · DS-QA-328 · DS-DEV-345 R11 复评（判据 1 复验 + 交付完整性）· 测试质量

**产出会话**：测试/质量（独立会话；不判 gate / 不改索引·台账·流水·派单·粗评 / 不代签）
**复核对象**：DS-DEV-345（索引 #672，状态「待复核」）——对 DS-QA-323 的 FAIL 裁定走复验路径
**复核单**：`虚拟团队/流转/派单-DS-QA-328-独立复评-DS-DEV-345-测试质量.md`（mtime 2026-12-21 10:28:52）
**报告 mtime**：2026-12-21 10:48+（晚于复核单，满足 R11.1）
**基线**：`45a847d`（347 结案）+ `83511e0`（PM-1493 补入库 test_writeback.py 111 行）
**取证目录**：`data/dsqa328/`（12 轮全量 stdout 留痕 + md5 采样；`data/` 不进 git，结案同批删）

## 独立性声明

本报告全部数字与结论由复核方独立重跑得到：`env -i` 净环境全量 pytest **12 轮跨 4 个 cron tick**（每轮完整 stdout 落盘）、test_writeback.py 三方 md5 对拍（HEAD/工作区/基线+patch 产物）、E16 断言直读、history.jsonl `writeback_state` 计数与前后 md5 变化逐事件归因、345 文件最后变更 commit 逐文件核对、取证窗 mtime 首末采样。不采信 dev/PM 自述。

## 一、Evidence Matrix（命令 + 实测）

| 判据 | 命令（摘要） | 实测 | 结论 |
|---|---|---|---|
| **1 判据 1 复验（核心）** | `env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` ×12（r1 起 ≈10:31 → r12 毕 10:43:59，跨 10:30/10:35/10:40/10:45 四 tick），每轮完整 stdout 留 `data/dsqa328/b1_r$i.txt` | **10 绿 2 红；两红全部归因 DS-DEV-348 在途工作区（见 §二），345 范围零固有失败**：r1（10:32:09）2 failed = `test_m6_348.py::test_t3…`（`test_m6_348.py:179`，348 未入库新测试，mtime 10:31:10 落在窗口）+ `test_m6_e2e_drill.py::test_b1_e4_failure_message_keeps_gate_name`（348 新增测试，文件 mtime 10:32:12 落在窗口）；r3（10:34:21）1 failed = `test_explode_keep_diagnostic_no_keyerror`，**E4 FAIL 原因实锤为 348 的探针文件 `虚拟团队/流转/zz_m6348_probe_00a1ae2a.md` 流入对拍树**（完整门表可见——348 已修 `_gate_window`）；r9→r10 间 348 dev 收走文件（test_m6_348.py 删除、drill/test 恢复 HEAD 版，现测 `git diff --quiet` 双 CLEAN），r10–r12 三连绿 380/0 | ✅ **345 判据 1 成立**（字面 2 红非 345 缺陷，归因完整） |
| **2 交付完整性复验** | ① `git show 83511e0:…/test_writeback.py` = 工作区 = **基线 45a847d 实际 apply 345 patch 后产物**，三方 md5 全等 `94801975604f96f6eebf8eea149ae329`；patch 段 `+` 行计数 = **111**；② E16 直读：`test_e16_writeback_never_touches_real_history_jsonl`（:304）在位；③ `grep -c '"writeback_state"' state/history.jsonl` = **0** | 三方一致、E16 在位、测试零事件污染。唯「测试前后 history md5 不变」字面未达（见 D-2：变化全部为 cron tick `hold`/`hold_resolved` 追加，非测试写入） | ✅ PASS |
| **3 判据 2–7 沿用** | 逐文件 `git log -1 --format=%h -- <file>`：`writeback.py`/`test_render_state_views.py` 最后变更 = **99dae9d**（12-20 13:46，QA-323 实测时点之后零变更）；`scripts/render_state_views.py` 最后变更 99dae9d；`orchestrator.py` 最后变更 45a847d 但实测该 commit 仅触及 :161/:177（**347 归档段**），345 写回段（:892 附近）零触达；346/347 入库对 345 判据无依赖面（345 判据不涉 `_external_hb`/hold 归档行为） | **沿用声明成立**：QA-323 判据 2–7 的 PASS 结论对当前 HEAD 仍有效，无变更证据逐项在案 | ✅ 沿用成立 |
| **4 裁定** | 见 §三 | 按 QA-323 §五.1 自留路径走复验，判据 1 复验成立 + 补入库核销 → **解除 99dae9d 结论撤回**（漏带项已补且三方一致） | ✅ **PASS** |
| **5 卡片态处置** | 见 §四 | 推荐「前进式随结案同步」 | 方案已给 |
| **6 取证窗口自证** | 窗口 10:31:05–10:43:59；`find 虚拟团队/流转 -newermt 10:30 ! -newermt 10:45` → 仅 `待转发清单.md` mtime **10:30:00**（`_pending_digest.py` 每 30min 自动刷新 = 02:30 UTC，**在 r1 起跑之前**，非 PM 人工写入）；窗口内流转目录**零人工写入**，PM 承诺兑现自证成立 | ✅ 自证通过 |
| **7 红线核** | staged 区 **0 文件**；全程只读 + 证据仅写 `data/dsqa328/`（不进 git）；无 `git add .`/`-A`；不改代码/纲领/索引/台账/派单/粗评；不代签不判 gate | ✅ PASS |

## 二、关键发现

**① 两红轮归因 348 在途工作区（非 345、非 QA-325 时代 flaky）**：
- r1 失败的两个测试文件（`test_m6_348.py` 10:31:10 新建、`test_m6_e2e_drill.py` 10:32:12 修改）mtime 精确落在 r1 执行窗口（≈10:31:05–10:32:09）内，且 `test_m6_348.py` 从未入库（`git log --all` 零命中）——是 348 dev 会话的**在途开发文件**被我的全量收集跑到，其自身断言失败属 348 开发中状态，与 345 无关。
- r3 失败门 E4 的变更集 = `zz_m6348_probe_00a1ae2a.md`（348 dev 的并发写入者探针文件）流入 `虚拟团队/流转/` 对拍树——**这正是 QA-325 §三.1 登记的已知限制（外部写入者流入 E4 对拍集）在 348 开发期间的现场显形**，且因 348 已修断言窗口，本次门名与指纹直接可命名（完整门表在 `b1_r3.txt`）。
- r9→r10 之间 348 dev 收走全部在途文件（现测工作区双 CLEAN、流转目录无 348 patch/交付件），r10–r12 回到 380/0 三连绿——归因链闭合。

**② 348 dev 违反 PM-1493 B8 修订条款（登记 D-1）**：台账 PM-1493 明载「B8 修订：写动作待 DS-QA-328 报告落盘后，此前只做只读设计与 /tmp 沙箱实验，禁在真实 root 连跑全量」，但 348 dev 在取证窗内（10:31–10:32）向真实工作区写入/修改测试文件、探针文件落入 `虚拟团队/流转/`。不影响 345 判定，但 PM 须向 348 线提示（否则 QA-327 复评 348 时同类互扰会再现）。

**③ QA-323 判据 1 的原始 FAIL 样本已不复现**：QA-323 时 `test_explode_keep_diagnostic_no_keyerror` 因 346 前版 E4 白名单缺口的固有 flaky 失败；346 v4（`_external_hb` 动态归类）+ 347（hold 同名覆盖）入库后，12 轮中该测试仅在 348 探针污染下失败一次（外因），345/346/347 范围零固有失败。

## 三、总裁定：**PASS**

按 QA-323 §五.1 自留路径复验成立：判据 1 复验 345 范围零固有失败（两红轮外因归因完整）、判据 2 补入库三方一致、判据 3–7 沿用有证。**解除 99dae9d 结论撤回**——其「入库缺 test_writeback.py」缺陷已由 83511e0 补正并实测三方 md5 一致，QA-323 判据 2–7 的 PASS 结论恢复有效。

**345 进入结案链的条件**：无附加条件（无 caveat）。PM 可直接走结案评审；结案 commit 须包含 83511e0 已入库的 test_writeback.py 与 99dae9d 已入库的其余 345 文件（现均在工作区 CLEAN 态）。

## 四、345 卡片态处置方案（判据 5，只给方案不改文件）

现状：`tasks/done/DS-DEV-345.json` `state=done`（`sync_from_index[结案]` 不可逆、闸门 3 拒 `--back-to`）vs 索引 #672「待复核」。

**推荐：前进式随结案同步**——本 R11 裁定 PASS 后，PM 将索引 #672 推进「复核通过→结案」，卡片 done 态与索引结案态在结案点自然对齐。
- 不选「另单解锁」：解锁用于回退场景，本单是前进方向，解锁反而制造第二套状态迁移先例。
- 不选「保持现状」：矛盾会持续触发 advance 的 index_regress 检测（345 每 tick hold→resolve 循环即此症状，PM-1488 已实证），结案同步后循环自然停。
- **对状态机权威源的影响：零**——骨架卡（权威源）已是 done，索引是镜像；本方案让镜像追认权威，不反向改卡。

## 五、D 项登记

- **D-1（348 撞取证窗）**：348 dev 在 QA-328 取证窗（10:31–10:34）向真实工作区写入在途测试（test_m6_348.py / test_m6_e2e_drill.py 修改）且探针文件 `zz_m6348_probe_*` 落入流转目录，违反 PM-1493 B8 修订条款；致 r1/r3 两红轮。文件现已全部撤离（工作区双 CLEAN）。建议 PM 提示 348 线：QA-327 复评前勿在复核窗内留真实工作区在途文件。
- **D-2（判据 2 字面口径）**：派单「测试前后 history.jsonl md5 不变」字面未达（7957dafe…→ff81a642…），实测变化全部为 cron tick 的 `hold`/`hold_resolved` 事件追加（345 drift 循环 + 318 hold，02:25Z–02:35Z 逐条可数）；条款意图（测试零污染）由 `writeback_state` 计数 **0** + 事件类型归因实证。判 PASS 不改。
- **D-3（r3 同名单复现说明）**：r3 失败测试名与 QA-323 判据 1 原样本相同（`test_explode_keep_diagnostic_no_keyerror`），但根因不同（348 探针流入 vs 346 前版白名单缺口），且断言消息已是 348 修复后的完整门表版——恰证 QA-325 已知限制显形 + 348 归因功能生效。
- **D-4（复核方自查）**：本会话全程只读实盘；证据仅写 `data/dsqa328/`；未创建 /tmp 沙箱；staged 区 0 文件；X-CRON 污染计数 0。

*测试/质量 · 2026-12-21 · DS-QA-328 · DS-DEV-345 R11 复评*
