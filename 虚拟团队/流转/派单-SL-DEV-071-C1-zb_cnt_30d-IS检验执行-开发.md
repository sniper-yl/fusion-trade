---
conflict:
  writes_tables: []
  reads_tables: [stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_industry, concept_membership, stock_st_history, trade_calendar, stock_zhaaban, stock_limit_up, factor_validation_results, custom_factor_registry, factor_pool_scale]
  external_source: ""
  workspace_paths: [scripts/sldev071_c1_screen.py, src/factors/, tests/]
  parallel_ok: false
---

# 派单：SL-DEV-071 · C-1 zb_cnt_30d IS 检验执行（批次 SL2-C1-01）

> **单号**：SL-DEV-071　**索引**：#5105　**台账回合**：SL-501
> **派发角色**：策略线守门人　**承接角色**：开发（DEV / dev，自流转票盘认领）
> **任务性质**：代码实现 + 一次性 IS 检验执行单（单功能串行：dev 一次只做这一件）
> **优先级**：P1　**立单时间**：2027-01-01
> **状态：已派发（守门人 SL-501，2027-01-01）**
> **R11**：适用（有代码改动 + 检验执行）；本单交付、守门人受理与粗评 PASS 后**另取 `SL-QA-*` 号**独立派发（不预取）。
> **依据**：用户 2027-01-01 唤醒指令（C-1 预注册冻结并派执行票：C-1=`zb_cnt_30d` 炸板轴 1 格、`m_cum=643` 起算、组合层 84 格计入分母口径按 154 裁定披露、单功能串行 C-1 结案后再启 C-2、本次不派 C-2）；预注册冻结件 `预注册-C1-zb_cnt_30d冻结-守门人.md`（批次 `SL2-C1-01`）。

---

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `echo y \| ./scripts/pre_dispatch_check.sh SL-DEV-071` | 非白名单 | 守门人 / 2027-01-01 |
| 读索引实行 | 读 `00-任务闭环索引.md` 策略线任务表尾部（#5100–#5104） | #5103 SL-DEV-070 结案、#5104 SL-QA-169 结案；策略线无同主题在办 SL-DEV 单；新增 #5105 本单 | 守门人 / 2027-01-01 |
| 读台账最新回合 | `tail 虚拟团队/05-台账.md`（SL-500） | SL-500：SL-DEV-070/SL-QA-169 结案（`sign close --who gk`）；`m_cum 170→643` 已写回 `data/trials_ledger.json`（2,633 B / MD5 `8d92a57f9b92ae3a32f86b1cc101c844` / mtime `1798806278`） | 守门人 / 2027-01-01 |
| 读交付件/报告 mtime | 读 SL2 冻结件 + SL-DEV-070 结案评审 | 冻结件 `预注册-SL2全量过筛冻结-守门人.md` 11,432 B；结案评审 12,511 B；均已结案留痕 | 守门人 / 2027-01-01 |
| 三源一致性确认 | 索引 / 台账 / 交付件 | ☑ 一致（新单同步落 SL-501） | 守门人 / 2027-01-01 |
| hm_map 专项 | 不涉及 | 不适用 | 守门人 / 2027-01-01 |

