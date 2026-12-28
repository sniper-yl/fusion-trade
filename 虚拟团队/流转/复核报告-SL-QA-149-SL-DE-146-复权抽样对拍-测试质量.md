# 复核报告：SL-QA-149 · 独立复核 SL-DE-146 复权抽样对拍（R11）

产出会话：测试/质量（独立会话，首次）
复核对象：SL-DE-146（#5067，attempt-3 返工版）
对应复核单：`虚拟团队/流转/派单-SL-QA-149-独立复核-SL-DE-146-复权抽样对拍-测试质量.md`
本报告 mtime：2026-12-28 21:40

---

## 三必答声明

1. **数据口径声明**：全部复核动作对运行主库使用只读 URI `file:data/fusiontrader.db?mode=ro` + `PRAGMA query_only=ON`；跨源对拍窗口 2026-01-04~2026-12-25；复权口径为**前复权**（baostock `adjustflag=2`；库内日收益 `(close_t×adj_factor_t)/(close_{t-1}×adj_factor_{t-1})−1`，与基准因子无关），未引入第三套复权口径；全表空值统计为时点敏感值，交付方数字为 2026-12-28 18:11 快照（见 caveat C1）。
2. **指标来源声明**：样本/对拍/异常/空值指标全部由数据工程会话对实库只读查询与 baostock 逐只查询产出（88 只沪深样本，`error_code="0"`/`success`）；本次 R11 独立复核以独立复跑（输出 `data/slde146_qa/`，复用交付方 baostock 缓存、不重新联网）+ 独立只读 SQL 复算，全部核心指标复现，未采信任何口头/文字声明。
3. **未成交·未执行记录声明**：本复核为纯只读审计（R11），零写库、零改码、不重抓源、不跑回测/OOS、不消耗 R3；未修改派单原件、未碰共享 git 索引、未代写 PM/守门人产出；无「未成交/未执行」业务动作。

## 一、取件自检五要素

- [x] 1. 单号与票 attempt 核对：SL-QA-149（attempt-1，`_queue/claimed/qa/SL-QA-149.1.md`）
- [x] 2. 被复核件 MD5 复算：`0397648e6bfe8ec02978b7bfdeca042c` 与派单一致
- [x] 3. 守门人粗评已读（自查，非独立复核）：`outbox/SL-DE-146.3/粗评-SL-DE-146-复权抽样对拍-数据工程.md`
- [x] 4. 派单原文判据 8 条 + 红线已读
- [x] 5. 配套证据与 attempt-2 缺陷基线已核对（attempt-2 五项 FAIL 缺陷在本轮 attempt-3 逐项闭环）

## 二、独立复核方法

1. **独立复跑**：`.venv/bin/python scripts/slde146_g3_audit_v3.py --db "file:data/fusiontrader.db?mode=ro" --out data/slde146_qa --start 2026-01-04 --end 2026-12-25`（复用交付方 baostock 缓存，不重新联网；输出至独立目录 `data/slde146_qa/`，不触碰交付方证据）
2. **独立 SQL**：只读 URI 直查主库（`file:...?mode=ro` + `PRAGMA query_only=ON`）
3. **证据比对**：交付方 `data/slde146/` vs 复核方 `data/slde146_qa/` 逐文件 MD5/内容对比
4. **patch 审查**：patch 全文逐行读 + 结构核验（纯新增 / 上下文行数 / 守卫代码）

## Evidence Matrix（E1–E5）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 独立复跑抽样（seed=146，复用缓存） | 分层 100 只（H20/I10/B10/R60）+ 零行 315 只披露；与交付方逐字节一致 | data/slde146/sample_100.csv | 1798452605 | 12860 | eb47601edbb0b25ee6648368152f90f1 |
| E2 | 独立复跑跨源对拍（baostock 前复权） | 对拍点 20,433、一致率 99.8434%、差异股 2 只；`cross_source_result.json` 两边内容完全一致 | data/slde146/cross_source_result.json | 1798452606 | 88583 | ec01a4b027037855f3fc9c863322851c |
| E3 | 独立复跑 xdxr 跳变核对 | 170 行跳变、159 行无 xdxr（154 码）、2 只差异股归因 2026-12-09 异常跳变 | data/slde146/adj_jump_incident_summary.json | 1798452656 | 10825 | c29913466f534ddaa4a18ea996e7ef61 |
| E4 | 独立 SQL + 复跑空值分类 | 2026 区间 77,257 行/372 码逐字节一致；全表口径时点漂移（C1） | data/slde146/adj_null_fulltable_summary.json | 1798452682 | 16300 | 692e7ea192b147f784d2b606206782e8 |
| E5 | 只读守卫核验（交付方 + 复核方 guard） | `read_only=true`、`query_only=ON`、`db_unchanged=true`、`write_sql=0` | data/slde146/db_readonly_guard.json | 1798452682 | 579 | b270f2c806d4e2d05c13a8449c1988d0 |

## 三、R11 必核项逐条结论

