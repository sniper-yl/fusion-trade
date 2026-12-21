---
task_id: DS-DEV-339
role: qa
---

# 回执 — DS-DEV-339（ENV_RE NameError 修复）

- **被复核单号**：DS-DEV-339（PM-1429 直接 apply 2 行修复）
- **复核单号**：DS-QA-316
- **复核人角色**：测试/质量（QA）
- **复核报告**：`虚拟团队/流转/复核报告-DS-QA-316-独立复核-DS-DEV-339-测试质量.md`
- **结论**：PASS
- **报告 mtime**：2026-12-17
- **修复内容**：`import re` + `_ENV_RE = re.compile(r"\A\${([A-Za-z_][A-Za-z0-9_]*)}\Z")`（2 行）
- **修复前影响**：zcode_app 适配器被 probe() NameError 静默跳过 → 全部角色链降级 fs_queue → wakeup 投递后无会话唤醒 → 全自动流转死锁
- **修复后**：zcode_app 正常进入链首，_expand() 7/7 行为正确，probe 返回 unknown 而非异常，247 全绿零新增红
- **台账回合**：QA-316
