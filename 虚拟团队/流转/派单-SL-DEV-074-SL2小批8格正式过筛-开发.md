---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_dzjy_detail, stock_dzjy_factor, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, stock_zhaaban, stock_limit_up, stock_meta]
  external_source: ""
  workspace_paths: [scripts/sldev074_sb01_screen.py, tests/test_sldev074_sb01_screen.py]
  parallel_ok: false
---

# 派单：SL-DEV-074 · SL2-SB01 小批 8 格正式过筛（接 SL-2 管线执行 screen · m=739）

> **单号**：SL-DEV-074　**索引**：#5117　**台账回合**：SL-520
> **派发角色**：策略线守门人　**承接角色**：开发（DEV / dev，自流转票盘认领）
> **任务性质**：screen 执行单（**只读生产库 + 只写本地证据 `data/sldev074/`；不改冻结口径、不改 `data/trials_ledger.json`、不写库**；批后 731→739 由守门人在本单结案签字后执行）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-520，2027-01-02；由 #5117「暂缓」转「已派发」）**
> **R11**：适用（有代码改动）；交付、守门人受理与粗评 PASS 后**另取 `SL-QA-*` 号**独立派发（不预取）。
>
> **批准链**：用户 2027-01-02 微信交办（登记表 `SL-NEXT-SCREEN-074`，前置 SL-DE-157 已结案；SL-DE-157/SL-QA-176 已于 SL-519 结案）
> **预注册冻结（唯一口径源，不得改写）**：`虚拟团队/流转/预注册-SL2小批8格过筛冻结-守门人.md`（9,415 B / mtime 1798884421 / MD5 `2d36b31ea62b92c897a9bb56706bd9e2`）
> **冻结名册**：`虚拟团队/流转/附件-SL2小批8格预注册名册-守门人.json`（5,124 B / mtime 1798884443 / MD5 `705628364f6a6a082bc188209fe0d740`）
> **守门人 R3 裁定（SL-519，派本单前已明确）**：C-SB7 按 v1.0 冻结公式字面 `factor_value − premium_rate/100.0` 执行；因 `premium_rate` 实为小数口径，判 `scale_mismatch=True` **fail-closed、不计入通过格**，禁静默换公式、禁事后调参；若需启用须另开 v1.1 修订单（在任何 8 格 screen 试验格消耗之前）。

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep SL-DEV-074 虚拟团队/白名单.md` | 否（常规单） | 守门人 2027-01-02 |
| 读索引实行 | 策略线任务表 #5116/#5117/#5118 | #5116 SL-DE-157 **结案**、#5118 SL-QA-176 **结案**、#5117 本单原 **暂缓**；无同主题在办单 | 守门人 2027-01-02 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md`（SL-519） | 双单结案；R3 C-SB7 裁定选项 A；trials_ledger 731 不动 | 守门人 2027-01-02 |
| 读交付件/复核报告 mtime | `stat` 交付-SL-DE-157 / 复核报告-SL-QA-176 / 结案评审-SL-DE-157 | 1798886003 / 1798889599 / 1798892547；三源一致 | 守门人 2027-01-02 |
| 三源一致性确认 | 索引 / 台账 / 冻结件 / 交付件 | ☑ 一致（本回合同步落 SL-520） |
| 判据上限机检 | `dispatch_criteria_check.py <本件>` | ☑ 通过（阻塞判据 6 条，见 §三-A/§三-C） | 守门人 2027-01-02 |
| 冲突标注机检 | `conflict_check.py check <本件>` | ☑ 通过（writes_tables=[]，零写库） | 守门人 2027-01-02 |
| 指纹机检 | `fingerprint_check.py verify-dispatch --tid SL-DEV-074` | ☑ 通过（G-4 5/5 一致） | 守门人 2027-01-02 |

## 〇、G-4 冻结指纹（执行前逐行核对，不符即停手报守门人）

