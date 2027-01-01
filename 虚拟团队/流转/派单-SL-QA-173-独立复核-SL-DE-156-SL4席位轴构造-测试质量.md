---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_lhb_hm_map, stock_lhb_seat_label_dict, stock_lhb_seat_alias, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar]
  external_source: ""
  workspace_paths: []
  parallel_ok: false
---

# 派单：SL-QA-173 · R11 独立复核 SL-DE-156（SL-4 席位轴构造）

> **单号**：SL-QA-173　**索引**：#5112　**台账回合**：SL-510
> **派发角色**：策略线守门人　**承接角色**：测试/质量（QA）
> **任务性质**：R11 独立复核（**只读复跑 + 原始行重算 + 合规核查**；不改代码、不写库、不占 dev 通道）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-510，2027-01-02）**
> **父单**：SL-DE-156（#5110，SL-4 席位轴构造 · 数据工程，粗评 PASS）
>
> **批准链**：用户 2027-01-01 批准策略线顺序（SL-NEXT-SL4）；前置 SL-DEV-072 已结案
> **预注册冻结（唯一口径源）**：`虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md`（10,471 B / MD5 `f8e2c316a16ab4d4881376bcbee98987`）
> **冻结名册**：`虚拟团队/流转/附件-SL4-lhb席位轴预注册名册-守门人.json`（2,000 B / MD5 `566d9c56c7a208e0d32cf23b9715b2ea`）

---

## 〇、G-4 冻结指纹（执行前逐行核对，不符即停手报守门人）

| # | 文件 | 大小 | MD5 |
|---|---|---|---|
| G-4-1 | `虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md` | 10,471 B | `f8e2c316a16ab4d4881376bcbee98987` |
| G-4-2 | `虚拟团队/流转/附件-SL4-lhb席位轴预注册名册-守门人.json` | 2,000 B | `566d9c56c7a208e0d32cf23b9715b2ea` |
| G-4-3 | `data/trials_ledger.json`（`trial_cells=729`，本单**不得改**） | 3,780 B | `26f508a122be1084b29c74d600fc5660` |
| G-4-4 | `虚拟团队/流转/交付-SL-DE-156-SL4席位轴构造-数据工程.md` | 6,821 B | `d0e973b8b8f1378ebcdbcbcbc225993a` |
| G-4-5 | `src/factors/sl4_lhb_seat.py` | 6,211 B | `2119abf89c126f1254103e3f14c4e8b2` |
| G-4-6 | `scripts/slde156_lhb_seat_probe.py` | 18,035 B | `ba68616698d05ccd3b886864289230a2` |
| G-4-7 | `tests/test_slde156_lhb_seat.py` | 12,640 B | `2af168779b08c2b37b18450e52c2dc0d` |

## 一、任务范围

R11 独立复核 SL-DE-156（SL-4 席位轴构造）：**只读复跑 A1–A6 + 原始行重算 + C1–C12 合规**。独立工作目录/证据，不改代码、不写库。

**父单交付物**：构造器 `src/factors/sl4_lhb_seat.py`（2 格：`lhb_inst_net_ratio` + `lhb_hotseat_follow`）、probe `scripts/slde156_lhb_seat_probe.py`（calibrate/probe/pit-check）、测试 `tests/test_slde156_lhb_seat.py`。

## 二、冻结参数（引自预注册，不得改）

| 项 | 冻结值 |
|---|---|
| 批次 | `SL2-SL4-01` |
| `m_cum` | 729（trials_ledger 现值，**本单不得改**） |
| `m = m_cum + m_batch` | 731（`m_batch=2`） |
| `α_Bonf` | 6.839945280437756e-05（154 披露 `m'=647`、`α'=7.727975270479135e-05`） |
| 方向 | 两格均 `positive`，`flip_allowed=false` |
| 样本底 | 每格 IS 窗口有效事件 ≥60，fail-closed |

## 三、验收判据

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行；上限 6）

- **A1（阻塞）**：构造夹具独立复跑**：`.venv/bin/python scripts/slde156_lhb_seat_probe.py calibrate` rc=0、11/11 PASS；`.venv/bin/python -m pytest tests/test_slde156_lhb_seat.py -q` rc=0、全过。
- **A2（阻塞）**：PIT 对拍独立复跑**：`.venv/bin/python scripts/slde156_lhb_seat_probe.py pit-check` 输出 `as_of_mismatch=0`（抽样 ≥500 事件行）。
- **A3（阻塞）**：只读零写库 + sl1-regression**：代码审计无生产库写语句（`:memory:` 夹具不判）；`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` rc=0、`all_match=true`。
- **A4（阻塞）**：样本画像与前置门**：`.venv/bin/python scripts/slde156_lhb_seat_probe.py probe` 输出两格有效事件数（10437/17318）且每格 ≥60；**核 F 范围** `lhb_inst_net_ratio ∈ [−1,1]`、`lhb_hotseat_follow ∈ [0,1]`。
- **A5（阻塞）**：证据矩阵与确定性**：`.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/交付-SL-DE-156-SL4席位轴构造-数据工程.md` rc=0（生成器产物）；二次 calibrate 输出归一化后 MD5 一致。
- **A6（阻塞）**：原始行重算 + 合规 C1–C12**：抽样 ≥10 事件行，从 `stock_lhb_seat_history` 原始行手算 `F` 值与构造器输出一致；C1 结论行格式（行首「结论：」）、C2 只读 URI、C3 禁 `git add .`/`-A`、C4 冻结 m=731/α 未改、C5 方向 positive 不翻向、C6 `seat_uid` 沿 AR-041（S+OPERATEDEPT_CODE/S0/伪码 NULL）、C7 hm_map 不进主判、C8 样本底不降门槛、C9 无事件不补零、C10 禁姓名哈希、C11 trailing 只用 `trade_date<e` 行（前视防护）、C12 evidence MD5 与实物一致。

### §三-B 非阻塞观察项（R1–R3，记录不阻塞）

- **R1（非阻塞）**：前视防护：hm_map/label_dict/alias 为 2026-11-11 事后盘点，核对未作史期身份源。
- **R2（非阻塞）**：同值披露：`α_Bonf` 与 154 披露 `α'` 两值均写全精度。
- **R3（非阻塞）**：复权口径：本单不涉及，如 probe 需日线价格仅诊断。

### 结论分级

- **PASS**：A1–A6 全 PASS → 复核报告结论 `PASS`。
- **PASS_WITH_CAVEAT**：A1–A6 全 PASS、存在不影响结论的记录项。
- **FAIL**：任一 B 项不成立；fail-closed。

## 四、交付物

| 交付物 | 路径 |
|---|---|
| 复核报告 | `虚拟团队/流转/复核报告-SL-QA-173-独立复核-SL-DE-156-SL4席位轴构造-测试质量.md` |
| 证据 | `data/slqa173/`（独立复跑输出；**只增不删**） |

## 五、红线摘要

R1 禁前视；R2 只读生产库；R3 复权口径唯一；R6 禁改冻结口径/m/门槛；R7 禁 `git add .`/`-A`；R11 独立复核。**不改 `data/trials_ledger.json`（729 不动）**。

---

*派单：策略线守门人 · 2027-01-02 · SL-510 · R11 独立复核 SL-DE-156*
