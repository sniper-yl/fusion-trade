---
task_id: SL-DE-141
role: qa
completed_at: 2026-12-06T21:30:00Z
---

# DONE：SL-DE-141（test，测试质量独立复核 PASS）

- 复核件：`虚拟团队/流转/复核报告-SL-QA-119-SL-DE-141-gdhq派生表增量刷新-测试质量.md`（2026-12-06 21:25 落盘，台账回合 SL-QA-119）
- 复核依据：交付 `交付-SL-DE-141-gdhq派生表增量刷新-数据工程.md`（SL-301）+ 粗评（SL-303）+ 派单（SL-301 预取）+ 复核单（本单）
- 运行实证（本回执时点复核）：刷新结果 71,212/MAX=12-04 窗口 32 行（10/17/5）；公式多重集对拍 value_diff=0（含 NaN↔NULL 归一）；既有行零改动（快照 ATTACH 逐行比对，1974 差异全为伪影：NaN/NULL、浮点精度、主键重复键）；登记对账 ratio NULL=9/|ratio|>5=0/filing<change=0；as_of 完整性 0 违例；源表 stock_gdhq_change 71,472/12-04 只读；dzjy 链 219,576/12-04 零触碰；写库仅 INSERT 32 行（INSERT INTO stock_gdhq_factor），db_snapshot 助手、md5 7a3c3323→8a34cb35、checkpoint TRUNCATE；data/slde141/ 7 件非零
- 核心 caveat：既有行对比 1974 行差异全为伪影（NaN/NULL、浮点精度、主键重复键），非真实数据差异；交付 §三-A③ 成立
- 本回执由测试/质量会话按 R11_SL-DE-141.md 指引落盘，结论 PASS（红线 0 · 约束 0 · CAVEAT 1 伪影差异已澄清）