| # | 文件 | 大小 | mtime | MD5 |
|---|---|---|---|---|
| G-4-1 | `虚拟团队/流转/预注册-SL2小批8格过筛冻结-守门人.md` | 9,415 B | 1798884421 | `2d36b31ea62b92c897a9bb56706bd9e2` |
| G-4-2 | `虚拟团队/流转/附件-SL2小批8格预注册名册-守门人.json` | 5,124 B | 1798884443 | `705628364f6a6a082bc188209fe0d740` |
| G-4-3 | `data/trials_ledger.json` | 4,420 B | 1798850546 | `a54e73e851c27a8443de14319318d3f8`（`trial_cells=731`，本单**不得改**） |
| G-4-4 | `虚拟团队/流转/交付-SL-DE-157-SL2小批8格构造-数据工程.md` | 8,445 B | 1798886003 | `ec379925da6bee420db259e30f401557` |
| G-4-5 | `虚拟团队/流转/复核报告-SL-QA-176-独立复核-SL-DE-157-SL2小批8格构造-测试质量.md` | 8,747 B | 1798889599 | `be87d302ab998ad6faa93e7c9d43b853` |

## 一、任务范围（8 格接 SL-2 管线正式 screen；零写库、不改 ledger）

**交付物（3 件）**：
1. `scripts/sldev074_sb01_screen.py` —— 批次 `SL2-SB01` 8 格 screen 唯一入口（子命令 `calibrate` / `screen` / `verify`）：
   - 复用 `src/factors/sl2sb01_cells.py`（8 格构造器，**不得改**）、`src/factors/sl2_screen_engine.py` 与 `scripts/sldev069_panel_screen.py`（**不得改其冻结常量与既有子命令**）；参照 `scripts/sldev071_c1_screen.py` / `scripts/sldev073_sl4_screen.py` 风格。
   - 主判日历 = **2020+ 84 期**（PIT 调仓期），全史 204 期并列敏感性披露；`DATA_START=2019-09-01`；`H=5`；成本沿 SL-2 `cost_model`；等权不补零；`as_of`=次一交易日开盘进；方向按名册锁死、**`flip_allowed=false` 不得翻向、不降门槛**。
   - 冻结 `m_cum=731`、`m_batch=8`、`m=739`、`α_Bonf=0.05/739=6.765899864682003e-05`；154 披露 `m'=655`、`α'=7.633587786259542e-05`（两值均写全精度）；`combo_layer_cells=0`。
   - G1–G7 + Bonferroni 主判（G1 IC≥0.03 且 RankIC≥0.03；G2 ICIR_ann≥0.5；G3 |t_eff|≥2；G5 货币净收益含 A5 成本；G6 decay≥0.5；G7 相关门：近亲四格 C-SB1↔C-3b、C-SB3↔C-3a、C-SB4↔C-1、C-SB6↔C-2 `|ρ|>0.8` FAIL，四新轴格 C-SB2/C-SB5/C-SB7/C-SB8 输出 `corr_max` 诊断不设 0.8 硬门；G4 单调性诊断）。**decay 显式实算（1/5/10/20）与有效期计数**，样本不足判 `pending`，禁默认值 0.5。
   - 样本底 fail-closed：每格 84 期中 `included=1` 且窗内有效值票数 ≥50 的期数 ≥60；C-SB7 另须窗内有效大宗事件 ≥60；不足记 0、不放行、不降门槛凑数。
   - **C-SB7 按守门人 SL-519 R3 裁定选项 A 字面执行**：`factor_value − premium_rate/100.0`，报 `scale_mismatch=True`、fail-closed 不计入通过格；禁静默换公式。
   - **8 格逐格结果全报**（G1–G7、Bonferroni、通过/未过门槛/样本不足/fail-closed 逐格如实披露）；`0/8 通过` 亦为合法结论，禁剔除「难看」的格。
   - 只读 URI `file:...?mode=ro&immutable=1`；查询带日期范围/索引条件；无任何 INSERT/UPDATE/DELETE/DROP/ALTER；分钟线库不访问；产物落 `data/sldev074/`（只增不删，不进 git）。
