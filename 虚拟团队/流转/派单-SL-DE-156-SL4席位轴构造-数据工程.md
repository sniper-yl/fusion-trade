---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_lhb_hm_map, stock_lhb_seat_label_dict, stock_lhb_seat_alias, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar]
  external_source: ""
  workspace_paths: [src/factors/sl4_lhb_seat.py, scripts/slde156_lhb_seat_probe.py, tests/test_slde156_lhb_seat.py]
  parallel_ok: false
---

# 派单：SL-DE-156 · SL-4 龙虎榜席位轴构造（批次 SL2-SL4-01 · 事件型 2 格）

> **单号**：SL-DE-156　**索引**：#5110　**台账回合**：SL-509
> **派发角色**：策略线守门人　**承接角色**：数据工程（DE / de，自流转票盘认领）
> **任务性质**：代码实现 + 构造/画像单（**只构造与画像，不跑 screen、不写库、不改 `data/trials_ledger.json`**；screen 由后续 SL-DEV-073 接管线执行，#5111 暂缓、前置本单结案）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-509，2027-01-02）**
> **R11**：适用（有代码改动）；本单交付、守门人受理与粗评 PASS 后**另取 `SL-QA-*` 号**独立派发（不预取）。
>
> **批准链**：用户 2027-01-01 批准策略线顺序 SL-2 panel→C-1→C-2→SL-4（单功能串行；2027-01-01 23:52 确认不需再等批准；`config/approved_next_steps.json` `SL-NEXT-SL4`，前置 SL-DEV-072 已结案 SL-508）
> **预注册冻结（唯一口径源，不得改写）**：`虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md`（10,471 B / mtime 1798834098 / MD5 `f8e2c316a16ab4d4881376bcbee98987`）
> **冻结名册**：`虚拟团队/流转/附件-SL4-lhb席位轴预注册名册-守门人.json`（2,000 B / mtime 1798833953 / MD5 `566d9c56c7a208e0d32cf23b9715b2ea`）

---

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `echo y \| ./scripts/pre_dispatch_check.sh SL-DE-156` | 非白名单 | 守门人 / 2027-01-02 |
| 读索引实行 | 读 `00-任务闭环索引.md` 策略线任务表尾部（#5105–#5109） | #5105/#5106/#5107/#5108/#5109 均**结案**；策略线无同主题在办单；新增 #5110 本单、#5111 SL-DEV-073 暂缓（前置本单） | 守门人 / 2027-01-02 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md`（SL-508） | SL-508：SL-DEV-072/SL-QA-172 结案（`sign close --who gk`）；`trials_ledger 728→729` 已写回（3,780 B / `26f508a1…`，mtime 1798830985） | 守门人 / 2027-01-02 |
| 读两处交付件 mtime | `stat 预注册-SL4… 附件-SL4…` | SL-4 预注册冻结件 10,471 B / `f8e2c316…`（mtime 1798834098）、名册 2,000 B / `566d9c56…`（mtime 1798833953）均已落盘并冻结 | 守门人 / 2027-01-02 |
| 三源一致性确认 | 索引 / 台账 / 交付件 | ☑ 一致（新单同步落 SL-509） |
| 判据上限机检 | `.venv/bin/python scripts/dispatch_criteria_check.py <本件>` | ☑ 通过（阻塞判据 6/6，见 §三-A） | 守门人 / 2027-01-02 |
| 冲突标注机检 | `.venv/bin/python scripts/conflict_check.py check <本件>` | ☑ 通过（writes_tables=[]，零写库） | 守门人 / 2027-01-02 |
| 指纹机检 | `.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid SL-DE-156` | ☑ 通过（G-4 全对上） | 守门人 / 2027-01-02 |

## 〇、G-4 冻结指纹（执行前逐行核对，不符即停手报守门人）

| # | 文件 | 大小 | mtime | MD5 |
|---|---|---|---|---|
| G-4-1 | `虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md` | 10,471 B | 1798834098 | `f8e2c316a16ab4d4881376bcbee98987` |
| G-4-2 | `虚拟团队/流转/附件-SL4-lhb席位轴预注册名册-守门人.json` | 2,000 B | 1798833953 | `566d9c56c7a208e0d32cf23b9715b2ea` |
| G-4-3 | `data/trials_ledger.json` | 3,780 B | 1798830985 | `26f508a122be1084b29c74d600fc5660`（`trial_cells=729`，本单**不得改**） |
| G-4-4 | `虚拟团队/流转/交付-SL-AR-041-龙虎榜席位历史回补口径裁定-架构.md` | 20,723 B | 1798366909 | `257a7132c81902e75ff479d5bb4bcb4e` |
| G-4-5 | `虚拟团队/流转/交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md` | 24,697 B | 1798482219 | `015bd6615e5a0d339e70f5898953d97f` |
| G-4-6 | `虚拟团队/流转/顾问规格-策略线下一步-SL3止血SL2管线SL4席位轴-MUSE.md` | 6,059 B | 1798511933 | `619ff63e15720ed54903209d88c9bbfe` |

