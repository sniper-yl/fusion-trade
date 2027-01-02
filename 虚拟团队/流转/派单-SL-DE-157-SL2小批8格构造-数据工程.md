---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_dzjy_detail, stock_dzjy_factor, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, stock_zhaaban, stock_limit_up, stock_meta]
  external_source: ""
  workspace_paths: [src/factors/sl2sb01_cells.py, scripts/slde157_sb01_probe.py, tests/test_slde157_sb01.py]
  parallel_ok: false
---

# 派单：SL-DE-157 · SL2-SB01 小批 8 格构造（批次 SL2-SB01 · 截面滚动窗 8 格）

> **单号**：SL-DE-157　**索引**：#5116　**台账回合**：SL-517
> **派发角色**：策略线守门人　**承接角色**：数据工程（DE / de，自流转票盘认领）
> **任务性质**：代码实现 + 构造/画像单（**只构造与画像，不跑 screen、不写库、不改 `data/trials_ledger.json`**；screen 由后续 SL-DEV-074 接管线执行，#5117 暂缓、前置本单结案）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-517，2027-01-02）**
> **R11**：适用（有代码改动）；本单交付、守门人受理与粗评 PASS 后**另取 `SL-QA-*` 号**独立派发（不预取）。
>
> **批准链**：用户 2027-01-02 微信交办（登记表 `SL-NEXT-PREREG-SMALLBATCH`，前置 SL-AR-044 已结案 SL-516，不需再等批准）
> **预注册冻结（唯一口径源，不得改写）**：`虚拟团队/流转/预注册-SL2小批8格过筛冻结-守门人.md`（9,415 B / mtime 1798884421 / MD5 `2d36b31ea62b92c897a9bb56706bd9e2`）
> **冻结名册**：`虚拟团队/流转/附件-SL2小批8格预注册名册-守门人.json`（5,124 B / mtime 1798884443 / MD5 `705628364f6a6a082bc188209fe0d740`）

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep SL-DE-157 虚拟团队/白名单.md` | 否（常规单） | 守门人 2027-01-02 |
| 读索引实行 | 策略线任务表尾部（#5114/#5115） | 均**结案**；无同主题在办单；新增 #5116 本单、#5117 SL-DEV-074 暂缓 | 守门人 2027-01-02 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md`（SL-516） | SL-516：SL-AR-044/SL-QA-175 结案；trials_ledger 731 不动 | 守门人 2027-01-02 |
| 三源一致性确认 | 索引 / 台账 / 冻结件 | ☑ 一致（新单同步落 SL-517） |
| 判据上限机检 | `dispatch_criteria_check.py <本件>` | ☑ 通过（阻塞判据 6/6，见 §三-A） | 守门人 2027-01-02 |
| 冲突标注机检 | `conflict_check.py check <本件>` | ☑ 通过（writes_tables=[]，零写库） | 守门人 2027-01-02 |
| 指纹机检 | `fingerprint_check.py verify-dispatch --tid SL-DE-157` | ☑ 通过（G-4 全对上） | 守门人 2027-01-02 |

## 〇、G-4 冻结指纹（执行前逐行核对，不符即停手报守门人）

| # | 文件 | 大小 | mtime | MD5 |
|---|---|---|---|---|
| G-4-1 | `虚拟团队/流转/预注册-SL2小批8格过筛冻结-守门人.md` | 9,415 B | 1798884421 | `2d36b31ea62b92c897a9bb56706bd9e2` |
| G-4-2 | `虚拟团队/流转/附件-SL2小批8格预注册名册-守门人.json` | 5,124 B | 1798884443 | `705628364f6a6a082bc188209fe0d740` |
| G-4-3 | `data/trials_ledger.json` | 4,420 B | 1798850546 | `a54e73e851c27a8443de14319318d3f8`（`trial_cells=731`，本单**不得改**） |
| G-4-4 | `虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` | 37,498 B | 1798876088 | `c7ac8ef4d04192d34adaf433d648cc90` |
| G-4-5 | `虚拟团队/流转/复核报告-SL-QA-175-独立复核-SL-AR-044-业界因子候选清单与去重排序-测试质量.md` | 12,416 B | 1798883930 | `b2e0815bf652dcf106333965b6dfa040` |

