# 复核单：SL-QA-119 · SL-DE-141 gdhq 派生表增量刷新 · 独立复核

> **单号**：SL-QA-119（预取自 SL-DE-141 派单 §十 锁定）
> **复核对象**：交付-SL-DE-141-gdhq派生表增量刷新-数据工程（台账 SL-301）
> **委托角色**：策略线守门人　**执行角色**：测试/质量（R11 唯一合法产出者）
> **派单时点**：2026-12-06（粗评 SL-303 PASS 档① 后派单）

---

## 一、为什么派 R11

写库单（stock_gdhq_factor +32 行增量 INSERT），按 `纲领/05-公共条款.md` §四适用范围表「有代码改动/写库变更 → 必派」。守门人粗评为自查，**不采信为独立结论**。

## 二、复核范围（独立重跑，不采信交付自述）

1. **刷新结果独立复算**：gdhq_factor 71,212 / MAX=2026-12-04；窗口 10/17/5=32
2. **公式一致复核**：32 行五列（direction/strength_ratio/strength_amount/factor_value/as_of）多重集对拍 value_diff=0（含 NaN↔NULL 归一逻辑）
3. **既有行零改动复核**：≤12-01 既有 71,180 行写前快照逐行 equal=true
4. **登记对账复核**：ratio NULL 9 / \|ratio\|>5 0 / filing<change 0
5. **as_of 完整性复核**：全表 as_of=filing_date 0 违例
6. **隔离复核**：源表 stock_gdhq_change 零改动（71,472/12-04 只读）；dzjy 链零触碰（219,576/12-04）
7. **写库方式复核**：仅 INSERT，无 DELETE/DROP/REPLACE/UPDATE；db_snapshot 助手合规；md5 前后对照可解释；checkpoint(TRUNCATE)
8. **取证合规复核**：data/slde141/ 7 件非零

## 三、隔离要求

只读（mode=ro&immutable=1）；不跑刷新脚本写库路径；不 sudo；取证 `data/slqa119/`（不入 git）。

## 四、产出

`流转/复核报告-SL-QA-119-SL-DE-141-gdhq派生表增量刷新-测试质量.md`，首屏「产出会话：测试/质量」+ 复核对象 + 本复核单；mtime 晚于本复核单。

*策略线守门人 · 2026-12-06 · SL-303 · 派 R11 SL-QA-119（SL-DE-141 写库变更强制）*
