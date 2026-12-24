---
task_id: DS-QA-344
stage: test
role: qa
status: done
---

# 回执 — DS-QA-344

- **复核单号**：DS-QA-344（索引 #705）
- **被复核单号**：DS-DEV-360（#704，自流转维护批次二 · M2–M6 + C-11/C-12/C-13/C-14/C-15）
- **复核人角色**：测试/质量（QA）· R11 独立复核（独立会话，不采信开发/PM 自述）
- **复核报告**：`虚拟团队/流转/复核报告-DS-QA-344-独立复核-DS-DEV-360维护批次二-测试质量.md`
- **结论**：**PASS_WITH_CAVEAT（接受）**
- **报告 mtime**：2026-12-24
- **交付件 MD5**：`5da6672afb90dcbef1612c62164745a0`
- **patch MD5**：`48a9574d61d874185f2f1adc160293c4`

## 判据结论（C1–C11）

| C | 判据 | 结论 |
|---|---|---|
| C1 | 三件齐+MD5+工作区一致性 | PASS |
| C2 | M2 data_copy_sweep | PASS_WITH_CAVEAT（print_plan 标签硬编码） |
| C3 | M3+C-11 stage_carryover | PASS |
| C4 | M4 K-1 禁改路径 | PASS_WITH_CAVEAT（交付称"已在位只补测"不实，实为本补丁新增） |
| C5 | M5 lease 校验 | PASS |
| C6 | M6 timed_out 流水 | PASS（判据路径口误：实落 _log/<date>.jsonl） |
| C7 | C-12 表头同义集合 | PASS |
| C8 | C-13 accept_prefixes | PASS |
| C9 | C-14 首行角色分流 | PASS |
| C10 | C-15 缺 repo-root fail-fast | PASS |
| C11 | 零越界+全量零回归 | PASS_WITH_CAVEAT（6 红为宿主/pytest 环境类） |

## 汇总

- 定向套件 `tests/test_dev360_fixes.py` **30/30 绿**；各 C 独立探针全过（自造沙箱/临时对象）。
- 无功能性缺陷、无零越界（补丁不含 wakeup.py / data/ 文件，7 文件工作区零漂移）。
- **4 项 CAVEAT**：① `data_copy_sweep.print_plan` 未超期标签硬编码 `KEEP_DAYS_DEFAULT`（删除逻辑正确）；② 交付 §六 "`qt._forbidden_domain_refs` 已在位只补测" 不实（基线 `e135dd5` 无此函数，实为本补丁新增；原始 M4 本就要求 seal 增一项）+ "4 类 grep" 实为 3 模式；③ C6 判据所述 `state/poll_events.jsonl` 实为 `<queue_root>/_log/<date>.jsonl`；④ 全量 485/491 绿，6 红（5 zcode_adapters 宿主不可用 + 1 缺 pytest）为环境态。
- 以上 CAVEAT 均不阻断合入；建议 PM 随 #704 结案批修正 C2 标签与 C4 交付描述。
