---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_lhb_hm_map, stock_lhb_seat_label_dict, stock_lhb_seat_alias, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, factor_validation_results, custom_factor_registry]
  external_source: ""
  workspace_paths: [scripts/sldev073_sl4_screen.py]
  parallel_ok: false
---

# 派单：SL-DEV-073 · SL-4 席位轴接 SL-2 管线执行 screen（批次 SL2-SL4-01 · 事件型 2 格）

> **单号**：SL-DEV-073　**索引**：#5111　**台账回合**：SL-511
> **派发角色**：策略线守门人　**承接角色**：开发（DEV / dev，自流转票盘认领）
> **任务性质**：事件型 IS 检验执行单（**接 SL-2 管线执行 screen，只读零写库**；构造已由 SL-DE-156 结案交付，本单不重造）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-511，2027-01-02）**
> **R11**：适用（有代码改动 + 检验执行）；本单交付、守门人受理与粗评 PASS 后**另取 `SL-QA-*` 号**独立派发（不预取）。
>
> **批准链**：用户 2027-01-01 批准策略线顺序（SL-2 panel→C-1→C-2→SL-4，单功能串行；2027-01-01 23:52 确认不需再等批准；`config/approved_next_steps.json` `SL-NEXT-SL4`，已 dispatched → SL-DE-156 已结案 SL-511）
> **前置**：SL-DE-156（#5110，SL-4 席位轴构造）已结案（SL-511）；构造器 `src/factors/sl4_lhb_seat.py` + probe `scripts/slde156_lhb_seat_probe.py` 已交付
> **预注册冻结（唯一口径源，不得改写）**：`虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md`（10,471 B / MD5 `f8e2c316a16ab4d4881376bcbee98987`）
> **冻结名册**：`虚拟团队/流转/附件-SL4-lhb席位轴预注册名册-守门人.json`（2,000 B / MD5 `566d9c56c7a208e0d32cf23b9715b2ea`）

---

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `echo y \| ./scripts/pre_dispatch_check.sh SL-DEV-073` | 非白名单 | 守门人 / 2027-01-02 |
| 读索引实行 | 读 `00-任务闭环索引.md` 策略线任务表尾部（#5108–#5112） | #5110 SL-DE-156、#5112 SL-QA-173 均**结案**；#5111 本单原「暂缓」→ 本回改「已派发」 | 守门人 / 2027-01-02 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md`（SL-511） | SL-511：SL-DE-156/SL-QA-173 结案（`sign close --who gk`），R11 PASS_WITH_CAVEAT 阻塞 0；`trials_ledger` 729 未动（构造单未消耗试验格） | 守门人 / 2027-01-02 |
| 读交付件 mtime | `stat 预注册-SL4… 交付-SL-DE-156…` | 预注册 10,471 B / `f8e2c316…`（mtime 1798834098）、名册 2,000 B / `566d9c56…`、交付-SL-DE-156 6,821 B / `d0e973b8…`（mtime 1798837054） | 守门人 / 2027-01-02 |
| 三源一致性确认 | 索引 / 台账 / 交付件 | ☑ 一致（新单同步落 SL-511） |
| 判据上限机检 | `.venv/bin/python scripts/dispatch_criteria_check.py <本件>` | ☑ 通过（阻塞判据 6/6，见 §三-A） | 守门人 / 2027-01-02 |
| 冲突标注机检 | `.venv/bin/python scripts/conflict_check.py check <本件>` | ☑ 通过（writes_tables=[]，零写库） | 守门人 / 2027-01-02 |
| 指纹机检 | `.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid SL-DEV-073` | ☑ 通过（G-4 全对上） | 守门人 / 2027-01-02 |

## 〇、G-4 冻结指纹（执行前逐行核对，不符即停手报守门人）