2. `tests/test_sldev074_sb01_screen.py` —— 单测：冻结参数/m/α/方向锁死、8 格逐格全报零静默剔除、G7 近亲门与 corr_max 诊断、C-SB7 选项 A fail-closed、decay 显式实算禁默认 0.5、只读无写库语句。
3. `虚拟团队/流转/交付-SL-DEV-074-SL2小批8格正式过筛-开发.md` —— 交付件（首行 `# 交付：SL-DEV-074`、行首 `结论：`、三必答字面齐、`## Evidence Matrix` 七列含 `解释器` 行只写 `3.14.10`、evidence_gen 生成与 `--check` 通过）。

**明确不在本单范围**：改冻结件/名册/构造器；改 `data/trials_ledger.json`（守门人结案签字后 731→739）；组合层新试验（0 格）；写生产库；hm_map 身份修正。

## 二、冻结参数与验收命令清单

| 项 | 冻结值 |
|---|---|
| 批次 | `SL2-SB01` |
| 因子格 / 组合层 | 8（C-SB1..C-SB8，名册为准）/ 0 |
| `m_cum` / `m_batch` / `m` | 731 / 8 / **739** |
| `α_Bonf` | **6.765899864682003e-05**（154 披露 `m'=655`、`α'=7.633587786259542e-05`） |
| 方向 | C-SB1/C-SB4/C-SB5/C-SB7/C-SB8 `negative`；C-SB2/C-SB3/C-SB6 `positive`；全部 `flip_allowed=false` |
| 日历 | 主判 2020+ 84 期；全史 204 期并列披露；`DATA_START=2019-09-01`；H=5 |

**验收命令清单（验收亲跑；不得把输出重定向到 outbox evidence 路径）**：
1. `.venv/bin/python -V`（须 3.14.10）
2. `.venv/bin/python scripts/sldev074_sb01_screen.py calibrate`
3. `.venv/bin/python scripts/sldev074_sb01_screen.py screen --frozen-batch`
4. `.venv/bin/python -m pytest tests/test_sldev074_sb01_screen.py -q`
5. `.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression`
6. `.venv/bin/python scripts/evidence_gen.py --check <交付件>`
7. `.venv/bin/python scripts/interpreter_version_check.py <交付件>`
8. `md5sum data/trials_ledger.json`（须仍 `a54e73e851c27a8443de14319318d3f8`）

> 守门人粗评亲跑须把输出改写到独立目录 `虚拟团队/流转/_evidence/SL-5xx-SL-DEV-074-粗评亲跑/` 或在副本上跑，**禁覆写 `_queue/outbox/SL-DEV-074.1/evidence/` 已 seal 原字节**。

## 三、验收判据（阻塞判据 6 条）

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行）

- **A1（阻塞）**：冻结口径与夹具全过——G-4 5 行 size/mtime/MD5 全一致；`m=739`、`α_Bonf`、名册 8 行、PIT 日历与方向锁死一致；`calibrate` rc=0；`pytest` 全过；`sl1-regression` rc=0。
- **A2（阻塞）**：8 格 screen 逐格实跑与全量披露——主判 84 期 + 全史 204 期并列敏感性；逐格 G1–G7 与 Bonferroni 全披露，含未过门槛/样本不足/fail-closed 如实报告；`0/8 通过` 亦合法结论。
- **A3（阻塞）**：PIT 对拍与只读零写库——抽样 ≥500 信号行 `as_of_mismatch=0`；代码审计无写语句、只读 URI 有界查询；`data/trials_ledger.json` MD5 与 `trial_cells=731` 不变。
- **A4（阻塞）**：样本底/门槛/G7/decay 不降级——每格 inc≥50 期数 ≥60、C-SB7 事件 ≥60；不翻向不降门槛；G7 近亲四格 `|ρ|>0.8` FAIL、四新轴格 `corr_max` 诊断；decay 1/5/10/20 显式实算、不足判 `pending` 禁默认 0.5；C-SB7 按 R3 裁定选项 A `scale_mismatch=True` fail-closed 不计入通过格。
- **A5（阻塞）**：证据矩阵与确定性——`evidence_gen.py --check` rc=0、`interpreter_version_check` PASS 3.14.10；screen 同参二次实跑归一化后 MD5 一致；E1–E5 mtime/size/MD5 为真实值。
- **A6（阻塞）**：交付件形式与封盘——交付件首行 `# 交付：SL-DEV-074`、行首 `结论：`、三必答（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`）字面齐、`## Evidence Matrix` 七列含 `解释器` 行（版本只写 3.14.10）；patch `git apply --check` 全过；**禁预写 DONE**（只跑 `seal`）；`git add` 逐文件点名，禁 `git add .`/`-A`。

