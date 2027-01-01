---
conflict:
  writes_tables: []
  reads_tables: [stock_dzjy_detail, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, factor_validation_results, custom_factor_registry]
  external_source: ""
  workspace_paths: [scripts/sldev072_c2_screen.py]
  parallel_ok: false
---

# 派单：SL-DEV-072 · C-2 dzjy_inst_net_30d IS 检验执行（批次 SL2-C2-01）

> **单号**：SL-DEV-072　**索引**：#5108　**台账回合**：SL-506
> **派发角色**：策略线守门人　**承接角色**：开发（DEV / dev，自流转票盘认领）
> **任务性质**：代码实现 + 一次性 IS 检验执行单（单功能串行：dev 一次只做这一件）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-506，2027-01-02）**
> **R11**：适用（有代码改动 + 检验执行）；本单交付、守门人受理与粗评 PASS 后**另取 `SL-QA-*` 号**独立派发（不预取）。
> **依据**：用户批准策略线顺序（SL-NEXT-C2，2027-01-01 23:52 确认不需再等批准；`config/approved_next_steps.json`）；预注册冻结件 `虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md`（批次 `SL2-C2-01`）；规格源 `交付-SL-AR-040-…-架构.md` §二 C-2 行；口径裁定 `交付-SL-DE-153-…-策略线.md`（用户 2026-12-29 选项 A）。

---

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `echo y \| ./scripts/pre_dispatch_check.sh SL-DEV-072` | 非白名单 | 守门人 / 2027-01-02 |
| 读索引实行 | 读 `00-任务闭环索引.md` 策略线任务表尾部（#5103–#5107） | #5105 SL-DEV-071、#5106 SL-QA-170、#5107 SL-QA-171 均**结案**；策略线无同主题在办 SL-DEV 单；新增 #5108 本单 | 守门人 / 2027-01-02 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md`（SL-505） | SL-505：SL-DEV-071/SL-QA-170/SL-QA-171 结案（`sign close --who gk`）；`m_cum 643→728` 已写回 `data/trials_ledger.json`（3,186 B / `b9b27761…`） | 守门人 / 2027-01-02 |
| 读两处交付件 mtime | `stat 预注册-C2… 附件-C2…` | C-2 预注册冻结件 11,248 B / `fd60d789…`（mtime 1798819599）、名册 2,015 B / `04052a73…`（mtime 1798819603）均已落盘并冻结 | 守门人 / 2027-01-02 |
| 三源一致性确认 | 索引 / 台账 / 交付件 | ☑ 一致（新单同步落 SL-506） | 守门人 / 2027-01-02 |
| hm_map 专项 | 不涉及 | 不适用 | 守门人 / 2027-01-02 |

### 取件指纹（G-4，机出）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md` | 11,248 | 1798819599 | `fd60d7898c51428db8e54665a0d6abbd` |
| `虚拟团队/流转/附件-C2-dzjy_inst_net_30d预注册名册-守门人.json` | 2,015 | 1798819603 | `04052a731d72fd7bdc2da32709bc7522` |
| `data/trials_ledger.json` | 3,186 | 1798816506 | `b9b277618a85bc894984f9e604cce0e3` |
| `虚拟团队/流转/交付-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md` | 52,359 | 1798290000 | `4d2bc25f2b5d277b44210ca8fa69cdef` |
| `虚拟团队/流转/交付-SL-DE-153-累计试验数进alpha公式与数据完整性先核-策略线.md` | 23,856 | 1798534143 | `9bd3ee72955b5d9d176c1a0350795767` |
| `虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md` | 11,432 | 1798770496 | `148870790940531266e8f62a6faa498f` |
| `虚拟团队/流转/附件-SL2全量过筛预注册名册-守门人.json` | 76,679 | 1798770470 | `62f5dbc4b17e569aa514b5a71d716f16` |
| `虚拟团队/纲领/03-开发规范.md` | 38,966 | 1798538322 | `532eb6f8b57c7fd47fbbeacb9eb4fbdb` |
| `虚拟团队/流转/结案评审-SL-DEV-070-SL2段3全量过筛执行-守门人.md` | 12,511 | 1798801996 | `3e4cbe5f746302a354503c9496f932bf` |