| # | 文件 | 大小 | mtime | MD5 |
|---|---|---|---|---|
| G-4-1 | `虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md` | 10,471 B | 1798834098 | `f8e2c316a16ab4d4881376bcbee98987` |
| G-4-2 | `虚拟团队/流转/附件-SL4-lhb席位轴预注册名册-守门人.json` | 2,000 B | 1798833953 | `566d9c56c7a208e0d32cf23b9715b2ea` |
| G-4-3 | `data/trials_ledger.json` | 3,780 B | 1798830985 | `26f508a122be1084b29c74d600fc5660`（`trial_cells=729`，本单**不得改**） |
| G-4-4 | `虚拟团队/流转/交付-SL-DE-156-SL4席位轴构造-数据工程.md` | 6,821 B | 1798837054 | `d0e973b8b8f1378ebcdbcbcbc225993a` |
| G-4-5 | `src/factors/sl4_lhb_seat.py` | 6,211 B | 1798837296 | `2119abf89c126f1254103e3f14c4e8b2` |
| G-4-6 | `scripts/slde156_lhb_seat_probe.py` | 18,035 B | 1798837296 | `ba68616698d05ccd3b886864289230a2` |
| G-4-7 | `虚拟团队/流转/复核报告-SL-QA-173-独立复核-SL-DE-156-SL4席位轴构造-测试质量.md` | 11,467 B | 1798839623 | `4d6e74df640f324244fd7d871e11a56e` |

## 一、任务范围（接 SL-2 管线执行 screen，只读零写库）

**数据轴**：`stock_lhb_seat_history`（2,561,462 行 / 2005-01-19–2026-12-25）。**事件型检验口径（预注册 §三，单独口径，冻结）**：每格各自的事件集，每事件 (code, e) 一个观测、等权；**不做全截面补零、不要求每日有值**；事件日 e 收盘后信号可得 → `as_of`（次一交易日）开盘进、持有 5 交易日（H=5，与 SL-2 `fwd_5d_hfq` 锚一致）；成本走 SL-2 `cost_model`。

**复用已有**：`src/factors/sl4_lhb_seat.py`（两格构造器）、`scripts/slde156_lhb_seat_probe.py`（probe/pit-check 已过）、`src/factors/sl2_screen_engine.py`（冻结机核/只读连接/指标）、`scripts/sldev069_panel_screen.py`（`sl1-regression`）。

**交付物（3 件）**：
1. `scripts/sldev073_sl4_screen.py` —— screen 执行脚本（子命令 `calibrate` / `screen`；核冻结件 MD5、名册 MD5、批次名 `SL2-SL4-01`、`m=731`、`α_Bonf=6.839945280437756e-05`、名册恰 2 行、因子 id `lhb_inst_net_ratio`/`lhb_hotseat_follow`、方向 `positive`/`flip_allowed=false`；任一不符 fail-closed）。
2. `tests/test_sldev073_sl4.py` —— screen 单测（冻结机核、事件集口径、G1–G7 判定、α 披露、确定性）。
3. 交付件 + 证据（`data/sldev073/`，只增不删）+ patch 三路径。

**明确不在本单范围**：`data/trials_ledger.json` 写回（守门人结案批后执行 729→731）；改构造器/改冻结口径；重造因子；hm_map 身份修正。

## 二、冻结参数（引自预注册 §四，执行方不得改）

| 项 | 冻结值 |
|---|---|
| 批次 | `SL2-SL4-01` |
| 因子格 | 2（`lhb_inst_net_ratio` + `lhb_hotseat_follow`）；组合层 0 |
| `m_cum` | 729（`data/trials_ledger.json` 现值） |
| `m = m_cum + m_batch` | 731（`m_batch=2`） |
| `α_Bonf = 0.05/m` | 6.839945280437756e-05（154 披露 `m'=647`、`α'=7.727975270479135e-05`） |
| 方向 | 两格均 `positive`，`flip_allowed=false`，不得翻向 |
| 样本底 | 每格 IS 窗口有效事件 ≥60，fail-closed |
| 检验窗 | IS `2024-11-01 ~ 2026-11-20`，`DATA_START=2024-05-01`，H=5 |
| 门 | G1–G7 + Bonferroni 主判（预注册 §五，不得降门槛） |
| 批后写回 | `trial_cells 729→731`（delta 2），守门人结案批后执行，**执行单不得改** |

## 三、验收判据

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行；上限 6）

- **A1（阻塞）**：校准先行——`sl1-regression` 仍 `all_match=true`；`calibrate` 全过（冻结机核、事件集口径、G1–G7 判定、α 披露、确定性）。
  - 命令：`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression`（rc=0，`all_match=true`）
  - 命令：`.venv/bin/python scripts/sldev073_sl4_screen.py calibrate`（rc=0）