## 一、任务范围（只构造 + 画像；零写库）

**数据轴**：`stock_lhb_seat_history`（2,561,462 行 / 2005-01-19–2026-12-25 / 5,490 票；institution 278,155 行全 `seat_uid='S0'`；伪码行 8,484 条 `seat_uid` 为 NULL）。**身份类表仅诊断**：`stock_lhb_hm_map` / `stock_lhb_seat_label_dict` / `stock_lhb_seat_alias` 均为 2026-11-11 事后盘点，**禁用作史期身份源**（前视），只可输出对照统计，**不进主判、不计格**。

**交付物（3 件）**：
1. `src/factors/sl4_lhb_seat.py` —— 两格构造器（纯函数、只读输入 DataFrame/连接）：
   - `lhb_inst_net_ratio`（C-3a）：事件 = 该票在 e 上榜且 ≥1 行 `seat_type='institution'`；`F = (Σbuy_amt_inst − Σsell_amt_inst)/Σ(buy_amt+sell_amt)_all ∈ [−1,1]`。
   - `lhb_hotseat_follow`（C-3b）：热席位 = `seat_uid` 非 NULL 非 S0 且 trailing `[e−120 交易日, e−1]`（只用 `trade_date<e` 行）净买入上榜（`net_amt>0`）≥3 次；事件 = 该票在 e 上榜且 ≥1 买方行属热席位；`F = Σbuy_amt_hotseat/Σbuy_amt_all ∈ [0,1]`。
   - `seat_uid` 沿 SL-AR-041：`'S'+OPERATEDEPT_CODE`；institution 固定 `S0`；伪码 NULL 行不入热席位统计；禁姓名哈希。
2. `scripts/slde156_lhb_seat_probe.py` —— probe/画像（子命令式，参照 `scripts/sldev072_c2_screen.py` 风格）：
   - `calibrate`：构造夹具自校（端点、institution 识别、伪码排除、trailing 窗口边界、F 范围）。
   - `probe`：IS 窗口（2024-11-01~2026-11-20，DATA_START=2024-05-01）两格事件画像：有效事件数（PIT 过滤后）、事件分布、`F` 分布、样本底判定（**每格 ≥60，fail-closed 不降门槛**）。
   - `pit-check`：抽样 ≥500 事件行实测 `as_of` == trade_calendar 次一交易日（`as_of_mismatch` 计数，须 =0）。
   - **只读 URI `file:...?mode=ro&immutable=1`；查询带日期范围/索引条件；无任何 INSERT/UPDATE/DELETE/DROP/ALTER。**
3. `tests/test_slde156_lhb_seat.py` —— 构造器单元测试（含伪码 NULL、S0、两侧端点、无事件不入集、hm_map 不进主判）。

**明确不在本单范围**：screen / IC / 成本 / 结论判定（SL-DEV-073）；`data/trials_ledger.json` 写回（守门人结案批后执行 729→731）；hm_map 身份修正（另单）。

## 二、冻结参数（引自预注册 §四，执行方不得改）

| 项 | 冻结值 |
|---|---|
| 批次 | `SL2-SL4-01` |
| 因子格 | 2（`lhb_inst_net_ratio` + `lhb_hotseat_follow`）；组合层 0 |
| `m_cum` | 729（`data/trials_ledger.json` SL-508 结案写回后现值） |
| `m = m_cum + m_batch` | 731（`m_batch=2`） |
| `α_Bonf = 0.05/m` | 6.839945280437756e-05（154 披露 `m'=647`、`α'=7.727975270479135e-05`） |
| 方向 | 两格均 `positive`，`flip_allowed=false`，不得翻向 |
| 样本底 | 每格 IS 窗口有效事件 ≥60，fail-closed |
| 事件型口径 | 事件集等权、不补零、不强求全截面；`as_of`（次一交易日）开盘进、H=5 |
| 批后写回 | `trial_cells 729→731`（delta 2），守门人结案批后执行，**执行单不得改** |

## 三、验收判据

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行；上限 6）