---

## §一 冻结口径（照冻结件读，不得改）

### 1. 冻结口径

| 项 | 冻结值 |
|---|---|
| 批次 | **`SL2-C2-01`**（本批唯一） |
| 因子 | `dzjy_inst_net_30d`（大宗机构专用席位轴）：每调仓日 `rb`，窗口过去 30 自然日 `[rb-29, rb]`；**截面** = 窗口内该票存在 ≥1 行任一侧含「机构专用」的票；**分子** = Σ`deal_amount`（买方含「机构专用」且卖方不含的行）− Σ`deal_amount`（卖方含「机构专用」且买方不含的行），**两侧均含的行不计分子（自相抵）**；**分母** = 该票窗口内全部大宗行 `deal_amount` 之和；`F ∈ [−1,1]`；与 PIT 名册交集后 `MIN_N=30` |
| 方向 | **预注册正向**（RankIC 期望为正：机构净买入 → 后续收益高）；`flip_allowed=false`，**不得事后翻向**；G1–G7 与 Bonferroni 主判直接对 `F = dzjy_inst_net_30d` 判 |
| 格数 | **1 格** = 1 构造（30 自然日 as-of 机构净买入占大宗成交额比）× 1 持有期 `H=5` × 1 方向 |
| **`m_cum`** | **728**（`data/trials_ledger.json` `r6_ledger.trial_cells` 实读 728，已含组合层历史补计 84；执行方**不得写 ledger**） |
| 组合层新格 | **0**（84 格已按 SL-DE-154 在 C-1 批 `SL2-C1-01` 一次性计入 `m_cum`，本批**不重复计、不另补计**） |
| `m_batch` | **1**（本批因子级 1 格；`combo_layer_cells=0`） |
| **`m`** | **729**（`= m_cum 728 + m_batch 1`，通过全批唯一天花板 848） |
| **`α_Bonf`** | **6.858710562e-5**（`0.05/729`，双侧 z≈3.9811） |
| 154 披露对照 | 并列披露「不计组合层 84」敏感性：`m'=645` → `α'=7.751937984e-5`（z≈3.9519）；主判过而对照不过标 `sensitivity_downgrade=true` |
| 样本量前置门 | 2020+ `inc≥50` 期数 **≥60** 才放行（实测 69/84，缓冲 9）；`<60` 判样本不足不放行（标红） |
| 判定门槛 | G1 `IC≥0.03` 且 `RankIC≥0.03`；G2 年化 `ICIR≥0.5`；G3 `\|t_eff\|≥2`（Newey-West）；G4 单调性诊断；G5 货币净收益（A5 成本参数）；G6 decay≥0.5（窗口 1/5/10/20，有效期<186 记 pending 不放行）；G7 相关性与中性化诊断（参考 `custom_factor_registry: gtja191_171`）；Bonferroni 主判（写死，不改） |
| R3 路径 | **路径 b**（IS + 多重检验 + 标注；同段 OOS 不作新证据，**R3 不消耗**） |
| 批后写回 | `SL2-C2-01` 结案签字后 `data/trials_ledger.json` `m_cum` **728→729**（`trial_cells_delta=1`，组合层不补计）；**执行单/开发/守门人粗评均不得改账本** |

### 2. PIT 双表与复权口径（沿用 SL-2 管线，写死）

- 名册与可交易池用 PIT 双表（`universe_snapshot_pit` / `universe_tradable_pit`），t 日只用 ≤t 收盘可得数据；不得用未来名册（无前视）。
- 收益基准 `fwd_5d_hfq`：t+1 开盘锚点，`hfq = close * adj_factor / base_factor`，复权口径唯一，**禁第三套复权**（R7 注记）。
- `stock_dzjy_detail` 为事件表（`trade_date` 事件日），仅按事件日期窗口聚合，无未来信息；同日多行为不同大宗明细，逐行计入（不去重）。
- 窗口端点含入：`[rb-29, rb]` 两端闭区间（自然日）；`rb` 取交易日历 `trade_calendar` 实际交易日。