### §三-B 非阻塞观察项（R1–R3，记录不阻塞）

- **R1（非阻塞）**：全史 204 期敏感性单独成节，不混主判口径。
- **R2（非阻塞）**：原 SL-2 IS 窗 26 期 <60 的日历声明更正留痕（沿 SL-AR-044 §〇.2，非降门槛）。
- **R3（非阻塞）**：组合层 0 格不重复计格说明单独留痕。

### §三-C 判据分级表

| 判据 | 级别 | 摘要 |
|---|---|---|
| A1 | 阻塞 | 冻结口径 + calibrate/pytest/sl1-regression |
| A2 | 阻塞 | 8 格逐格 screen 与全量披露 |
| A3 | 阻塞 | PIT 对拍与只读零写库、ledger 731 不动 |
| A4 | 阻塞 | 样本底/门槛/G7/decay/C-SB7 选项 A |
| A5 | 阻塞 | 证据矩阵与确定性 |
| A6 | 阻塞 | 交付形式与封盘 |
| R1 | 非阻塞 | 204 期敏感性单独成节 |
| R2 | 非阻塞 | 26 期日历声明更正留痕 |
| R3 | 非阻塞 | 组合层 0 格说明 |

### 结论分级

- **PASS**：A1–A6 全 PASS → 进 R11 独立复核。
- **PASS_WITH_CAVEAT**：A1–A6 全 PASS、存在不影响结论的记录项。
- **FAIL**：任一 A 项不成立；fail-closed（不降门槛、不翻向、不改冻结口径）。

## 四、红线与约束（摘要，全文以 `纲领/04-红线与约束.md` 为准）

- R1 禁前视；R2 只读生产库（只读 URI、有界查询）；R3 复权口径唯一（禁第三套）；R4 数据资产只增不删；R6 禁改冻结口径/m/门槛/方向；R7 禁 `git add .`/`-A`；R11 交付后独立复核。
- `data/` 永不进 git；分钟线库禁全表扫；禁手写 DONE；禁改 `data/trials_ledger.json`；禁静默换 C-SB7 公式。

## 五、交付物清单（提交锁定）

| 交付物 | 路径 |
|---|---|
| screen 脚本 | `scripts/sldev074_sb01_screen.py` |
| 测试 | `tests/test_sldev074_sb01_screen.py` |
| 交付件 | `虚拟团队/流转/交付-SL-DEV-074-SL2小批8格正式过筛-开发.md` |
| 证据 | `data/sldev074/`（只增不删，不进 git） |
| patch | `git apply --check` 全过 |

## 六、Git 结案提交锁定四字段（模板 §十）

| 字段 | 值 |
|---|---|
| branch | `sldev074-sb01-screen` |
| 提交单位 | screen 脚本 + 测试 + 交付件 + patch（一批，逐文件点名 add） |
| 归属 | 开发（DEV-*） |
| 结案人 | 守门人（五步齐 `sign close --who gk`；结案后守门人写回 trials_ledger 731→739） |

---

*派单：策略线守门人 · 2027-01-02 · SL-520 · 批准链 SL-NEXT-SCREEN-074（用户 2027-01-02 微信交办）· 前置 SL-DE-157/SL-QA-176 已结案（SL-519）· R3 裁定选项 A*
