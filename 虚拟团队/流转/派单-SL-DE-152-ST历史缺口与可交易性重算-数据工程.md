# 派单：SL-DE-152 · SL-DE-149 遗留：`stock_st_history` sz.000078 ST 段缺口修补 + `stock_tradability` 受影响行重算 · 数据工程

> **单号**：SL-DE-152（#5079，策略线）｜**台账回合**：SL-414（本回合新立）
> **派发角色**：策略线守门人（本会话）｜**承接角色**：数据工程（SL-DE-* 段）
> **任务性质**：写库修补单（**授权 UPDATE `stock_st_history` 证据确凿的 ST 行 + 重算 `stock_tradability` 受影响行**；写前须 `scripts/db_snapshot.py` 快照；禁改 `stock_daily` / `trade_calendar`；不消耗 R3）
> **立单时间**：2026-12-29｜**优先级**：P1
> **依据**：`结案评审-SL-DE-149-停牌涨跌停可交易性推导表-守门人.md`（5,760 B / `537337b0fb75ca143bc94e726f2e05b9`）§三 CAVEAT-1；`复核报告-SL-QA-152-独立复核-SL-DE-149-停牌涨跌停可交易性推导表-测试质量.md`（13,487 B / `efb9ec372ae4bbc32e85271d00ecc8b6`）§四 ①
> **批准**：用户 2026-12-29「先把遗留问题派单解决」
> **R11**：适用（写库变更）；预取 SL-QA-157（#5082），待本单交付并粗评放行后落独立派单件
> **提示词**：见会话正文（本文件不内嵌提示词）

---

## §零 前置状态核实确认（派单前必填）

- [x] 白名单检查通过：非白名单任务（`grep SL-DE-152 虚拟团队/白名单.md` 无命中）
- [x] 索引实行已读：新单，本回合新增 #5079（原 SL 行全为结案，无同主题在办单）；`pre_dispatch_check SL-DE-152` 输出「索引中未找到该任务」符合新单预期，rc=0
- [x] 台账最新回合已读：SL-411（编号水位 SL-411 → 本回合 SL-414）
- [x] 交付件/报告 mtime 已读：QA-152 报告 13,487 B / `efb9ec372ae4bbc32e85271d00ecc8b6`；SL-DE-149 结案评审 5,760 B / `537337b0fb75ca143bc94e726f2e05b9`
- [x] 三源一致性确认：☑ 一致（索引 #5070「结案」/ 台账 SL-398、SL-401「结案」/ QA-152 报告与主仓同稿）
- [x] hm_map 专项核查：不涉及
- [x] 取件指纹机出机核（G-4）：`python3 scripts/fingerprint_check.py dump --tid SL-DE-152` → `outbox 无目录`（新单，无既有产物可取件）
- **派单人/时间**：策略线守门人（本会话）/ 2026-12-29

---

## §零-A 背景与前置（已定，勿重议）

- 前情：SL-DE-149（`stock_tradability` 停牌/涨跌停可交易性推导表）2026-12-28 结案（SL-398）。QA-152 R11 报告（13,487 B / `efb9ec372ae4bbc32e85271d00ecc8b6`）**实质发现** CAVEAT-1：上游 `stock_st_history` 缺 `sz.000078`（ST海王）ST 段，导致 `stock_tradability` 部分交易日按 10% 限幅误标（交付原备注「待 SL-1 口径裁定」；SL-AR-042 裁定未覆盖此数据缺口，本单收口）。
- 只读实测事实（2026-12-29 守门人复核）：
  - `stock_st_history` DDL：`(code TEXT NOT NULL, trade_date TEXT NOT NULL, is_st INTEGER NOT NULL, source_tag TEXT, PRIMARY KEY (code, trade_date))`；`source_tag` 两源：`baostock` 2,496,693 行（2024-11-04~2026-10-30）、`cninfo_period_derived` 8,169 行（2026-11-02~2026-12-25）。
  - `sz.000078` 2026-05-06~2026-10-30：`stock_st_history` 共 121 行全部 `is_st=0, source_tag='baostock'`（`stock_daily` 同区间 121 行）；2026-11-02 起 `cninfo_period_derived` 段 `is_st=1`（2026 年内 40 行）。
  - `stock_tradability` 现表 `sz.000078` 2026-05-06 行为 `limit_pct=0.10, is_limit_up=0, is_limit_down=0, tradable_buy=1, tradable_sell=1, st_known=1`；2026-11-10 行为 `limit_pct=0.05, is_limit_up=1, tradable_buy=0`（本地 ST 段内已正确）。