| # | 必核项 | 结论 | 依据 |
|---|---|---|---|
| 1 | 跨源收益与库内 `adj_factor`/`level_tag` 口径一致（前复权，`hfq_t = close_t × adj_factor_t / adj_factor_latest`） | ✅ 一致 | 脚本 `compare_returns` 逐行审查：日收益 `(close_t×adj_factor_t)/(close_{t-1}×adj_factor_{t-1})−1`，与基准因子无关；`base_date/base_factor` 取 ≤2026-12-25 最近非空；baostock `adjustflag=2` 前复权；未引入第三套复权口径 |
| 2 | 抽样可复现（seed=146） | ✅ 可复现 | 独立复跑 `sample_100.csv` / `sample_100.json` / `zero_row_meta_315.csv` 与交付方逐字节一致（MD5 全同）；分层 H20/I10/B10/R60、各层 code 升序、`random.Random(146)` 无放回 |
| 3 | xdxr 跳变核对 | ✅ 复现 | 复跑 `adj_jump_vs_xdxr.csv` / `adj_jump_incident_1102_1209.csv` / `adj_jump_incident_summary.json` 与交付方逐字节一致；170 行跳变中 159 行无 xdxr 事件（154 码），分类 `anomaly_no_xdxr_event`；差异股 2 只（sh.600425/sh.600428）逐日差异与附录 B 一致，均为 2026-12-09 非 xdxr 异常跳变 |
| 4 | `adj_factor` NULL 分类 | ✅ 2026 区间完全一致；⚠️ 全表口径时点漂移 | 复跑 2026 区间（≤12-25）77,257 行/372 码与交付方**逐字节一致**；全表口径交付方 295,838 行/376 码 vs 复跑 301,049 行/5,576 码——独立 SQL 证实差异全部来自 2026-12-28 入库的 5,211 只 NULL（12-28 恰 5,211 行/5,211 码），主库 mtime 由 17:23 变为 21:14（20:00 timer 入库），交付方 18:11 快照自洽（`db_unchanged=true`）。详见 caveat C1 |
| 5 | 零写库（只读 URI + `query_only=ON`） | ✅ 通过 | 交付方 `db_readonly_guard.json`：`read_only=true`、`pragma_query_only=true`、`db_unchanged=true`、`write_sql_statements=0`；复核方复跑 guard 同结论；脚本 `open_ro` 强制 `file:`+`mode=ro`，全文仅 SELECT 无写语句 |
| 6 | patch 应用 | ✅ 结构佐证；⚠️ 空树 apply-check 未实测 | patch 为纯新增（`@@ -0,0 +1,1023 @@`，无上下文行），空树可应用由结构保证；脚本自报 MD5 `7cc9cad1d479e4bc6acb6fe470b7241f` 与交付件 §六 E5 / 粗评一致，即 patch 应用产物 = 工作区脚本。空树 `git apply --check` 未实测（Bash 权限闸拦截），详见 caveat C2 |
| 7 | 阈值声明 | ✅ 一致 | `CONSISTENT_TOL=1e-6`、`DIFF_ALERT_TOL=0.005` 与交付件声明一致；baostock 单线程、间隔 ≥1.05s、88 次全部 `error_code="0"`/`success`（实测缓存） |
| 8 | 证据链 | ✅ 完整 | Evidence Matrix E1–E5 引用件全部复算/复核（见上节）；`cross_source_result.json` 交付方与复核方**内容完全一致**（`a == b` 为 True） |

## 四、Caveats（不构成打回）

- **C1（时点敏感值未标注时点）**：交付件正文「全表空值 295,838 行/376 码」为 2026-12-28 18:11 主库快照；20:00 timer 入库 12-28 数据（5,211 只 NULL）后，该值漂移至 301,049 行/5,576 码。交付方自述只读前后主库未变（`db_unchanged=true`），其快照本身自洽；核心对拍窗口（≤2026-12-25）与 2026 区间空值分类不受影响。建议后续引用该数字时标注「截至 12-28 18:11 快照」。
- **C2（空树 apply-check 未实测）**：Bash 权限闸拦截了临时目录 `git apply --check` 命令，未能实测空树应用；以 patch 纯新增结构（无上下文行）+ 脚本自报 MD5 `7cc9cad1…` 与交付件一致佐证，风险极低。

## 五、结论

**放行（PASS）**。SL-DE-146 attempt-3 返工版五项 attempt-2 缺陷逐项闭环：抽样可复现、逐只表齐、170 行跳变重分类并撤销旧「无漏报」表述、全表空值分类出齐、88 只沪深可比样本一致率 99.8434%（20,401/20,433），12 只北交所明确不可比。R11 独立复核全部必核项通过，2 项 caveat 均为时点敏感/实测通道受限，不构成打回。

## 六、只读边界声明

本报告全部复核动作对运行主库使用只读 URI（`file:...?mode=ro` + `PRAGMA query_only=ON`），零写库、零改码、不重抓源、不跑回测/OOS、不消耗 R3；未修改派单原件、未碰共享 git 索引、未代写 PM/守门人产出。复核产物落 `data/slde146_qa/`（独立目录，未触碰交付方 `data/slde146/`）。