## 一、任务范围（只构造 + 画像；零写库）

**交付物（3 件）**：
1. `src/factors/sl2sb01_cells.py` —— 8 格构造器（纯函数、只读输入 DataFrame/连接；逐格实现名册 `formula` 列，**不得改公式**；字段尺度不符 fail-closed 报告，禁静默换公式）。
2. `scripts/slde157_sb01_probe.py` —— probe/画像（子命令式，参照 `scripts/slde156_lhb_seat_probe.py` / `scripts/sldev073_sl4_screen.py` 风格）：
   - `calibrate`：构造夹具自校（8 格端点、seat_uid 伪码 NULL/S0/northbound 排除、窗端边界、F 值域、大宗 `buyer_dept` 字面匹配、C-SB4 两表判重、C-SB7 尺度核）。
   - `probe`：主判日历（2020+ 84 期 PIT 调仓期）8 格画像：每期 `included=1` 有效值票数（≥50 计期）、inc≥50 期数（**每格 ≥60 fail-closed**）、C-SB7 事件数、F 分布；全史 204 期并列披露。
   - `pit-check`：抽样 ≥500 信号行实测 `as_of` == trade_calendar 次一交易日（`as_of_mismatch` 须 =0）。
   - **只读 URI `file:...?mode=ro&immutable=1`；查询带日期范围/索引条件；无任何 INSERT/UPDATE/DELETE/DROP/ALTER；分钟线库不访问。**
3. `tests/test_slde157_sb01.py` —— 8 格构造器单元测试（伪码 NULL、S0、northbound、窗端点、无事件不入集不补零、hm_map 禁入、C-SB6 字面匹配、C-SB7 尺度 fail-closed）。

**明确不在本单范围**：screen / IC / G1–G7 / 结论判定（SL-DEV-074）；`data/trials_ledger.json` 写回（守门人结案批后执行 731→739，delta 8）；hm_map 身份修正（另单）。

## 二、冻结参数（引自预注册 §四，执行方不得改）

| 项 | 冻结值 |
|---|---|
| 批次 | `SL2-SB01` |
| 因子格 | 8（C-SB1..C-SB8，名册为准）；组合层 0 |
| `m_cum` | 731（`data/trials_ledger.json` SL-513 写回后现值） |
| `m = m_cum + m_batch` | 739 |
| `α_Bonf = 0.05/m` | 6.765899864682003e-05（154 披露 `m'=655`、`α'=7.633587786259542e-05`） |
| 方向 | C-SB1/C-SB4/C-SB5/C-SB7/C-SB8 `negative`；C-SB2/C-SB3/C-SB6 `positive`；全部 `flip_allowed=false` |
| 评估日历 | 主判 2020+ 84 期；全史 204 期并列披露；`DATA_START=2019-09-01` |
| 样本底 | 每格 inc≥50 票期数 ≥60 fail-closed；C-SB7 事件 ≥60 |
| 锚 | `as_of`=次一交易日开盘进、H=5、成本沿 SL-2 `cost_model`、等权不补零 |

## 三、验收判据

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行；上限 6）

