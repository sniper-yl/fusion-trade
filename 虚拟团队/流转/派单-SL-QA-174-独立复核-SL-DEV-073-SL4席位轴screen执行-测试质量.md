---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_lhb_hm_map, stock_lhb_seat_label_dict, stock_lhb_seat_alias, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, factor_validation_results, custom_factor_registry]
  external_source: ""
  workspace_paths: []
  parallel_ok: false
---

# 派单：SL-QA-174 · R11 独立复核 SL-DEV-073（SL-4 席位轴 screen 执行）

> **单号**：SL-QA-174　**索引**：#5113　**台账回合**：SL-512
> **派发角色**：策略线守门人　**承接角色**：测试/质量（QA）
> **任务性质**：R11 独立复核（**只读复跑 + JSON 校验 + C1–C12 合规核查**；不改代码、不写库、不占 dev 通道）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-512，2027-01-02）**
> **父单**：SL-DEV-073（#5111，SL-4 席位轴 screen 执行 · 开发，粗评 PASS）
>
> **批准链**：用户 2027-01-01 批准策略线顺序（SL-NEXT-SL4）；前置 SL-DEV-072
> **预注册冻结**：`预注册-SL4-lhb席位轴冻结-守门人.md`（10,471 B / MD5 `f8e2c316a16ab4d4881376bcbee98987`）
> **冻结名册**：`附件-SL4-lhb席位轴预注册名册-守门人.json`（2,000 B / MD5 `566d9c56c7a208e0d32cf23b9715b2ea`）

---

## 〇、G-4 冻结指纹（执行前逐行核对，7 行）

| # | 文件 | 大小 | MD5 |
|---|---|---|---|
| G-4-1 | `虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md` | 10,471 | `f8e2c316a16ab4d4881376bcbee98987` |
| G-4-2 | `虚拟团队/流转/附件-SL4-lhb席位轴预注册名册-守门人.json` | 2,000 | `566d9c56c7a208e0d32cf23b9715b2ea` |
| G-4-3 | `data/trials_ledger.json`（trial_cells=729，**本单不得改**） | 3,780 | `26f508a122be1084b29c74d600fc5660` |
| G-4-4 | `虚拟团队/流转/交付-SL-DE-156-SL4席位轴构造-数据工程.md` | 6,821 | `d0e973b8b8f1378ebcdbcbcbc225993a` |
| G-4-5 | `src/factors/sl4_lhb_seat.py` | 6,211 | `2119abf89c126f1254103e3f14c4e8b2` |
| G-4-6 | `scripts/slde156_lhb_seat_probe.py` | 18,035 | `ba68616698d05ccd3b886864289230a2` |
| G-4-7 | `虚拟团队/流转/复核报告-SL-QA-173-独立复核-SL-DE-156-SL4席位轴构造-测试质量.md` | 11,467 | `4d6e74df640f324244fd7d871e11a56e` |

## 一、任务范围

R11 独立复核 SL-DEV-073（SL-4 席位轴 screen 执行）：**只读复跑 A1–A6 + JSON 校验 + C1–C12 合规**。独立工作目录/证据（`data/slqa174/`），不改代码、不写库、不占 dev 通道。

**父单交付物**（粗评已验 MD5）：

| 文件 | 大小 | MD5 | 说明 |
|---|---|---|---|
| `scripts/sldev073_sl4_screen.py` | 34,165 | `67306ff918ef28dd737deb46ad299d0d` | calibrate + screen 双子命令，事件型 G1–G7 + Bonferroni |
| `tests/test_sldev073_sl4.py` | 12,833 | `679c2ce675b4a346ad9f04a400dec7da` | 39 项单元测试 |
| `data/sldev073/screen_result.json` | 4,334 | `f8d6ba7a94181739662c495139458484` | 过筛结果 JSON（screen 实跑产物） |
| `虚拟团队/流转/交付-SL-DEV-073-SL4席位轴screen执行-开发.md` | 9,081 | `6f863e1c70ac64fb31280641c3ce0bd4` | 交付件（形式补齐后） |

**screen 结果概述**（粗评已验）：0/2 格通过（C-3a `lhb_inst_net_ratio`：IC=0.016285, t_eff=1.080, p=0.280；C-3b `lhb_hotseat_follow`：IC=-0.016153, t_eff=-1.403, p=0.161）；Bonferroni 不显著；如实不降门槛不翻向。

**形式补齐（受理人 gk，SL-512）**：C-3a/C-3b 因子结果表 `decay`/`corr_max` 按 `screen_result.json` 校正（原 0.5/— → 2.367570·5.848625 / 0.607315·-0.270390）；补 G4 行（C-3a True/PASS、C-3b False/FAIL）；补 `结论：` 行。root 与 outbox 两副本已同步，manifest 已更新。

## 二、冻结参数（引自预注册，不得改）

| 项 | 冻结值 |
|---|---|
| 批次 | `SL2-SL4-01` |
| `m_cum` | 729（trials_ledger 现值，**本单不得改**） |
| `m = m_cum + m_batch` | 731（m_batch=2, combo_layer_cells=0） |
| `α_Bonf` | 6.839945280437756e-05（154 披露 m'=647, α'=7.727975270479135e-05） |
| 方向 | 两格均 `positive`, `flip_allowed=false` |
| 样本底 | 每格 IS 窗口有效事件 ≥ 60，fail-closed |
| 检验窗 | IS 2024-11-01 ~ 2026-11-20, DATA_START=2024-05-01, H=5 |

