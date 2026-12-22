---
task_id: DS-QA-332
stage: check
role: qa
---

# 完成回执：DS-QA-332（check 阶段，角色 qa · R11 独立复核）

- **复核对象**：DS-DEV-314（索引 #641，信号台账放开 confidence/trigger_factor 两列 + 全景页边界文案）
- **复核单**：`虚拟团队/流转/派单-DS-QA-332-独立复核-DS-DEV-314信号台账展示放开-测试质量.md`（19:36:02）
- **产出会话**：测试/质量（独立会话）——本回执由骨架投递 `DS-DEV-314`／阶段 `test` 的承接会话产出
- **结论**：**放行（PASS_WITH_CAVEAT）**——派单 §二 B1–B6 全部判据独立实测成立；**0 条阻断功能缺陷、0 条红线触碰**；C1–C8 逐条符合或明确不适用

## 复核报告（本会话产出·更正版）

`虚拟团队/流转/复核报告-DS-QA-332-DS-DEV-314信号台账展示放开-测试质量-更正版.md`

> **本报告为「更正版」，替代前版** `复核报告-DS-QA-332-DS-DEV-314信号台账展示放开-测试质量.md`（19:45:06，16,299B，并行 oneshot 会话 pid 3435400 落盘）。前版结论方向正确，但含两处与实测不符的记载（错引 boundary 串；必做 B4 以一条不存在的派单令为由免跑），故另起本文件更正，**不覆写前版签字**。更正清单见更正版 §七。

## 独立实测要点（全部数字由本会话实跑，不引用 PM 粗评 / 前版报告）

1. **B1 范围零越界**：`git diff --stat -- web/src` = **3 文件 / +5 −3**；`git status --short -- web/src` 仅 3 个 `M`；`git ls-files --others --exclude-standard -- web/src` 为空；patch 与工作区 diff `diff` 无差异、`git apply --check --reverse` rc=0。
2. **B2 展示层边界**：展示层 `position_suggestion` **零命中**（全 `web/src` 仅 `api.ts:334` 类型声明一行）；10 列列序实测 = 日期/代码-名称/方向/**置信度**/**触发因子**/依据-批次/信号价/现价/5日收益/结果，与派单一致；`:451` 注释 8→10 已改。
3. **B3 R1 纪律**：render 分支逐字核对（`v != null ? … : DSH` / `v ?? DSH`），`DSH` 于 `:14` 导入、定义在 `common/Proto.tsx:11`（`'—'`）；构造探针 null→`—`、0→`0.0%`（非 NaN）；残句 `grep -rn "不展示 IC" web/src/` **零命中**、构建产物同句 = 0；全仓残余引用全在治理 / 流程件，未改写（派单 §四 禁改）。
4. **B4 构建复现（必做，本版已实跑）**：`tsc --noEmit` **rc=0**；`vite build --outDir /tmp/qa332_dist --emptyOutDir` **rc=0**（24.03s）；产物 `index-BvC9ndmI.js` **2,349,557B** + `index-zyhyE8xQ.css` **18,567B**，与派单 / 交付件声明一致；**与开发交付时构建 `/tmp/dsdev314_dist/assets/` 逐字节相同**（MD5 `518ded5a…` / `3b36c221…`，`cmp` 无差异）；`web/dist/` mtime 构建前后保持 **2026-12-19 01:45** 未变。
5. **B5 文案逐字**：`copy.ts:303` = `本页不输出 score/rank/信号方向/买卖指令。`（= 派单 §三-④ / §二-5 逐字要求值）；`api.ts:325` 注释一致；三文件 MD5 + patch MD5 与交付件 §五 逐一对齐；patch 48 行 / 3,212B。
6. **B6 边界**：`web/server.py` 零改动；`api.ts` 仅注释行、类型声明零改动；staged 区空；`data/` 零写库（生产库仅 `mode=ro` 只读连接）；三必答 `sign_gate.validate_deliverable(..., role='DEV')` → `(True, [])`。

## 数据 / 指标 / 口径抽查（独立复算）

`signals` 表 **765 行全量**：`confidence` 非空 765/765、MIN=0.0 / MAX=1.0（0–1 浮点，与前端 `×100` 自洽）；`trigger_factor` 非空 765/765（`score_threshold` 750 / `no_threshold` 15）；`position_suggestion` 非空 765/765。**零填充零插值**。两列均为既有 `/api/signals` 字段，未新增计算管线（无 R4 双写风险）；DB 0–1 浮点 → 前端 `×100` + `toFixed(1)`，换算方向正确，无 0–100 二次错乘。

## 观察项（非阻断，转 PM）

- **O-1** `BacktestView.tsx:4` 文件头注释残留「信号台账 8列」（patch 范围外、纯注释）。
- **O-2（本版新发现）** `trigger_factor` 用 `v ?? DSH`，**空串 `''` 不落 DSH**（`??` 只兜 null/undefined）；库内 765 行无空串 → 当前无实际影响，建议后续单改 `v ? v : DSH`。置信度列 `v != null` 同理但 0 是合法值，不应兜 DSH。
- **O-3** 派单 §三-4 取号「QA-332」与台账 83702 行已占用回合冲突，前版实取 QA-338、本回执回合实取 **QA-339**（已 grep 确认未占用），请 PM 以 R7 注记更正派单件口径。
- **O-4** 骨架已将 DS-DEV-314 推进 `test-review`（映射「复核通过」）而索引 #641 仍「待复核」→ 骨架 hold（`state/hold/DS-DEV-314.md`，12:15:05Z）。**索引状态列属 PM 权限，本会话未改**。
- **O-5** 三文件仍为未提交工作区态，结案提交前禁 `git checkout` / `reset` / `clean web/src`。
- **O-6（本版新发现）** `copy.ts:300` 的 `PANORAMA` 常量在 `web/src/` 内**无 import 消费者**（`AppContext.tsx` 的 `SET_PANORAMA` 是同名 action type，无关），故该 boundary 文案当前无页面直接呈现；**不影响本单结论**（本单范围即改该文案，且残句确已清零），是否接入页面属产品面，请 PM 知悉。
- **O-7（本版新发现 · 转 PM）** 本会话新增 1 份 `流转/` 文件 → 只读自检 `scripts/doc_maintenance_check.py` 报「流转索引 WARN：登记 2541 / 实际 2542（差 +1）」。**本会话未重跑索引**：① 派单 §四 明令「❌ 改索引」；② `scripts/rebuild_flow_index.py` 整文件重写、当前另有并行会话在办（DS-DEV-353 / DS-QA-335 / DS-DEV-355），重跑会把他单在途文件扫入共享索引（违 AGENTS §八）。按 `纲领/08-文档维护机制.md` §五-动作 1，请 **PM 在本单结案提交前**重跑并核对登记数。
- **取证清理**：本会话构建取证在 `/tmp/qa332_dist/`（独立 outDir，未落 `data/`），按派单 §三-3 请 PM 结案时同批删除（开发侧 `/tmp/dsdev314_dist/` 同）。

## git / 入库声明

本会话**零 `git add` / `git commit` / `git push`**（只读复核），staged 区为空；**零写库**（生产库仅 `mode=ro`）；未判 gate、未签字、未结案。入库与结案提交归 PM。

**台账回合**：QA-339