### 取件指纹（G-4，机出）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/预注册-C1-zb_cnt_30d冻结-守门人.md` | 9642 | 1798808301 | `d3b513b7e01930a34c26dfc67d44bc39` |
| `虚拟团队/流转/附件-C1-zb_cnt_30d预注册名册-守门人.json` | 1375 | 1798808254 | `495859f555184501cedfc76ae306d908` |
| `虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md` | 11432 | 1798770496 | `148870790940531266e8f62a6faa498f` |
| `虚拟团队/流转/附件-SL2全量过筛预注册名册-守门人.json` | 76679 | 1798770470 | `62f5dbc4b17e569aa514b5a71d716f16` |
| `data/trials_ledger.json` | 2633 | 1798806278 | `8d92a57f9b92ae3a32f86b1cc101c844` |
| `虚拟团队/纲领/03-开发规范.md` | 38966 | 1798538322 | `532eb6f8b57c7fd47fbbeacb9eb4fbdb` |
| `虚拟团队/流转/交付-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md` | 52359 | 1798290000 | `4d2bc25f2b5d277b44210ca8fa69cdef` |
| `虚拟团队/流转/交付-SL-DE-153-累计试验数进alpha公式与数据完整性先核-策略线.md` | 23856 | 1798534143 | `9bd3ee72955b5d9d176c1a0350795767` |
| `虚拟团队/流转/交付-SL-DE-154-只读核查SL-DEV-057至062实际送验格数-数据工程.md` | 10612 | 1798535673 | `55af1da2b8e5e387ac171d2a7f2973ad` |
| `虚拟团队/流转/结案评审-SL-DEV-070-SL2段3全量过筛执行-守门人.md` | 12511 | 1798801996 | `3e4cbe5f746302a354503c9496f932bf` |

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单，走常规派单流程）
- [x] 索引实行已读，状态确认：#5103 SL-DEV-070 结案 / #5104 SL-QA-169 结案，策略线无同主题在办 SL-DEV 单
- [x] 台账最新回合已读：SL-500（SL-DEV-070/SL-QA-169 结案；`m_cum 170→643` 写回完成）
- [x] 交付件/报告 mtime 已读：SL2 冻结件 11,432 B；SL-DEV-070 结案评审 12,511 B
- [x] 三源一致性确认：一致
- [x] hm_map 专项：不涉及

## §一 任务目标

**单功能串行（dev 一次只做这一件）**：按冻结批次 `SL2-C1-01`（C-1 `zb_cnt_30d` 炸板轴，**1 格**）在 `SL2-IS-FULL-01` 同一 panel 管线口径下完成 C-1 的一次性 IS 检验并交审查清单；**不派 C-2（`dzjy_inst_net_30d`）**，C-2 待 C-1 结案后另批另派。

### 1. 冻结口径（照冻结件读，不得改）

| 项 | 冻结值 |
|---|---|
| 批次 | **`SL2-C1-01`**（本批唯一） |
| 因子 | `zb_cnt_30d`（炸板轴）：每调仓日 `rb`，过去 30 自然日 `[rb-29, rb]` 内 `stock_zhaaban` 事件次数（同日同码多行按 `code+trade_date` 去重计 1）；无事件票不入截面；与 PIT 名册交集后 `MIN_N=30` |
| 方向 | **预注册负向**（RankIC 期望为负）；报告同步给正向等价 `F = -count`；`flip_allowed=false`，**不得事后翻向**；G1–G7 与 Bonferroni 主判对 `F = -zb_cnt_30d` 判 |
| 格数 | **1 格** = 1 构造 × 1 持有期 `H=5` × 1 方向 |
| `m_cum` | **643**（`data/trials_ledger.json` 实读；执行方不得写 ledger） |
| 组合层补计 | **84**（SL-DEV-062 14 构造 × 3 段 × 2 小盘档；154 裁定自下一批起计入累计） |
| `m_batch` | **85**（= 本批 1 格 + 组合层补计 84） |
| **`m`** | **728**（`= 643 + 85`） |
| **`α_Bonf`** | **6.868131868e-5**（`0.05/728`，双侧 z≈3.9808） |
| 154 披露对照 | 并列披露「不计组合层 84」敏感性：`m=644` → `α'=7.763975155e-5`（z≈3.9516）；主判过而对照不过标 `sensitivity_downgrade=true` |
| 样本窗 | IS `2024-11-01` ~ `2026-11-20`（`DATA_START=2024-05-01`），与 `SL2-IS-FULL-01` 同窗同锚点 |
| 门槛 | 沿用 SL-2：G1 IC≥0.03 且 RankIC≥0.03；G2 年化 ICIR≥0.5；G3 `\|t_eff\|≥2`（Newey-West）；G4 单调性诊断；G5 货币净收益（A5 成本参数）；G6 decay≥0.5（1/5/10/20，有效期<186 记 pending 不放行）；G7 相关/中性化诊断；Holm/BH 仅诊断；Bonferroni 主判 `p≤α_Bonf` |
| 对齐/复权/PIT | 统计标签 t 收盘定稿 → `t+1 开盘 → t+1+5 开盘`（`align-a4`）；执行层不可成交顺延 ≤2 交易日、逾期弃单留痕；复权唯一口径 `hfq = close*adj_factor/base_factor`（`adj-probe`，禁 cumprod/第三套复权）；PIT 双表取交 + 排除北交所 + `stock_tradability` 逐日过滤；行业/概念 as-of |
| R3 路径 | 路径 b（IS + 多重检验 + 标注；**R3 不消耗**） |