### 3. 因子构造（唯一实现路径）

- 新建 `scripts/sldev072_c2_screen.py`（主屏脚本）+ `src/factors/c2_dzjy_inst.py`（因子实现）+ `tests/test_sldev072_c2.py`（夹具），**不得**复用/改写 C-1 的 `src/factors/c1_zhaaban.py` 或 `scripts/sldev071_c1_screen.py`。
- 「机构专用」**字面匹配**（`buyer_dept` / `seller_dept` 字段含子串「机构专用」即判该侧为机构专用），不做部门映射/模糊归并。
- 分母为 0 或窗口内无大宗行的票不入截面；分母 >0 但无任一侧机构专用行的票不入截面；分子两侧均含的行按 0 计（自相抵）。
- 不做 winsorize、不做行业中性化（G7 仅诊断）；因子值原样入 IC 计算。

### 4. 固定无交易时段（T+1 75 实盘口径）

t 日数据 ≤t 收盘；收益从 t+1 开盘起算（t+1 开盘 → t+6 开盘，H=5 交易日）；`rb` 调仓日 anchor 固定，无节假日偏移调整。

---

## §三 验收门槛

### §三-A 正向门槛（6 条阻塞，每条带可执行验收命令）

- **A1（阻塞）**：校准先行——`sl1-regression` 仍 `all_match=true`（3/3 例，不改预期/不改门槛），且 C-2 构造夹具全过（两侧均含自相抵计 0、单边含正向/负向识别、窗口端点含入、分母为 0 或无机构专用行不入截面、`MIN_N=30`、方向正向）。
  - 命令：`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression`（rc=0，`all_match=true`）
  - 命令：`.venv/bin/python scripts/sldev072_c2_screen.py calibrate --json-out data/sldev072/calibration.json`（rc=0，`all_match=true`；`window_ok / side_match_ok / self_offset_ok / denominator_ok / empty_rule_ok / min_n_ok / direction_ok / sl1_regression_all_match` 均 `true`）
- **A2（阻塞）**：单格实跑与冻结口径——`screen` 按冻结参数实跑 rc=0，输出恰 1 格；JSON 固化 `m_cum=728`、`combo_layer_cells=0`、`m_batch=1`、`m=729`、`alpha_bonf=6.858710562e-5`，披露 `alpha_sensitivity_ex84=7.751937984e-5`；G1–G7 逐门结论与淘汰理由齐全（无过门槛如实报 0/1，**不降门槛**）。
  - 命令：`.venv/bin/python scripts/sldev072_c2_screen.py screen --frozen-batch SL2-C2-01 --frozen-m-cum 728 --frozen-combo-cells 0 --frozen-factor-cells 1 --frozen-m 729 --json-out data/sldev072/c2_screen.json`（rc=0）
- **A3（阻塞）**：只读零写库 + 源表在位——`probe` 断言进程 0 次写操作（连接用 `file:...?mode=ro&immutable=1` 只读 URI），源表有界查询（按日期范围，禁全表扫）；`stock_dzjy_detail` 计数 221,239 行、日期覆盖 2010-01-04~2026-12-25。
  - 命令：`.venv/bin/python scripts/sldev072_c2_screen.py probe --readonly-assert --json-out data/sldev072/probe.json`（rc=0；`writes=0`、`dzjy_rows=221239`、`date_min=2010-01-04`、`date_max=2026-12-25`）
- **A4（阻塞）**：样本量前置门——probe 输出 2020+ `inc≥50` 期数 = **69/84**（≥60 放行；<60 标红 fail-closed 不进入 screen），JSON 留痕 `periods_inc_ge_50 / periods_total / pass`。
  - 命令：`.venv/bin/python scripts/sldev072_c2_screen.py probe --sample-floor --json-out data/sldev072/probe.json`（rc=0；`periods_inc_ge_50=69`、`periods_total=84`、`sample_floor_pass=true`）