- **A2（阻塞）**：两格实跑与冻结口径——`screen` 按冻结参数实跑 rc=0，输出恰 2 格；JSON 固化 `m_cum=729`、`combo_layer_cells=0`、`m_batch=2`、`m=731`、`alpha_bonf=6.839945280437756e-05`、`m_prime=647`、`alpha_sensitivity_ex84=7.727975270479135e-05`、名册恰 2 行、方向 `positive`/`flip_allowed=false`。
  - 命令：`.venv/bin/python scripts/sldev073_sl4_screen.py screen --frozen-batch SL2-SL4-01`
- **A3（阻塞）**：只读零写库 + 源表在位——只读 URI `file:...?mode=ro&immutable=1`；无 INSERT/UPDATE/DELETE/DROP/ALTER；`stock_lhb_seat_history` 有界查询（按日期范围/索引条件，禁全表扫）；`pit-check` 复跑 `as_of_mismatch=0`。
  - 命令：`.venv/bin/python scripts/slde156_lhb_seat_probe.py pit-check`
- **A4（阻塞）**：样本量前置门——probe 输出两格 IS 窗口有效事件数（10437/17318，均 ≥60 放行）；JSON 留痕；<60 标红 fail-closed 不进入 screen。
  - 命令：`.venv/bin/python scripts/slde156_lhb_seat_probe.py probe`（有界只读）
- **A5（阻塞）**：证据矩阵与确定性——证据矩阵由 `scripts/evidence_gen.py` 实跑验收命令清单生成（七列表头、含「解释器」行、MD5/mtime/size 与实物一致，`--check` 通过）；同参数 `screen` 再跑一次，归一化 JSON MD5 一致。
  - 命令：`.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/交付-SL-DEV-073-SL4席位轴screen执行-开发.md`
- **A6（阻塞）**：交付件形式与封盘——首行格式、三必答（数据口径声明/指标来源声明/未成交·未执行记录声明）、`## Evidence Matrix` 七列含 `解释器` 行（版本只写 3.14.10，命令用 `.venv/bin/python -V`）、patch 三路径 `git apply --check` 全过；**不得预写 DONE**（只跑 `seal`）；`git add` 逐文件点名。

### §三-B 非阻塞观察项（R1–R3，记录不阻塞）

- **R1（非阻塞）**：前视防护：hm_map/label_dict/alias 不进主判；`as_of` 抽样对拍留证。
- **R2（非阻塞）**：同值披露：`α_Bonf` 与 154 披露 `α'` 两值均写全精度。
- **R3（非阻塞）**：复权口径：本单沿用现库 `adj_factor`/`level_tag`，禁引入第三套。

### 结论分级

- **PASS**：A1–A6 全 PASS，screen 出结论（G1–G7 + Bonferroni 主判）→ 进 R11 独立复核。
- **PASS_WITH_CAVEAT**：A1–A6 全 PASS、存在不影响结论的记录项。
- **FAIL**：任一 A 项不成立；fail-closed（不降门槛、不翻向、不改冻结口径）。

## 四、红线与约束（摘要，全文以 `纲领/04-红线与约束.md` 为准）

- R1 禁前视；R2 只读生产库（只读 URI）；R3 复权口径唯一；R6 禁改冻结口径/m/门槛；R7 禁 `git add .`/`-A`；R11 交付后独立复核。
- `data/` 永不进 git；分钟线库禁全表扫；**禁手写 DONE**；禁改 `data/trials_ledger.json`。

## 五、交付物清单（提交锁定）

| 交付物 | 路径 |
|---|---|
| screen 脚本 | `scripts/sldev073_sl4_screen.py` |
| 测试 | `tests/test_sldev073_sl4.py` |
| 交付件 | `虚拟团队/流转/交付-SL-DEV-073-SL4席位轴screen执行-开发.md` |
| 证据 | `data/sldev073/`（screen 结果 JSON、校准/确定性输出；**只增不删**） |
| patch | 三路径（base/worktree/主仓）`git apply --check` 全过 |

## 六、Git 结案提交锁定四字段（模板 §十）

| 字段 | 值 |
|---|---|
| branch | `sldev073-sl4-screen` |
| 提交单位 | screen 脚本 + 测试 + 交付件 + 证据（一批，逐文件点名 add） |
| 归属 | 开发（DEV-*） |
| 结案人 | 守门人（五步齐 `sign close --who gk`） |

---

*派单：策略线守门人 · 2027-01-02 · SL-511 · 批准链 SL-NEXT-SL4（用户 2027-01-01）· 前置 SL-DE-156 已结案*