### 2. 实现要点

- 新增 `src/factors/c1_zhaaban.py`：`zb_cnt_30d` 只读构造（`stock_zhaaban` 按日期范围有界查询；`code+trade_date` 去重计 1；窗口 `[rb-29, rb]` 含端点；无事件不入截面；与 PIT 名册交集后 `MIN_N=30`）及 `F = -count` 正向等价。
- 新增 `scripts/sldev071_c1_screen.py`，子命令固定为 `calibrate`、`probe`、`probes`、`screen`（见 §六 清单），复用 `src/factors/panel_engine.py` 与 `src/factors/sl2_screen_engine.py` 的截面/检验/门槛/成本实现；**不得改 `scripts/sldev069_panel_screen.py` 既有子命令与行为、不得改 `sl2_screen_engine.py` 的 SL2 冻结常量（170/473/643）**；如确需抽取公共函数，须以新参数隔离 C-1 口径（`m=728`、`roster SL2-C1-01`），在交付件逐行说明并保证 `sl1-regression` 仍 `all_match=true`。
- 新增 `tests/test_sldev071_c1.py`：覆盖 C-1 构造夹具（去重/窗口端点/无事件/`MIN_N=30`/方向不得翻）、冻结 `m=728` 与错参数 fail-closed、结果 JSON 键齐全。
- 产物固定落 `data/sldev071/`（**不入 git**）：`calibration.json`、`zb_probe.json`、`probes.json`、`c1_screen.json`、`c1_cells.csv`、`c1_report.md`（复跑件 `c1_screen_run2.json` 等）。
- 结果 JSON 键（至少）：`batch`、`n_cells`(=1)、`cell_id`("zb_cnt_30d")、`axis`、`direction`("negative")、`flip_allowed`(false)、`horizon`(5)、`is_start`、`is_end`、`sample`（期数/观测数/min_n）、`m_cum`(643)、`combo_layer_cells`(84)、`factor_cells`(1)、`m_batch`(85)、`m`(728)、`alpha_bonf`、`alpha_sensitivity_ex84`、`sensitivity_downgrade`、`gates`{G1..G7 结论与数值}、`bonferroni_pass`、`passed`、`rejected`、`metrics`（ic/rankic/icir_ann/t_eff/p/turnover/gross_ret/net_ret/decay/corr_max 等）、`frozen_verification`、`r3`{path:"b",consumed:false}。**结果 JSON 必须字节确定**（不含 wall-clock 时间戳；时间信息只写 `c1_report.md`）。
- CSV：1 行数据（对应 1 格），含 id/axis/cells/direction/horizon/ic/rankic/icir_ann/t_eff/p_bonf/各门结论/淘汰理由。
- 写库边界：`writes_tables=[]`；不写生产库、不改 `data/trials_ledger.json`、不碰 `_queue/` 生产票盘与 `orchestrator/v1/state/`。

## §二 针对性硬化

1. **冻结名册机核**：`screen` 启动须核冻结件 MD5（`d3b513b7e01930a34c26dfc67d44bc39`）或名册 MD5（`495859f555184501cedfc76ae306d908`）、批次 `SL2-C1-01`、名册恰 1 行、因子 `zb_cnt_30d`、方向 `negative`、`flip_allowed=false`、`m=728`、`alpha_bonf=6.868131868e-5`；任一不符 `rc≠0` 且不落盘。
2. **禁止并入未预注册格**：不得掺入 C-2/C-1b/其他因子或第二方向/第二持有期；不得翻向、不得取绝对值；未列明即事后追加（本批作废）。
3. **分母口径写死**：只允 `m=728` 主判；必须并列披露 `m=644` 对照列；不得回退 643/644 当主判、不得用 454、不得只报 1 格。无通过就如实报「passed 0 / rejected 1、淘汰理由齐全」，不降门槛不凑数。
4. **只读**：连接串只准 `file:...?mode=ro&immutable=1`；静态扫描不允许 `INSERT/UPDATE/DELETE/DROP/ALTER`，不允许对生产表无 `trade_date` 条件的 `COUNT(*)`；`stock_zhaaban` 只按日期范围查。

