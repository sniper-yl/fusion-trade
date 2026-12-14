# 派单：DS-QA-301 · 独立复核 DS-DEV-326（O2 诊断路径 `--keep` KeyError 修复）

**派单方**：项目经理（PM）　**执行方**：测试质量（QA）
**单号**：DS-QA-301（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（诊断脚本修复 + 新增回归测试；不改核心、不写实盘）
**上游**：DS-DEV-326（#651，PM-1370 派单；交付 PASS 2026-12-14 14:28）
**PM 粗评结论**：PASS（`流转/粗评-DS-DEV-326-O2诊断路径keep-keyError修复-PM.md`，PM 独立 worktree 亲跑 E1–E8/R1–R4 全过）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-326-诊断演练脚本keep-root路径KeyError修复-开发.md` + `流转/DS-DEV-326.patch`（5,854 B / MD5 `97f7feda6851e23a4e96b1a195fa75ec`）+ patch 内 `orchestrator/v1/drill/m6_e2e_drill.py`（3+/3−）与 `orchestrator/v1/tests/test_m6_e2e_drill.py`（新增两例）。
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**；自行在独立 worktree（基线 `8b63280`）apply patch，独立复跑 E1–E8 + R1–R4，独立核查文件边界 MD5/patch 内容。
- **R11.1 独立性**：报告首屏三要素（复核单号 / 被复核单号 / 复核人角色）齐全；复核报告 mtime 必须晚于复核单与交付件；不复用 PM 粗评命令输出作为自己的证据。
- **不改写任何代码/派单/台账/索引/流水**；不写真实 state；不 commit / push。

## 二、独立实证要求（≥5 项，须附真实命令 + 输出）

1. patch `git apply --check` + `apply` rc、patch 内文件清单与 MD5、基线 commit；
2. `--keep --mode explode --repeat 3` 独立复跑 rc 与诊断打印（对比修复前 KeyError）；
3. 四模式（null/fs_queue/explode/fail-delivery）`--repeat 3` 独立复跑 13/13；
4. 新增测试 `python3 -m unittest -v tests.test_m6_e2e_drill` 两例，其中 R2 三类字段缺失覆盖须逐条指认；
5. `git diff 8b63280 -- wakeup.py 核心六文件 orchestrator.py proto adapters` 为空的独立实证；
6. 沙箱/实盘隔离自证（真实 `orchestrator/v1/state|tasks|sessions` 与 `虚拟团队/` 零写入）。

## 三、产出路径

- `虚拟团队/流转/复核报告-DS-QA-301-独立复核-DS-DEV-326-测试质量.md`（含 §六结论）
- 回执：`orchestrator/v1/sessions/qa/DONE_DS-DEV-301.md`（QA 会话产出后 PM 按此路径读取；不要把回执写错目录）
- 非 PM worktree 产出须同批导出到 PM 主仓 `虚拟团队/流转/`（未导出=未交付）。

## 四、结论分档

`PASS / PASS_WITH_CAVEAT / FAIL`；CAVEAT 须逐条附证据，不得把已消除的问题当作 CAVEAT 复述。

## 五、依据

DS-DEV-326 派单文件 §三-A/§三-B、粗评报告、`纲领/05-公共条款.md` §一（提示词见会话正文）、`纲领/01-状态与流程定义.md`（R11 位于独立复核环节）、`纲领/04-红线与约束.md` R11/R11.1。

> 📌 提示词见会话正文（公共条款 §一）。

*PM（本会话） · 2026-12-14 · DS-QA-301 派单 · R11 独立复核 DS-DEV-326*