- QA-152 报告口径（须独立复核）：
  - baostock `isST` 对 `sz.000078` 该段标 **1**；审计件记 158 条差异（JSON 清单按 30 条截断，首 2026-05-06）。
  - 价格行为法独立验证：2026-05-06~2026-10-20 出现 **33 个精确 5% 涨跌停收盘日**（收盘价 == `round_half_up(昨收×1.05/0.95, 2)`，13 涨停 + 20 跌停；含 2026-05-06~05-26 连续 14 个交易日精确 5% 跌停）；证明该段实为 5% 限幅（ST）。
  - 下游影响：QA-152 报告口径计 **32 个交易日**（12 涨停 + 20 跌停；剔除已正确的 2026-11-10 行）在 `stock_tradability` 内为 10% 限幅、`is_limit_up/down=0`、`tradable_buy/sell=1`，与价格行为矛盾；按 ST 口径应为 5% 限幅、对应 `is_limit_up/down=1`、`tradable_buy/sell=0`。**受影响行数与日期以本单独立复算为准，须逐行列明。**

## §一 任务目标（要做成什么）

1. **根因核查（只读先行）**：核查 `stock_st_history` 表来源/入库逻辑与 `baostock` 源段为何对 `sz.000078` 标 `is_st=0`（是否同源口径/时间窗/字段取错/批量补录缺陷）；并做全量或分层排查，说明是否仅 `sz.000078` 一只受影响（若不能全量须写明方法学与抽样范围）。
2. **修补 `stock_st_history`**：依据「baostock `isST` 现行查询 + 价格行为」双证，UPDATE `sz.000078` 证据确凿的 ST 区间行（现 `is_st=0, source_tag='baostock'`）→ `is_st=1`（并在 `source_tag` 注明更正来源/保留可追溯性，取值在交付件写死）；起止边界逐日核定（不得只凭 33 个 5% 日外推造数）。**除该证据区间外，不碰其他代码/其他行。**
3. **重算 `stock_tradability`**：按原推导规则（`scripts/slde149_tradability.py` 的现行限幅/ST/涨跌停公式，不得引入第二套规则）重算 `sz.000078` 受影响行：`limit_pct=0.05`、`is_limit_up/down`、`tradable_buy/sell` 等派生字段；2026-11-10 等原已正确的 5% 行保持结果不变；其余全表行零改动。
4. **写库纪律**：写前 `scripts/db_snapshot.py` 快照（同目录同前缀，保留 N=2）；写库连接设置 30s busy timeout + bounded 重试；写后 `PRAGMA quick_check`/行数/指纹对拍；幂等重跑 0 diff；如适用写 `etl_run_log` 留痕。**不复制生产库文件**；临时副本只放 `/tmp/slde152/` 并结案同批删除。

## §二 前两次漏洞 → 本单针对性硬化

1. SL-DE-149 交付把 ST 缺口标「待 SL-1 口径裁定」但 SL-1 未覆盖 → 本单直接收口数据缺口，不再留「待裁定」尾巴；根因与受影响行必须独立复算。
2. 写库单历史教训（SL-DE-145 引证不实、写库需快照）→ 写前快照 + 前后指纹 + 全量对拍 + 幂等重跑四项为硬判据；所有数字绑定只读 SQL 实测。
3. G-4 手抄指纹教训 → 交付指纹由 `python3 scripts/fingerprint_check.py dump --tid SL-DE-152` 机出；Evidence Matrix 七列、mtime 纯整数、三必答三字段齐。

## §三 执行规格与约束

- 只读核查用 `file:...?mode=ro&immutable=1`；写库前必须先 `scripts/db_snapshot.py` 快照。
- 禁改 `stock_daily` / `trade_calendar` 现役行；禁改推导规则/阈值；禁改其他股票 ST 行（除双证齐全的同型缺陷，须先在交付单列证据并说明——**默认只修 `sz.000078`**）。
- 交付形态：`虚拟团队/流转/_queue/outbox/SL-DE-152.1/`：`交付-SL-DE-152-…md`（首行 `# 交付：SL-DE-152`）、Evidence Matrix（七列 E1–E5）、`evidence/`（只读证据、写前/写后对拍 JSON、指纹）、`patch-SL-DE-152-*.patch`（若改/增脚本）、`DONE_SL-DE-152.md`（stage=check / status=done / attempt=1）。
- 判据（逐条自检并附证据，≥8 条）：
  1. 根因有据：`stock_st_history` 来源/入库逻辑核查记录 + baostock `isST` 查询记录 + 价格行为 33 个 5% 日证据；是否仅一只受影响的范围说明。
  2. `stock_st_history` 修补：UPDATE 行数/日期范围/前后 `is_st` 与 `source_tag` 值/边界日逐日证据；与 baostock 对拍一致；无造数。
  3. `stock_tradability` 受影响行修正：逐行日期与前后值（`limit_pct`、`is_limit_up/down`、`tradable_buy/sell` 等）；与 5% 规则一致；原正确行（如 2026-11-10）结果不变。
  4. 零越界：除 `sz.000078` 目标行外，`stock_st_history` / `stock_tradability` 全表其余行零改动（行数/指纹/差异行清单证明）；`stock_daily`/`trade_calendar` 零改动。
  5. 写前快照存在（`scripts/db_snapshot.py` 输出路径/时间/大小）；写后 `quick_check` 通过；行数/指纹对拍。
  6. 幂等重跑 0 diff；写库脚本/命令可复现；无生产库文件复制。
  7. patch（若有脚本改动）空树 apply 通过、重建 MD5 一致；工作区无越界文件。
  8. Evidence Matrix 七列齐、mtime 纯整数、三必答三字段齐；`fingerprint_check.py dump --tid SL-DE-152` 入交付；回执 stage=check status=done。