## §三 验收门槛

### §三-A 正向门槛（6 条阻塞，每条带可执行验收命令）

- **A1（阻塞）**：校准先行——`sl1-regression` 仍 `all_match=true`（3/3 例，不改预期/不改门槛），且 C-1 构造夹具（同日同码去重计 1、窗口 `[rb-29,rb]` 含端点、无事件不入截面、`MIN_N=30`、方向 `F=-count`）全过。
  - 命令：`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression`（rc=0，`all_match=true`）
  - 命令：`.venv/bin/python scripts/sldev071_c1_screen.py calibrate --json-out data/sldev071/calibration.json`（rc=0，`all_match=true`，`dedupe_ok/window_ok/no_event_excluded_ok/min_n_ok/direction_ok/sl1_regression_all_match` 均 true）
- **A2（阻塞）**：单格实跑与冻结口径——`screen` 按冻结参数实跑 rc=0，产物 JSON/CSV/MD 落盘，恰 1 格，`m=728`/`α_Bonf=6.868131868e-5`，`m_batch=85`（1+84），披露 `alpha_sensitivity_ex84=7.763975155e-5`，逐门结论与淘汰理由齐全（无过门槛如实报 0/1）。
  - 命令：`.venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 728 --json-out data/sldev071/c1_screen.json --csv-out data/sldev071/c1_cells.csv --md-out data/sldev071/c1_report.md`
- **A3（阻塞）**：真数据规则探针——`zb_cnt_30d` 四项构造规则对 `stock_zhaaban` 真实数据逐锚点复核 0 失配（同日同码多行去重计 1、窗口 `[rb-29,rb]` 端点、无事件票不入截面、`MIN_N=30` 生效与方向）。
  - 命令：`.venv/bin/python scripts/sldev071_c1_screen.py probe --json-out data/sldev071/zb_probe.json`（rc=0，`mismatches=0`）
- **A4（阻塞）**：沿用口径回归——`pit-probe`（PIT 双表取交/排除北交所/tradable 过滤）、`adj-probe`（复权比值单一口径）、`align-a4`（t 收盘→t+1 开盘→t+1+H 开盘；不可成交顺延/逾期留痕）全部 rc=0，未回退第三套复权。
  - 命令：`.venv/bin/python scripts/sldev069_panel_screen.py pit-probe`
  - 命令：`.venv/bin/python scripts/sldev069_panel_screen.py adj-probe`（默认 sh.600000 / 2026-11-01~2026-12-01）
  - 命令：`.venv/bin/python scripts/sldev069_panel_screen.py align-a4`
  - 命令：`.venv/bin/python scripts/sldev071_c1_screen.py probes --json-out data/sldev071/probes.json`（聚合上面三项 rc=0）
- **A5（阻塞）**：只读零写库 + fail-closed + 确定性——无写语句、只读 URI；错误/缺失 `--frozen-m`（如 727）必须 `rc≠0` 且不落盘；同输入两次运行结果 JSON 字节一致。
  - 命令：`.venv/bin/python -c "import re,pathlib; fs=['src/factors/c1_zhaaban.py','scripts/sldev071_c1_screen.py']; pat=re.compile(r'(INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|DROP\s+TABLE|ALTER\s+TABLE)',re.I); bad=[(f,i+1) for f in fs for i,l in enumerate(pathlib.Path(f).read_text(encoding='utf-8').splitlines(),1) if pat.search(l) and not l.lstrip().startswith('#')]; assert not bad, bad; print('NO_WRITE_SQL_OK')"`
  - 命令：`rm -f data/sldev071/_neg_c1.json; .venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 727 --json-out data/sldev071/_neg_c1.json --csv-out data/sldev071/_neg_c1.csv --md-out data/sldev071/_neg_c1.md >/dev/null 2>&1; rc=$?; test $rc -ne 0 && test ! -f data/sldev071/_neg_c1.json && echo NEG_OK`
  - 命令：`.venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 728 --json-out data/sldev071/c1_screen_run2.json --csv-out data/sldev071/c1_cells_run2.csv --md-out data/sldev071/c1_report_run2.md && cmp data/sldev071/c1_screen.json data/sldev071/c1_screen_run2.json && echo DETERMINISTIC_OK`