- **A5（阻塞）**：证据矩阵与确定性——证据矩阵由 `scripts/evidence_gen.py` 实跑验收命令清单生成（七列表头、含「解释器」行、MD5/mtime/size 与实物一致、首列 `E 项`），`--check` rc=0；同参数二次实跑 `screen` 归一化 JSON MD5 一致（确定性）。
  - 命令：`.venv/bin/python scripts/evidence_gen.py --commands <验收命令清单.json> --out <矩阵片段> --artifact-dir <evidence/>`（rc=0）
  - 命令：`.venv/bin/python scripts/evidence_gen.py --check <交付件>.md`（rc=0）
  - 命令：同 A2 再跑一次，`.venv/bin/python <归一化比对>` 输出 `deterministic=true`（归一化须剔除时间戳字段）
- **A6（阻塞）**：交付件形式与封盘——交付件首行精确为 `# 交付：SL-DEV-072 · C2-dzjy_inst_net_30d-IS检验执行-开发`；三必答字面字段（`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`）齐备；patch 仅含 §十④ 三路径且 `git apply --check` rc=0；`queue_ticket.py seal` rc=0（**不得预写 DONE**）。
  - 命令：`head -1 交付件` 匹配单号；`git apply --check <patch>`（rc=0）；`.venv/bin/python scripts/queue_ticket.py seal --tid SL-DEV-072 --attempt 2`（rc=0）

### §三-B 返工项与反例（非阻塞，仅记录不卡）

- **R1（非阻塞）**：patch 越界（含 §十④ 三路径之外文件）须逐行说明理由，否则记 caveat；产物 CSV/报告列名可读、无多余临时文件；`data/sldev072/` 不入 git。
- **R2（非阻塞）**：交付件 154 披露两列措辞与 `sensitivity_downgrade` 判定齐备；报告含 G4/G7 诊断输出（缺记为 caveat）。
- **R3（非阻塞）**：decay 曲线输出窗口 1/3/5/10/20 与有效期天数（G6 诊断；有效期 <186 记 `pending` 不放行）；同段 OOS 仅标注，不消耗 R3 次数。

### §三-C 判据上限、验收命令清单、预算与澄清（05 §十五）

**判据上限**：阻塞判据 6 条（A1–A6）；非阻塞 R1–R3 不占上限。

| 判据 | 级别 | 验收命令 | 期望 |
|---|---|---|---|
| A1 | 阻塞 | `.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression`；`.venv/bin/python scripts/sldev072_c2_screen.py calibrate --json-out data/sldev072/calibration.json` | rc=0；`all_match=true`（夹具+`sl1_regression_all_match=true`） |
| A2 | 阻塞 | `.venv/bin/python scripts/sldev072_c2_screen.py screen --frozen-batch SL2-C2-01 --frozen-m-cum 728 --frozen-combo-cells 0 --frozen-factor-cells 1 --frozen-m 729 --json-out data/sldev072/c2_screen.json` | rc=0；1 格；`m=729`、`alpha_bonf=6.858710562e-5`、`alpha_sensitivity_ex84=7.751937984e-5`、G1–G7 结论齐全 |
| A3 | 阻塞 | `.venv/bin/python scripts/sldev072_c2_screen.py probe --readonly-assert --json-out data/sldev072/probe.json` | rc=0；`writes=0`、`dzjy_rows=221239`、日期覆盖 2010-01-04~2026-12-25 |
| A4 | 阻塞 | `.venv/bin/python scripts/sldev072_c2_screen.py probe --sample-floor --json-out data/sldev072/probe.json` | rc=0；`periods_inc_ge_50=69`、`periods_total=84`、`sample_floor_pass=true` |
| A5 | 阻塞 | `.venv/bin/python scripts/evidence_gen.py --commands <验收命令清单.json> --out <矩阵> --artifact-dir <evidence/>`；`.venv/bin/python scripts/evidence_gen.py --check <交付件>.md`；二次 screen 归一化比对 | rc=0；矩阵与实物一致；`deterministic=true` |
| A6 | 阻塞 | `head -1 <交付件>`；`git apply --check <patch>`；`.venv/bin/python scripts/queue_ticket.py seal --tid SL-DEV-072 --attempt 2` | 首行匹配；rc=0；rc=0（不预写 DONE） |
| R1 | 非阻塞 | patch 路径边界与产物卫生核查 | 越界逐行说明；`data/sldev072/` 不入 git |
| R2 | 非阻塞 | 154 披露与 G4/G7 诊断核查 | 齐备；缺记 caveat |
| R3 | 非阻塞 | decay 曲线与 OOS 标注核查 | 输出 1/3/5/10/20；OOS 仅标注 |

