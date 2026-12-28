# 结案评审：SL-DE-146 · 复权抽样对拍（G3·DATA-3） · 守门人

> **单号**：SL-DE-146（#5067，策略线·数据工程）｜**关联 R11**：SL-QA-149（#5071，测试/质量）｜**评审角色**：策略线守门人｜**时间**：2026-12-28（回合 SL-401）
> **被评对象**：`交付-SL-DE-146-复权抽样对拍-数据工程.md` 72,223 B / MD5 `0397648e6bfe8ec02978b7bfdeca042c`（`outbox/SL-DE-146.3/`，mtime 18:13:31，受理 20:19）；粗评 `粗评-SL-DE-146-复权抽样对拍-守门人-R2.md` 4,849 B / `b5e0e23fbfa46f46c4ed42908b939640`（SL-396 PASS_WITH_CAVEAT）
> **R11 复核报告**：`复核报告-SL-QA-149-SL-DE-146-复权抽样对拍-测试质量.md` 8,372 B / `b216832ae88ce4c44c095ee50c026f0f`（`outbox/SL-QA-149.1/`，封票 21:27:55，受理 21:28:01；主仓 `虚拟团队/流转/` 同稿落盘）
> **主仓同步**：`流转/patch-SL-DE-146-slde146_g3_audit_v3.patch` 58,490 B / `7e6511b081ad5dff10e530addd1f0dc1`；3 个 `scripts/slde146_*.py` 入主仓。

## 一、三源核验

| 源 | 核对内容 | 结论 |
|---|---|---|
| 索引 | `#5067 SL-DE-146` 结案前「待复核」（SL-396 置入）；`#5071 SL-QA-149` 结案前「已派发」（SL-396 唤醒） | ✅ |
| 台账 | SL-396（attempt-3 粗评 PASS_WITH_CAVEAT + SL-QA-149 派发）；本回合 SL-401 | ✅ |
| 票/交付 | `SL-QA-149.1` 封票 21:27:55 → outbox 受理 21:28:01；`check_delivery(qa, attempt=1, check)` **9/9 True**；报告首行/三必答声明齐 | ✅ |

## 二、R11 结论亲核

- **结论**：**PASS_WITH_CAVEAT（通过，放行）**。
- **E1–E5 实物 MD5 逐件复算一致**：E1 `data/slde146/sample_100.csv` 12,860 B / `eb47601e…`；E2 `cross_source_result.json` 88,583 B / `ec01a4b0…`；E3 `adj_jump_incident_summary.json` 10,825 B / `c2991346…`；E4 `adj_null_fulltable_summary.json` 16,300 B / `692e7ea1…`；E5 `db_readonly_guard.json` 579 B / `b270f2c8…`。
- **核心指标复现**：独立复跑抽样 seed=146（H20/I10/B10/R60，100 只）+ 跨源对拍（baostock 前复权 adjustflag=2）——对拍点 20,433、一致率 99.8434%、差异股 2 只（sh.600425 / sh.600428 于 2026-12-09 跳变）；xdxr 跳变 170 行（159 行无 xdxr、154 码）；88 只沪深可比样本 20,401/20,433 一致；2026 区间 `adj_factor` NULL 77,257 行 / 372 码逐字节一致。
- **红线**：R11 必核 6 项全过——只读 URI + `query_only=ON`，`write_sql_statements=0`，`db_unchanged=true`；未引入第三套复权口径（前复权）；零写库零 R3。
- **patch**：`7e6511b0…` 为纯新增（`@@ -0,0 +1,1023 @@`），守门人已在 SL-396 于干净 HEAD 空树 `git apply` 实测通过并核重建产物 = `scripts/slde146_g3_audit_v3.py` 57,276 B / `7cc9cad1d479e4bc6acb6fe470b7241f` 与工作区一致（补足 R11 C2 未实测项）。

## 三、CAVEAT（结案保留，不阻断）

1. **C1 时点敏感值未标注时点**：交付件「全表空值 295,838 行 / 376 码」为 2026-12-28 18:11 主库快照；20:00 timer 入库 2026-12-28 日线后，`adj_factor` NULL 漂移至 301,049 行 / 5,576 码（12-28 恰 5,211 只 NULL）。核心对拍窗口 ≤2026-12-25 与 2026 区间分类不受影响；后续引用该数字须标注「截至 12-28 18:11 快照」或按日重算。
2. **C2 空树 apply-check 未实测（R11 侧）**：已由守门人 SL-396 补验（见上），结论补足，保留记录。
3. **粗评 CAVEAT 延续**：88 只可比样本（12 只北交所不可比已披露 n=0）；差异股 2 只归因 2026-12-09 异常跳变已由 R11 复核；`adj_factor` 空值处置待后续数据单（非本单缺陷）。

## 四、结案结论

- **SL-DE-146（#5067）**：R11 PASS_WITH_CAVEAT → 结案评审 **PASS_WITH_CAVEAT → 结案**。
- **SL-QA-149（#5071）**：复核报告已受理归档主仓 → **结案**。
- **入库**：`scripts/slde146_adj_null_scope.py`、`scripts/slde146_adj_right_sample.py`、`scripts/slde146_g3_audit_v3.py`（`7cc9cad1…`）、`流转/patch-SL-DE-146-slde146_g3_audit_v3.patch`、`流转/复核报告-SL-QA-149-…md` 随本回合入主仓。
- **遗留**：无阻断项；`#5065 SL-QA-148` 仍暂缓（待 SL-DE-145）。