- **A6（阻塞）**：交付形式与证据生成器——交付件含三必答字面字段（`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`）、`## Evidence Matrix` 由证据生成器生成（`evidence_gen:v1` 标记，七列 + `解释器` 行，禁手写/手改），`evidence_gen --check` 与 `delivery_selfcheck` 均 rc=0；交付件与 patch 落 outbox 并同稿同步流转根。
  - 命令：`.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/_queue/outbox/SL-DEV-071.1/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md`（rc=0）
  - 命令：`.venv/bin/python scripts/delivery_selfcheck.py --commands 虚拟团队/流转/_queue/outbox/SL-DEV-071.1/验收命令清单.json --delivery 虚拟团队/流转/_queue/outbox/SL-DEV-071.1/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md --outbox-dir 虚拟团队/流转/_queue/outbox/SL-DEV-071.1 --artifact-dir 虚拟团队/流转/_queue/outbox/SL-DEV-071.1/evidence --write-matrix-into-delivery`（rc=0）
  - 命令：`.venv/bin/python -c "t=open('虚拟团队/流转/_queue/outbox/SL-DEV-071.1/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md',encoding='utf-8').read(); assert all(k in t for k in ('数据口径声明','指标来源声明','未成交·未执行记录声明')); print('THREE_DECL_OK')"`

### §三-B 反例门槛（并入上述 6 条，不另计上限）

- **R1（非阻塞）**：patch 仅含 §十④ 边界内三路径（`src/factors/c1_zhaaban.py` / `scripts/sldev071_c1_screen.py` / `tests/test_sldev071_c1.py`）；若改他文件须逐行说明理由，否则 caveat。
- **R2（非阻塞）**：产物 CSV/报告列名可读、无多余临时文件；`data/sldev071/` 不入 git。
- **R3（非阻塞）**：交付件附 154 披露两列措辞与 `sensitivity_downgrade` 判定；报告含 G4/G7 诊断输出（缺记为 caveat）。

### §三-C 判据上限、验收命令清单、预算与澄清（05 §十五）

**判据上限**：阻塞判据 6 条（A1–A6）；非阻塞 R1–R3 不占上限。

| 判据 | 级别 | 验收命令 | 期望 |
|---|---|---|---|
| A1 | 阻塞 | `.venv/bin/python scripts/sldev071_c1_screen.py calibrate --json-out data/sldev071/calibration.json` | rc=0；`all_match=true`（夹具+`sl1_regression_all_match=true`） |
| A2 | 阻塞 | `.venv/bin/python scripts/sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 728 --json-out data/sldev071/c1_screen.json --csv-out data/sldev071/c1_cells.csv --md-out data/sldev071/c1_report.md` | rc=0；1 格 / `m=728` / `α_Bonf=6.868131868e-5` / `alpha_sensitivity_ex84=7.763975155e-5` |
| A3 | 阻塞 | `.venv/bin/python scripts/sldev071_c1_screen.py probe --json-out data/sldev071/zb_probe.json` | rc=0；`mismatches=0`（四条规则全过） |
| A4 | 阻塞 | `.venv/bin/python scripts/sldev071_c1_screen.py probes --json-out data/sldev071/probes.json` | rc=0；`pit_probe_rc=0` / `adj_probe_rc=0` / `align_a4_rc=0` |
| A5 | 阻塞 | 静态零写库扫描 + 错冻结参数负例（`--frozen-m 727` 须 rc≠0 且不落盘）+ 两次 `screen` 结果 JSON `cmp` 一致（全文命令见 §三-A A5） | `NO_WRITE_SQL_OK`；`NEG_OK`；`DETERMINISTIC_OK` |
| A6 | 阻塞 | `.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/_queue/outbox/SL-DEV-071.1/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md` | rc=0；矩阵生成器标记在位、三必答字面字段在位 |
| R1 | 非阻塞 | `git diff --name-only`（或 patch 文件清单） | 三路径边界内；越界记 caveat |
| R2 | 非阻塞 | `ls data/sldev071/` | 产物齐、无临时文件 |
| R3 | 非阻塞 | 核查交付件 G4/G7 与 154 两列披露 | 在位；缺记 caveat |