**预算与澄清**：本单一次性执行，无中途补批/追加窗口；参数疑问走「停→问→等→改」四步纪律（03-开发规范），不得自行改参数重跑。

---

## §四 结论分档（验收通过后按档交守门人裁定）

| 档位 | 判据 | 后续动作 |
|---|---|---|
| 通过 | G1–G7 全过且 Bonferroni 主判过（`p_adj < 6.858710562e-5`） | 交守门人粗评 → R11；效应量/衰减/ICIR/t 齐全 |
| 有条件通过 | 主判过但 154 对照不过（`sensitivity_downgrade=true`） | 交守门人裁定是否降级/留档，不得自行宣称通过 |
| 不通过 | 0/1 如实报（含样本不足 `<60` 标红） | 交守门人裁定后续（走/不走/再设计）；**不降门槛、不凑数、不翻向** |

---

## §五 红线与交付边界

- 全程只读生产库（`mode=ro&immutable=1`）；**不得写** `data/fusiontrader.db`、`data/trials_ledger.json`、`factor_validation_results`。
- 不得改现有 `sldev069` / `sldev071` / SL-2 管线文件；不得新增第三套复权口径。
- 禁 `git add .` / `git add -A`；`data/` 与 `_queue/` 产物不入 git。
- 不得预写 `DONE_*` 文件；封盘只跑 `queue_ticket.py seal`。

## §六 交付物与取证（验收命令清单配套）

- 交付件：`交付-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md` 落 `虚拟团队/流转/_queue/outbox/SL-DEV-072.2/` 并同步 `虚拟团队/流转/` 根（双落点同稿同 MD5）。
- 票面：`stage=check`、`attempt=2`（骨架自动出票轮次；`seal` 与 DONE front-matter 的 `stage` 必须写票面实值 `check`，attempt 取票面实值 2，**禁写 `done`**）。
- patch：`patch-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行.patch`（仅 §十④ 三路径，`git diff` 格式；`git apply --check` 须通过）。
- 验收命令清单：`验收命令清单.json`（A1–A6 六条命令，`[{tag,command,artifact?}]` 结构）随交付件同落 outbox。
- 证据：`evidence/`（校准 JSON、screen JSON、probe JSON、归一化比对输出、矩阵片段），由 `scripts/evidence_gen.py` 生成，禁手写矩阵。
- 交付件须含三必答字面字段与完整 Evidence Matrix；结论行行首用 `结论：`。

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 策略线（结案人=守门人） |
| 判定依据 | 单号 `SL-DEV-072`、策略线任务表 #5108、C-2 属 `SL-AR-040` 路线 B 策略资产 |

### ② 预取结案号
`SL-507`（下一回合，结案评审与签结时用；不提前占用）。

### ③ 结案判据（五步齐）
交付（outbox/DONE/交付件/patch/证据）→ 守门人受理 + 粗评（独立证据目录，不覆写 outbox）→ R11 独立复核（另取 `SL-QA-*`，PASS）→ 结案评审（`结案评审-SL-DEV-072-*.md`）→ `sign close --who gk` + 索引 #5108 结案 + 台账 SL-507 + `trials_ledger` 写回 728→729。

### ④ 文件边界（点名 add，禁 `.` / `-A`）
| 路径 | 说明 |
|---|---|
| `src/factors/c2_dzjy_inst.py` | 因子实现（新建） |
| `scripts/sldev072_c2_screen.py` | 校准/screen/probe 主屏脚本（新建） |
| `tests/test_sldev072_c2.py` | 夹具单测（新建） |

> 交付件、patch、复核报告、结案评审、台账/索引/流水、卡 JSON 按各自批次由归属角色点名 add；本单 patch 仅允许上表三路径，越界按 R1 记 caveat。
