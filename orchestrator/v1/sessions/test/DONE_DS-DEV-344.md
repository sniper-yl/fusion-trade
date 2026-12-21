---
task_id: DS-DEV-344
stage: test
role: qa
---
# DONE · DS-DEV-344 · 三读回退棘轮主语排除修复（test 段回执）

- R11 复核单：派单-DS-QA-322-DS-DEV-344-三读回退棘轮修复-R11独立复核-测试质量.md（#671 待复核）
- R11 报告：虚拟团队/流转/复核报告-DS-QA-322-独立复核-DS-DEV-344-测试质量.md
- 结论：PASS（判据 1–7 全过；D-1/D-2/D-3 登记值与实测不符，不涉代码缺陷；D-4/D-5 无关/已闭环）
- 时序：PENDING 登记 22:44:16（epoch 1797739456）→ DONE 回执 mtime 2026-12-20 13:2x，晚于 PENDING，满足受理时序
- 关键实测：
  - patch 双向 `--check` 通过（工作区 rc=0；f9ba9b8 正向 rc=0）
  - 标准 pytest 361 passed / 14 subtests（纯净隔离 339 = 基线 324 + 本单 15）
  - 15 例全过 / 4 subtests；棘轮不倒退
  - 真实台账三形态：SL-330 rollback=False；DEV-086 PM-1183 唯一 True；344 [F,F,T,T,F,F]
  - 越界仅 three_read.py +121/−5，未动 345 现场/索引/流水/纲领/data
  - 红线 R11/R11.1 过，其余不适用
- 登记项：D-1 patch md5 52979480…→a8e18026…；D-2 pytest 360→361；D-3 交付 md5 0ad380ad70e1…→74d9…；D-4 根 pytest INTERNALERROR（data/dsqa155 未跟踪脚本）；D-5 S6–S12 无定义（未构造）