**验收命令清单（必填节补全，缺此节派单无效）**：

- 阻塞命令写原文见上表；交付前由执行方按 §六 写成 `虚拟团队/流转/_queue/outbox/SL-DEV-071.1/验收命令清单.json`（`[{"tag","command","artifact"?}]`，短标签 A1/A1b/A2/A3/A4a/A4b/A4c/A4/A5a/A5b/A5c/A5/A6/A6b/A6c 等），用 `delivery_selfcheck.py --commands ... --write-matrix-into-delivery` 实跑生成矩阵并自检 rc=0。
- 逐条命令的**期望 rc / 输出关键行**见 §三-A 与下表；守门人粗评/结案评审`亲跑`同一清单逐条执行（05 §十五.1）。

**预算**：token 150 万；墙钟 2 小时；同单实质打回 2 次 → 停单报派单人并按 05 §十五.6 走旗舰预审诊断（`scripts/flagship_prereview.py`）。

**澄清通道**：判据字面不明/口径冲突先写交付件「澄清记录」并等守门人裁定（落派单补充件/台账，口头不算）；等待超时（2 小时）按保守口径（不写库、不扩范围、不翻向、不降门槛）先行并显著标注。

**部分结案预告**：主体阻塞判据全达标、仅剩证据更正/非阻塞瑕疵时可部分结案，遗留项建遗留单（遗留单号/来源单/遗留项/验收命令/关闭条件/期限 7 天）；实质未达标不适用（05 §十五.3/§十五.8）。

## §四 结论分档

- **PASS**：A1–A6 全过；R1–R3 有真实证据且 rc 符合预期。
- **PASS_WITH_CAVEAT**：实质全过，仅有非阻塞 caveat（须列明且可接受）。
- **FAIL**：任一阻塞判据不成立（含门槛被改、冻结格被增/减、翻向、证据缺失/自报、写库越界、分母口径错）。
- **无因子过门槛的处理**：A2 如实报告「通过 0 / 淘汰 1」并交完整淘汰理由，**不降门槛、不放宽、不凑数**，按 PASS 交守门人裁定后续。

## §六 交付物与取证（验收命令清单配套）

- 交付件：`交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md` 落 `虚拟团队/流转/_queue/outbox/SL-DEV-071.1/` 并同步 `虚拟团队/流转/` 根（双落点同稿同 MD5）。
- patch：`patch-SL-DEV-071-C1-zb_cnt_30d-IS检验执行.patch`（仅 §十④ 三路径，`git diff` 格式；`git apply --check` 须通过）。
- 证据：证据产物放 `虚拟团队/流转/_queue/outbox/SL-DEV-071.1/evidence/`（或命令清单 `artifact` 指定路径）；矩阵由生成器产（`evidence_gen:v1` 标记、七列、含 `解释器` 行）；三必答按 `纲领/06-协议格式.md` 写（字面字段 `数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`）。
- `queue_ticket.py seal` 盖章后自动写 DONE；执行方**不得预写 `DONE_SL-DEV-071.md`**（防 monitor 抢跑误退件）。
- 产物 `data/sldev071/` 不入 git；`_queue/` 生产票盘不放 git；不写库。

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 策略线（结案人=守门人） |
| 判定依据 | 单号 `SL-DEV-071`、策略线任务表 #5105、产出为策略线因子检验代码与结果 |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | 台账回合 SL-501（本回合）；索引 #5105（本单）；`SL-502` 未被占用 |
| 预取结案编号 | **SL-502**（若届时已漂移，按「当前最大+1」重取并在结案件注明） |
| 锁定时点 | 2027-01-01 |