- **A1 构造夹具全过**：`.venv/bin/python scripts/slde156_lhb_seat_probe.py calibrate` rc=0；事件定义、institution 只认 `seat_type='institution'`（S0）、热席位 trailing `[e−120 交易日, e−1]` 净买入 ≥3、伪码 NULL 与 S0 不入、`F∈[−1,1]/[0,1]`、无事件不入集不补零；`.venv/bin/python -m pytest tests/test_slde156_lhb_seat.py -q` 全过。
- **A2 PIT 对拍**：`.venv/bin/python scripts/slde156_lhb_seat_probe.py pit-check` 输出 `as_of_mismatch=0`（抽样 ≥500 事件行对照 trade_calendar）；热席位判定只用 `trade_date<e` 行（测试覆盖）。
- **A3 只读零写库 + 源表在位**：`readonly-assert`（如有）或代码审计无写语句；probe 全程只读 URI；`stock_lhb_seat_history` 行数/日期范围与 G-4-5 交付一致（有界查询核实）；`sl1-regression` 保留通过（`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` rc=0）。
- **A4 样本画像与前置门**：`.venv/bin/python scripts/slde156_lhb_seat_probe.py probe` 输出两格 IS 窗口有效事件数与分布；每格 ≥60 判定落盘（**<60 如实标红 fail-closed，不降门槛凑数**；本单交付画像与判定，不因样本不足改口径）。
- **A5 证据矩阵与确定性**：`.venv/bin/python scripts/evidence_gen.py --check`（或按单生成）通过；probe 同参二次实跑输出归一化后 MD5 一致（确定性）；E1–E5 mtime/size/MD5 为真实值。
- **A6 交付件形式与封盘**：交付件首行格式、三必答（数据口径声明/指标来源声明/未成交·未执行记录声明）、`## Evidence Matrix` 七列含 `解释器` 行（版本只写 3.14.10，命令用 `.venv/bin/python -V`）、patch 三路径 `git apply --check` 全过；**不得预写 DONE**（只跑 `seal`）；`git add` 逐文件点名，禁 `git add .`/`-A`。

### §三-B 非阻塞观察项（R1–R3，记录不阻塞）

- **R1（非阻塞）**：前视防护：`as_of` 字段抽样与 trade_calendar 逐一对照留证；hm_map 对照统计单独输出、不混入主判输入。
- **R2（非阻塞）**：同值披露：`α_Bonf` 与 154 披露 `α'` 同现时两值均写全精度。
- **R3（非阻塞）**：复权口径：本单不涉及复权；如 probe 需日线价格仅作诊断，用现库 `adj_factor`/`level_tag` 口径，禁引入第三套。

### 结论分级

- **PASS**：A1–A6 全 PASS，交付构造器 + probe + 测试 + 画像证据链 → 进 R11 独立复核。
- **PASS_WITH_CAVEAT**：A1–A6 全 PASS、存在不影响结论的记录项（如样本画像边界观察）。
- **FAIL**：任一 A 项不成立；fail-closed（不降门槛、不翻向、不改冻结口径）。

## 四、红线与约束（摘要，全文以 `纲领/04-红线与约束.md` 为准）

- R1 禁前视；R2 只读生产库（只读 URI）；R3 复权口径唯一（本单不触碰）；R4 数据资产只增不删；R6 禁改冻结口径/m/门槛；R7 禁 `git add .`/`-A`；R11 交付后独立复核。
- `data/` 永不进 git；分钟线库禁全表扫；**禁手写 DONE**；禁改 `data/trials_ledger.json`。

## 五、交付物清单（提交锁定）

| 交付物 | 路径 |
|---|---|
| 构造器 | `src/factors/sl4_lhb_seat.py` |
| probe 脚本 | `scripts/slde156_lhb_seat_probe.py` |
| 测试 | `tests/test_slde156_lhb_seat.py` |
| 交付件 | `虚拟团队/流转/交付-SL-DE-156-SL4席位轴构造-数据工程.md` |
| 画像证据 | `data/slde156/`（probe/calibrate/pit-check/确定性输出；**只增不删**） |
| patch | 三路径（base/worktree/主仓）`git apply --check` 全过 |

## 六、Git 结案提交锁定四字段（模板 §十）

| 字段 | 值 |
|---|---|
| branch | `slde156-sl4-seat-construct` |
| 提交单位 | 构造器 + probe + 测试 + 交付件 + 证据（一批，逐文件点名 add） |
| 归属 | 数据工程（DE-*） |
| 结案人 | 守门人（五步齐 `sign close --who gk`） |

---

*派单：策略线守门人 · 2027-01-02 · SL-509 · 批准链 SL-NEXT-SL4（用户 2027-01-01）· 前置 SL-DEV-072 已结案*