## 三、验收判据

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行；上限 6）

- **A1（阻塞）**：校准与测试独立复跑
  - `.venv/bin/python scripts/sldev073_sl4_screen.py calibrate` rc=0（G-4 7/7 OK、名册 12/12 OK、trials_ledger=729、sl1-regression all_match=true）
  - `.venv/bin/python -m pytest tests/test_sldev073_sl4.py -v` rc=0、39/39 PASS
- **A2（阻塞）**：screen 实跑与冻结口径
  - `.venv/bin/python scripts/sldev073_sl4_screen.py screen --frozen-batch SL2-SL4-01` rc=0
  - JSON 固化 m_cum=729、combo_layer_cells=0、m_batch=2、m=731、alpha_bonf=6.839945280437756e-05、m_prime_ex84=647、alpha_sensitivity_ex84=7.727975270479135e-05、名册恰 2 行、方向 positive/flip_allowed=false
  - 两格 all_pass=False（如实负结果，不降门槛不翻向）
- **A3（阻塞）**：只读零写库 + pit-check
  - 代码审计：无生产库写语句（`:memory:` 夹具不判）
  - 只读 URI `file:...?mode=ro&immutable=1`
  - `.venv/bin/python scripts/slde156_lhb_seat_probe.py pit-check` 输出 `as_of_mismatch=0`
- **A4（阻塞）**：样本量前置门
  - probe 输出两格 IS 窗口有效事件数（10437/17318，均 ≥ 60）
  - JSON 留痕 n_events_total=31831、n_returns=30958
- **A5（阻塞）**：证据矩阵与确定性
  - `.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/交付-SL-DEV-073-SL4席位轴screen执行-开发.md` rc=0
  - 同参数 screen 再跑一次，归一化 JSON MD5 一致（仅 timestamp 不同）
- **A6（阻塞）**：交付件形式 + C1–C12 合规 + 原始行重算
  - 三必答（`数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`）、`## Evidence Matrix` 七列含 `解释器` 行
  - C1 结论行格式（行首「结论：」）、C2 只读 URI、C3 禁 git add ./-A、C4 冻结 m=731/α 未改、C5 方向 positive 不翻向、C6 seat_uid 沿 AR-041、C7 hm_map 不进主判、C8 样本底不降门槛、C9 无事件不补零、C10 禁姓名哈希、C11 trailing 只用 trade_date<e 行、C12 evidence MD5 与实物一致

### §三-B 非阻塞观察项（R1–R3，记录不阻塞）

- **R1（非阻塞）**：PIT 过滤偏差：`_collect_events`（line 218）未过 `stock_tradability` PIT 过滤（n_events 17930/30231 为未过滤值；probe PIT 过滤后 10437/17318 均 ≥ 60；两格 FAIL 结论不受影响）
- **R2（非阻塞）**：C-2 来源偏差：`_compute_c1_c2_values` C-2 `dzjy_inst_net_30d` 来源为 `stock_lhb_seat_history WHERE seat_type='institution'` 而非冻结 C-2 定义 `stock_dzjy_detail`（仅 G7 诊断，corr_max 0.607/-0.270 均 ≤ 0.8）
- **R3（非阻塞）**：decay 默认值：screen lines 522/524 在样本不足时 decay 默认 0.5，可能掩盖 G6（本批两格均实算 > 0.5 未触发）

### 结论分级

- **PASS**：A1–A6 全 PASS → 复核报告结论 `PASS`
- **PASS_WITH_CAVEAT**：A1–A6 全 PASS、存在不影响结论的记录项
- **FAIL**：任一 A 项不成立；fail-closed

## 四、交付物

| 交付物 | 路径 |
|---|---|
| 复核报告 | `虚拟团队/流转/复核报告-SL-QA-174-独立复核-SL-DEV-073-SL4席位轴screen执行-测试质量.md` |
| 证据 | `data/slqa174/`（独立复跑输出；只增不删） |

## 五、红线摘要

R1 禁前视；R2 只读生产库；R3 复权口径唯一；R6 禁改冻结口径/m/门槛；R7 禁 git add ./-A；R11 独立复核。**不改 `data/trials_ledger.json`（729 不动；结案后由守门人写回 729→731）**。

## 六、验收命令清单

| 编号 | 命令 | 期望 |
|---|---|---|
| E1 | `.venv/bin/python scripts/sldev073_sl4_screen.py calibrate` | rc=0 |
| E2 | `.venv/bin/python scripts/sldev073_sl4_screen.py screen --frozen-batch SL2-SL4-01` | rc=0 |
| E3 | `.venv/bin/python -m pytest tests/test_sldev073_sl4.py -v` | rc=0, 39/39 |
| E4 | `.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/交付-SL-DEV-073-SL4席位轴screen执行-开发.md` | rc=0 |
| E5 | `md5sum scripts/sldev073_sl4_screen.py tests/test_sldev073_sl4.py data/sldev073/screen_result.json` | 一致 |

---

*派单：策略线守门人 · 2027-01-02 · SL-512 · R11 独立复核 SL-DEV-073*
