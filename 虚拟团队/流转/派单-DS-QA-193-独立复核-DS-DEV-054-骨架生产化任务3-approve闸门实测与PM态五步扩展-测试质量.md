# 派单：DS-QA-193 · DS-DEV-054 独立复核（骨架任务3·approve 闸门实测 + PM 态五步扩展）

- 线别：系统线 · 角色：测试/质量 · 索引 #542 · 派发回合 PM-960
- 依据：PM-960 粗评 PASS（代码改动 sign_gate.py 新增 + orchestrator.py/three_read.py/config 修改，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DEV-054-骨架生产化任务3-approve闸门实测与PM态五步扩展-开发.md`（2026-12-03 17:26）+ `粗评-DS-DEV-054-骨架生产化任务3-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsdev054/`（5 件：e8 md5×2 + evidence_summary + live_output + live_test.sh）

## §一 复核范围

1. **E1 未签字推不过去（重点）**：`orchestrator.py` advance 在闸门态未 sign → **独立复现 hold=await_sign + 报警**（骨架不代签）；夹具单活体跑通
2. **E2 闸门三拒**：C1 无 who / C2 无 reason / C3 非闸门态（含已结案不可重复 sign）——独立复跑逐条拒收
3. **E3 --back-to 打回**：sign --back-to dev → 状态机确退 + history（who/reason/back_to）全量入——独立核
4. **E4 PM 五步映射（重点）**：`sign_gate.FLOW_CHAIN_MAP` ①~⑦ 对照 `纲领/01-状态与流程定义.md` §三 流程链**逐节点一致**（①派单→②执行→③受理→④粗评→⑤独立复核→⑥结案评审→⑦结案）；selfcheck 单测对照真 01 §三 原文
5. **E5 受理不过打回**：坏交付件（首行非「# 交付」/缺三必答）→ 受理检查不过 → 打回 dev
6. **E6 done_inbox 二元键 + 任务2 不回退**：键改 (单号,阶段)；**test_done_guard 单测在 46 项内全绿**（DONE 只校验语义未破）
7. **E7 既判豁免名单两向**：名单内 R11.1 倒挂 → 警告不 hold；名单外 → 照常 hold（`config/justified_exceptions.json` 空起步=从严）
8. **E8 权威三件 + 原型**：proto 4 件 mtime 早于派单；权威三件 md5 before/after 零变化
9. **单测独立复跑**：`python3 -m unittest test_sign_gate test_state_map test_done_guard`（46 项）
10. **取证时序**：交付 mtime 17:26:49 > 派单 13:46；三必答齐全

## §二 复核约束

- 只读连库/只读权威三件；活体复跑限 v1 内夹具（不碰真实索引）；**夹具单不入索引/台账**
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-960 · DS-QA-193 · DEV-054 独立复核*