### §三-B 反例门槛（不得留空，≥3 条，逐条实跑）

1. 对 2026-11-10 等本地 ST 段内已正确行（`limit_pct=0.05`）→ 重算前后逐字段比对 0 变化（不得被误改）。
2. 构造/取一只非 ST 对照股（如 `sh.600000`）同日 `stock_tradability` 行 → 重算前后 0 变化。
3. 重复执行同一写库步骤（幂等重跑）→ 第二次 0 diff；如重复 UPDATE 无新行变化。
4. 若某日期无法取得双证（baostock isST 与价格行为均无）→ 不得写入，标「未查证」并列入待核，不得猜。

- §四 结论分档：PASS / PASS_WITH_CAVEAT / FAIL（证据不全即 FAIL）。
- §五 交付要求：交付/证据/patch 放 `outbox/SL-DE-152.1/`，seal 机检 9/9；不写台账/索引（守门人统一记）。
- §六 红线：禁 `git add .` / `git add -A`（de 不得执行任何 `git add`/`git reset`/`git stash`/`git checkout --`，见 R7）；`data/` 永不进 git；不复制生产库；只推 gitea；不消耗 R3；越界即返工。

---

## R7 追加 · 2026-12-29 · 多 de 会话并行期硬约束（守门人）

1. **禁共享 git 索引操作**：不得执行 `git add` / `git add -N` / `git reset` / `git stash` / `git checkout --`；patch 用 `git diff --no-index /dev/null <file>` 等只读方式在 `/tmp` 生成。
2. **只写本单目录**：只写 `outbox/SL-DE-152.1/`、授权脚本与 `/tmp/slde152/`；不得触碰他单产物。
3. **台账/索引只有守门人写**：de 不写 `05-台账.md`、`00-任务闭环索引.md`、`01-任务变更流水.md`。
4. **写窗口串行**：快照与写入串行，不与同批其它 de 单的写库步骤重叠；外部源（baostock 如用）单线程 + 间隔 ≥1s，429/空页有界重试。
5. **交付件形式**：首行 `# 交付：SL-DE-152`；Evidence Matrix 七列；三必答三字段齐；回执 `DONE_SL-DE-152.md` 含 `task_id/stage/role/status` 四行（stage=check，禁写 done 作 stage）。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
- 线别：☑ 策略线（结案人=守门人）
- 判定依据：SL-* 单号 + 交付物属策略线数据质量遗留（上游 ST 数据缺口）；结案随守门人 SL 回合提交。

### ② 编号锁定
- 本单：SL-DE-152（#5079）；预取 R11：SL-QA-157（#5082）
- 锁定时点：2026-12-29（落笔前 grep 空号自检）

### ③ 结案判据（验收通过硬条件）
- [ ] 判据 1–8 全过（根因/ST 修补/tradability 重算/零越界/快照/幂等/patch/机检）
- [ ] R11 独立复核（SL-QA-157）PASS 或 PASS_WITH_CAVEAT 无阻断项
- [ ] 反例门槛 4 条实跑通过

### ④ 交付物边界
- 仅：`outbox/SL-DE-152.1/` 报告+证据+patch+DONE；授权写库 `stock_st_history`（sz.000078 双证区间）与 `stock_tradability`（受影响行）；授权改动/新增 `scripts/slde152_*.py`；不改 `stock_daily`/`trade_calendar`；`data/` 永不入 git；点名 add，禁 `git add .` / `git add -A`。

---

*策略线守门人（本会话） · 2026-12-29 · SL-414 · SL-DE-152 已派发*