- **A1 构造夹具全过**：`.venv/bin/python scripts/slde157_sb01_probe.py calibrate` rc=0（8 格端点/排除规则/值域/判重/尺度核全过）；`.venv/bin/python -m pytest tests/test_slde157_sb01.py -q` 全过。
- **A2 PIT 对拍**：`.venv/bin/python scripts/slde157_sb01_probe.py pit-check` 输出 `as_of_mismatch=0`（抽样 ≥500 信号行对照 trade_calendar）；窗内行只用 `trade_date ≤ d` / `as_of ≤ d` 公开行（测试覆盖）。
- **A3 只读零写库 + 源表在位**：代码审计无写语句；probe 全程只读 URI；`stock_lhb_seat_history` / `stock_dzjy_detail` / `stock_tradability` / `stock_zhaaban` / `stock_limit_up` 行数/日期范围与 G-4-4 裁定件一致（有界查询核实）；`sl1-regression` 保留通过（`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` rc=0）。
- **A4 样本画像与前置门**：`.venv/bin/python scripts/slde157_sb01_probe.py probe` 输出 8 格主判日历期数画像与 C-SB7 事件数；每格 ≥60 判定落盘（**<60 如实标红 fail-closed，不降门槛凑数**）；全史 204 期并列披露。
- **A5 证据矩阵与确定性**：`.venv/bin/python scripts/evidence_gen.py --check`（或按单生成）通过；probe 同参二次实跑输出归一化后 MD5 一致（确定性）；E1–E5 mtime/size/MD5 为真实值。
- **A6 交付件形式与封盘**：交付件首行格式、三必答（数据口径声明/指标来源声明/未成交·未执行记录声明）、`## Evidence Matrix` 七列含 `解释器` 行（版本只写 3.14.10）、patch `git apply --check` 全过；**不得预写 DONE**（只跑 `seal`）；`git add` 逐文件点名，禁 `git add .`/`-A`。

### §三-B 非阻塞观察项（R1–R3，记录不阻塞）

- **R1（非阻塞）**：C-SB4 两表交集判重结果单独披露（不影响主判口径）。
- **R2（非阻塞）**：C-SB7 `factor_value` 供应商口径 as_of 覆盖率单独披露。
- **R3（非阻塞）**：全史 204 期敏感性并列输出单独成节，不混主判。

### 结论分级

- **PASS**：A1–A6 全 PASS，交付构造器 + probe + 测试 + 画像证据链 → 进 R11 独立复核。
- **PASS_WITH_CAVEAT**：A1–A6 全 PASS、存在不影响结论的记录项（如样本画像边界观察）。
- **FAIL**：任一 A 项不成立；fail-closed（不降门槛、不翻向、不改冻结口径）。

## 四、红线与约束（摘要，全文以 `纲领/04-红线与约束.md` 为准）

- R1 禁前视；R2 只读生产库（只读 URI）；R3 复权口径唯一（本批仅 C-SB2 用 `stock_daily.amount` 不涉复权，如需价格只作诊断用现库 `adj_factor`/`level_tag` 口径，禁第三套）；R4 数据资产只增不删；R6 禁改冻结口径/m/门槛；R7 禁 `git add .`/`-A`；R11 交付后独立复核。
- `data/` 永不进 git；分钟线库禁全表扫；**禁手写 DONE**；禁改 `data/trials_ledger.json`。

## 五、交付物清单（提交锁定）

| 交付物 | 路径 |
|---|---|
| 构造器 | `src/factors/sl2sb01_cells.py` |
| probe 脚本 | `scripts/slde157_sb01_probe.py` |
| 测试 | `tests/test_slde157_sb01.py` |
| 交付件 | `虚拟团队/流转/交付-SL-DE-157-SL2小批8格构造-数据工程.md` |
| 画像证据 | `data/slde157/`（probe/calibrate/pit-check/确定性输出；**只增不删**） |
| patch | `git apply --check` 全过 |

## 六、Git 结案提交锁定四字段（模板 §十）

| 字段 | 值 |
|---|---|
| branch | `slde157-sb01-construct` |
| 提交单位 | 构造器 + probe + 测试 + 交付件 + 证据（一批，逐文件点名 add） |
| 归属 | 数据工程（DE-*） |
| 结案人 | 守门人（五步齐 `sign close --who gk`） |

---

*派单：策略线守门人 · 2027-01-02 · SL-517 · 批准链 SL-NEXT-PREREG-SMALLBATCH（用户 2027-01-02 微信交办）· 前置 SL-AR-044 已结案*
