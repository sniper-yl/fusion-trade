---
task_id: DS-QA-335
role: qa
---

# 回执 — DS-QA-335

- **复核单号**：DS-QA-335
- **被复核单号**：DS-DEV-354（#684，测试基础设施加固 D-3 + 收取侧 stage 比对 D-4）
- **复核人角色**：测试/质量（QA，独立 R11，非子代理）
- **复核报告**：`虚拟团队/流转/复核报告-DS-QA-335-独立复评-DS-DEV-354测试质量.md`
- **结论**：PASS（B1–B6 必做 5 项全过；全部数字独立重跑，未引用 PM 粗评数字）
- **报告 mtime**：2026-12-22
- **判据映射结论**：
  1. B1 根因复现：自建干净 worktree（`/tmp/qa335_wt`，不复用 dev/PM 树）不 apply patch 跑 `test_m6_346.py` → **6 failed / 13 passed / 70 subtests**，SUBFAILED 面 `state/zcode_app/{dev,de,pm,qa,ar}` 与 PM 粗评一致；`m6_e2e_drill.py:347` 类 B 实读**模块级** `V1_ROOT`（非 `Drill.root`）亲核确认 ✅
  2. B2 修复后双环境一致：同树 `git apply` rc=0 后跑双文件 → **18 passed / 75 subtests**；`status.json` 残留 = 0（哨兵 tearDown 精确清理）；主仓（有真实 status.json）同双文件亦 18 passed / 75 subtests，5 个真实 `state/zcode_app/*/status.json` **mtime 前后比对不变** ✅
  3. B3 判据未放宽：独立探针 11 条 F4 清单（台账/索引/流水/receipts/leak/req.jsonl/deliver.jsonl 等）`_external_hb` 全 False；`git diff` 证据：删除行 0、assert 21→21、skip 0→0；TRUE_POLLUTION 用例在位（test_b4_true_pollution_still_fails）✅
  4. B4 D-4 三态：独立构造（不复用 `test_ds_dev_354_stage.py`）① fm.stage=check 收于 stage=dev → ok=False + reason 前缀 `stage_mismatch:` 且不在 warnings；② 缺 stage → ok=True + `stage_missing:` warning；③ 相等 → 无新增；④ 同一 DONE（fm.stage=dev）stage='dev' 收 / stage='check' 拒 → 比较基准为**形参**，`infer_stage`/`done_receipt.py` 零改亲核 ✅
  5. B5 证伪归属：主仓全量 **8 failed / 407 passed / 89 subtests**；全部 8 例在 HEAD **不 apply patch** 的干净 worktree 复跑仍 failed（pre-existing，非 354 引入）✅
  6. B6 patch 双向：patch 仅 3 文件（v1bridge.py / test_m6_346.py / test_ds_dev_354_stage.py 新增），**无 data/ 无 config/agents.yaml** ✅
- **§六 三必答亲验**：① 本单不执行 `git add`/`commit`；② 基线 0ab4ea8（复核时 HEAD 已进至 f85cde0→5bd744d，为 PM 管道/台账/策略线结案提交，与 354 文件域零交集亲核）；③ 未涉及复权口径
- **非阻断注记（1 项）**：
  - PM-1526 粗评写「全量 3 failed」，QA 实测 **8 failed**；多出 5 例（`test_adapters.py::TestLoader::test_real_config_file_loads` 及 `test_zcode_adapters.py` 的 e5_deliver_accepted / e6_approval_signal / e6_session_not_found_permanent / hold_after_delivery×2 中的 5 项）——已全部独立证伪为 pre-existing（不 apply 亦红），不构成对 354 的否决，但 PM 侧「3 failed」数字与现工作区状态不符，建议 PM 下一回合核对全量红样本口径（含 e5/e6/hold 族与配置加载例）后再引用。
- **台账回合**：QA-335
- **入库声明**：本单不执行 `git add`/`commit`；代码与文档入库待本单 PASS 后由 PM 执行（patch 两文件 + 新增测试 + 交付件 + DONE + 复核单 + 复核报告 同批）
