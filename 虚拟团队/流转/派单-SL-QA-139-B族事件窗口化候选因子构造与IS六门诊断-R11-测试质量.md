# 派单：SL-QA-139 · SL-DEV-059 B 族事件窗口化候选因子构造与 IS 六门诊断 · R11 独立复核

> **单号**：SL-QA-139（#5047，策略线）｜**被复核**：SL-DEV-059（#5046）
> **派发角色**：守门人（策略线）｜**承接角色**：测试/质量（真独立 R11 会话，非守门人/PM/开发/架构）
> **任务性质**：R11 独立复核（纯文档 + 只读数据，不写库、不判 gate、不签字、不 commit/push、不消耗 R3）
> **立单时间**：2026-12-23　**放行条件**：守门人粗评 SL-DEV-059 后放行执行（本件预先落盘，纠正 QA-137 C-3 / QA-138 C-1「无独立 R11 派单件」流程缺陷）
> **台账回合**：AR-130（预取登记）｜**报告名**：`复核报告-SL-QA-139-B族事件窗口化候选因子构造与IS六门诊断-测试质量.md`

---

## §一 判据（以原始派单 `派单-SL-DEV-059` §一~§三 + 交付件 + 守门人粗评必核项为准）

1. **预注册合规**：6 因子逐条与派单 §二 定义相等；无窗口搜索/阈值择优；Bonferroni(m=6)；R3 路径 (b)、未碰 OOS/未消耗 R3。
2. **30 日 as-of 窗口与 PIT**：窗口 `BETWEEN rb-29d AND rb`；**龙虎榜一律 `as_of` 入窗**（不得用 `trade_date`，2024+ 79.4% 为 T+1）；大宗/涨停用 `trade_date ≤ rb`；universe 一律 `universe_snapshot_pit`（`research_universe_v1_pit`）；禁 `universe_snapshot`。
3. **六因子独立重算**：≥3 因子手算抽核 + 全量独立复跑脚本至 `/tmp/slqa139r/`（隔离输出，生产零写）；CSV 逐字节相等、JSON 深层 diff 仅运行态三项；六门 G1–G7 与 Bonferroni(6) 逐项复算。
4. **窗口重叠/自相关诊断真实性**：独立核 t 值自相关说明、pre-2020/2020+ 分段、2026-11-02 `adj_factor` 15 码异常敏感性。
5. **零写库与禁改**：脚本 grep UPDATE/INSERT/DELETE/CREATE/to_sql/`--official` = 0；库与脚本 mtime 未变；`scripts/sldev057_pead_margin_is.py` MD5 `476cd4f0…` 未改；禁用表（`stock_lianban` / `stock_dzjy_factor` / 龙虎榜席位）零引用。
6. **patch 与 MD5**：五件 MD5 与交付 §七 逐字相等；patch 在基线 `f0811ad` 干净 worktree `git apply --check` rc=0；解出物 MD5 = 脚本 MD5；patch 域不含台账域。

## §二 报告格式（R11 硬要求）

首行 `# 复核报告：SL-QA-139 …`；含独立性声明 + 三必答（数据口径/复现口径/R3 声明）+ Evidence Matrix（E1–E5 七列）+ 逐判据实测 + 总评（PASS / PASS_WITH_CAVEAT / FAIL）+ CAVEAT 逐条编号。报告落 `虚拟团队/流转/`，台账自记 QA 回合（合规）。

---

*策略线守门人 · 2026-12-23 · AR-130 · SL-QA-139（SL-DEV-059 R11 独立复核派单，独立派单件落盘）*