### ③ 结案判据
| 项 | 内容 |
|---|---|
| 结案条件 | 五步齐：派单（本件）→交付→守门人粗评（亲跑验收命令清单）→R11 独立复核（另取 `SL-QA-*` PASS/审计）→结案评审 PASS |
| 签字人 | 策略线守门人 `sign close --who gk`（05 §十五.10，五步齐即可签，不等用户） |
| 批后动作（签字后由守门人执行） | 写回 `data/trials_ledger.json`：`trial_cells 643→728`（delta 85 = 本批 1 + 组合层补计 84），记改前/改后 MD5 与台账回合；执行方不得改 ledger。C-1 结案后再启 C-2（另批另派）。 |

### ④ 交付物文件边界（结案 commit 时只 add 这些）
- `src/factors/c1_zhaaban.py`
- `scripts/sldev071_c1_screen.py`
- `tests/test_sldev071_c1.py`
- `虚拟团队/流转/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md`
- `虚拟团队/流转/派单-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md`
- `虚拟团队/流转/预注册-C1-zb_cnt_30d冻结-守门人.md`
- `虚拟团队/流转/附件-C1-zb_cnt_30d预注册名册-守门人.json`
- `虚拟团队/流转/复核报告-SL-QA-*-独立复核-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-测试质量.md`（R11 另取号后落盘）
- `patch-SL-DEV-071-C1-zb_cnt_30d-IS检验执行.patch`
- 禁止：`data/`、`虚拟团队/流转/_queue/`、`orchestrator/v1/state/` 入库；禁 `git add .` / `git add -A`（点名 add）。

---

*策略线守门人 · 2027-01-01 · SL-501 · SL-DEV-071（#5105）派单 · C-1 zb_cnt_30d IS 检验执行（批次 SL2-C1-01）*
## §十一 返工指令（R11 SL-QA-170 FAIL · attempt 2 · SL-503）

- **触发**：R11 独立复核 `SL-QA-170`（#5106）结论 **FAIL**，阻塞项仅 1 条 **C12**：交付件 `Evidence Matrix` 的 **E3 行**记 `evidence/A1c.txt` MD5 `d2fa9fe56248a0f39e87f823968015ce`，与实物不一致（现行 `A1c.txt` 191 B / `8 passed`，矩阵摘要仍写 `2.6s`，实物为 `2.03s`）。**C1–C11 全部 PASS**，C-1 实跑结论（0/1、`passed=false`、`rejected=true`）与口径均无问题。
- **根因（守门人如实登记，非开发交付缺陷）**：守门人 SL-502 粗评亲跑时，验收命令清单中的 `pytest ... > evidence/A1c.txt` 重定向回写了 outbox 同名证据文件，导致证据文件字节变化、交付件矩阵 E3 行 MD5 失效。开发原交付时（SL-DEV-071.1）证据链自洽。
- **返工要求（attempt 2，仅修证据链，不改实质）**：
  1. 重新生成一套干净证据（建议在新目录/临时目录跑，避免与 outbox 同名路径冲突），用 `scripts/delivery_selfcheck.py` / `scripts/evidence_gen.py` **机械重生成** `## Evidence Matrix`（解释器行 + E1–E15），确保每行 size/mtime/MD5 与实物逐字节一致；**禁止手改任何数字/指纹**。
  2. 交付件其余内容（口径、结论、`m=728`、α、154 披露、三必答声明）保持不变；不重跑 OOS、不耗 R3、不写库。
  3. 重新投递到 `虚拟团队/流转/_queue/outbox/SL-DEV-071.2/`（交付件 + patch + 验收命令清单 + evidence/ + DONE 由 `seal` 生成，**禁预写 DONE**），并在流转根同步同名交付件/patch。
  4. 完成后回执；守门人将受理并另派新的 R11 复核（`SL-QA-*`，新号）→ 通过后与被复核单及 `SL-QA-170` 同签结案，再写回 `data/trials_ledger.json` `643→728`。
- **预取结案编号**：仍为 `SL-502`（若届时漂移，按当前最大+1 重取并注明）。

*策略线守门人 · 2027-01-01 · SL-503 · R11 FAIL 返工指令（attempt 2）*
