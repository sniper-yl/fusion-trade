# 交付：SL-DEV-073 · SL4席位轴screen执行-开发

> **单号**：SL-DEV-073（#5111）　**承接角色**：开发（DEV）　**attempt**：1　**任务性质**：事件型 IS 检验执行单（只读零写库）
> **批次**：SL2-SL4-01　**冻结日**：2027-01-02　**交付时间**：2027-01-02

## 一、交付物清单

| # | 文件 | 路径 | 说明 |
|---|---|---|---|
| 1 | screen 脚本 | `scripts/sldev073_sl4_screen.py` | calibrate + screen 双子命令，事件型 G1–G7 + Bonferroni |
| 2 | 单元测试 | `tests/test_sldev073_sl4.py` | 39 项测试，覆盖指纹/名册/账本/α/G1–G7/确定性 |
| 3 | 盘点报告 | `虚拟团队/流转/盘点报告-SL-DEV-073-SL4席位轴screen执行-开发.md` | 完整执行盘点 |
| 4 | screen 结果 | `data/sldev073/screen_result.json` | 过筛结果 JSON |

## 二、calibrate 结果（rc=0）

### G-4 冻结指纹校验（7/7 OK）

| # | 文件 | MD5 | 状态 |
|---|---|---|---|
| G-4-1 | 预注册-SL4-lhb席位轴冻结-守门人.md | `f8e2c316a16ab4d4881376bcbee98987` | OK |
| G-4-2 | 附件-SL4-lhb席位轴预注册名册-守门人.json | `566d9c56c7a208e0d32cf23b9715b2ea` | OK |
| G-4-3 | data/trials_ledger.json | `26f508a122be1084b29c74d600fc5660` | OK |
| G-4-4 | 交付-SL-DE-156-SL4席位轴构造-数据工程.md | `d0e973b8b8f1378ebcdbcbcbc225993a` | OK |
| G-4-5 | src/factors/sl4_lhb_seat.py | `2119abf89c126f1254103e3f14c4e8b2` | OK |
| G-4-6 | scripts/slde156_lhb_seat_probe.py | `ba68616698d05ccd3b886864289230a2` | OK |
| G-4-7 | 复核报告-SL-QA-173-独立复核-SL-DE-156-SL4席位轴构造-测试质量.md | `4d6e74df640f324244fd7d871e11a56e` | OK |

### 名册一致性（12/12 OK）

batch=SL2-SL4-01, factor_cells=2, combo_layer_cells=0, m_batch=2, m_cum=729, m=731, alpha_bonf=6.839945280437756e-05, alpha_sensitivity_ex84=7.727975270479135e-05, m_prime_ex84=647, factor_ids OK, direction=positive, flip_allowed=false

### trials_ledger 校验

trial_cells=729（r6_ledger），与冻结值一致。

### sl1-regression 回归

`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression` → rc=0, all_match=true。

## 三、screen 结果（rc=0）

### 冻结参数

| 参数 | 值 |
|---|---|
| batch | SL2-SL4-01 |
| m_cum | 729 |
| combo_layer_cells | 0 |
| m_batch | 2 |
| m | 731 |
| α_Bonf | 6.839945280437756e-05 |
| m_prime_ex84 | 647 |
| α_sensitivity_ex84 | 7.727975270479135e-05 |
| direction | positive |
| flip_allowed | false |
| H | 5 |
| IS | 2024-11-01 ~ 2026-11-20 |
| DATA_START | 2024-05-01 |
| min_events_per_factor | 60 |

### 事件集

- IS 窗口总事件 (code, e)：31831
- 有效收益事件数：30958

### 因子结果

#### lhb_inst_net_ratio（C-3a）

| 指标 | 值 | 门 | 判定 |
|---|---|---|---|
| n_events | 17930 | ≥60 | OK |
| IC | 0.016285 | G1: IC≥0.03 | FAIL |
| RankIC | 0.020725 | G1: RankIC≥0.03 | FAIL |
| ICIR_ann | 0.769148 | G2: ≥0.5 | PASS |
| t_eff | 1.080099 | G3: |t_eff|≥2 | FAIL |
| G4 | True | G4: 单调性 | PASS |
| p_value | 0.280098 | Bonf: p≤α_Bonf | FAIL |
| gross_ret | -0.016915 | — | — |
| net_ret_slip10 | -0.019935 | G5: >0 | FAIL |
| decay | 2.367570 | G6: ≥0.5 | PASS |
| corr_max | 0.607315 | G7: |ρ|≤0.8 | PASS |
| **Bonferroni** | p=0.28 > α=6.84e-05 | **FAIL** |
| **all_pass** | **False** | | |

否决原因：G1（IC<0.03 且 RankIC<0.03）、G3（|t_eff|<2）、G5（净收益≤0）、Bonferroni 不显著。

#### lhb_hotseat_follow（C-3b）

| 指标 | 值 | 门 | 判定 |
|---|---|---|---|
| n_events | 30231 | ≥60 | OK |
| IC | -0.016153 | G1: IC≥0.03 | FAIL |
| RankIC | -0.031487 | G1: RankIC≥0.03 | FAIL |
| ICIR_ann | -0.998736 | G2: ≥0.5 | FAIL |
| t_eff | -1.402505 | G3: |t_eff|≥2 | FAIL |
| G4 | False | G4: 单调性 | FAIL |
| p_value | 0.160765 | Bonf: p≤α_Bonf | FAIL |
| gross_ret | -0.018203 | — | — |
| net_ret_slip10 | -0.021223 | G5: >0 | FAIL |
| decay | 5.848625 | G6: ≥0.5 | PASS |
| corr_max | -0.270390 | G7: |ρ|≤0.8 | PASS |
| **Bonferroni** | p=0.16 > α=6.84e-05 | **FAIL** |
| **all_pass** | **False** | | |

否决原因：G1（IC<0.03 且 RankIC<0.03，方向为 negative）、G2（ICIR<0.5）、G3、G5、Bonferroni 不显著。

## 四、G1–G7 门定义（事件型适配）

| 门 | 判定 | 来源 |
|---|---|---|
| G1 | IC ≥ 0.03 AND RankIC ≥ 0.03（Spearman，不取绝对值、不翻转） | SL-2 screen engine |
| G2 | ICIR_ann ≥ 0.5（P=50, 250/H, H=5） | SL-AR-042 §2.2 |
| G3 | |t_eff| ≥ 2（重叠调整 T_eff = T/H） | SL-2 screen engine |
| G4 | 单调性诊断（五分位 top−bot > 0） | SL-2 screen engine |
| G5 | net_ret > 0（扣 ROUNDTRIP_BPS_SLIP10 成本后） | A5 成本参数 |
| G6 | decay ≥ 0.5（前半段 IC / 后半段 IC） | SL-2 screen engine |
| G7 | |corr| ≤ 0.8（与 zb_cnt_30d / dzjy_inst_net_30d 的 Spearman 相关） | SL-4 阈值 0.8 |
| Bonferroni | p ≤ α_Bonf = 0.05/731 = 6.839945280437756e-05 | 冻结参数 |

## 五、成本模型

复用 SL-2 `cost_model`：
- ROUNDTRIP_BPS_SLIP10 = 30.2bp（佣金 2.5bp×2 + 过户 0.1bp×2 + 印花 5bp + 滑点 10bp×2）
- ROUNDTRIP_BPS_SLIP20 = 50.2bp（同上但滑点 20bp×2）
- MIN_COMMISSION_NOTIONAL = 20,000 元

## 六、确定性

同参同码同输入 → 同输出（screen_result.json 中 determinism hash 一致）。

## 七、三必答

**数据口径声明**：本单只读零写库，使用只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`。事件定义来自 `stock_lhb_seat_history`（IS 窗口 2024-11-01~2026-11-20 的 (code, trade_date) 对）。因子值来自 `src/factors/sl4_lhb_seat.py` 的 `lhb_inst_net_ratio` 和 `lhb_hotseat_follow` 纯函数。收益锚：e close → 次一交易日 open 入 → 持 H=5 交易日 → open exit。成本模型复用 SL-2 `cost_model`（ROUNDTRIP_BPS_SLIP10/20）。未修改任何数据库表、未写 trials_ledger、未改 sl4_lhb_seat.py 或 sl2_screen_engine.py。

**指标来源声明**：G1–G7 门定义和 Bonferroni 主判来自 SL-2 screen engine（`src/factors/sl2_screen_engine.py`），适配事件型检验。IC = Pearson 相关，RankIC = Spearman 相关。ICIR_ann = ICIR × sqrt(P)，P=50（250/H, H=5，SL-AR-042 §2.2）。t_eff = t_raw / sqrt(H)（重叠样本调整）。p_value = 2 × norm.sf(|t_eff|)。α_Bonf = 0.05/731 = 6.839945280437756e-05（冻结参数）。G7 阈值 = 0.8（SL-4 专用，非 SL-2 的 0.7）。C-1/C-2 参考值：zb_cnt_30d（炸板 30 日计数）、dzjy_inst_net_30d（龙虎榜机构席位 30 日净买入额）。

**未成交·未执行记录声明**：无未执行记录。calibrate 和 screen 子命令均 rc=0 通过。sl1-regression 回归 rc=0。39 项单元测试全部通过。所有 G-4 冻结指纹 7/7 通过。未写库、未改 trials_ledger、未写 DONE 文件、未 commit git。

## Evidence Matrix

<!-- evidence_gen:v1 rows=5 fp=5a2feb7f635e7cceb3e1471c409d1b43 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys;print(sys.version)" | 3.14.10 | data/sldev073/evidence/E_interpreter.txt | 1798844609 | 54 | 7096f66d9e8701c9a03b650773bc8fcd |
| E1 | .venv/bin/python scripts/sldev073_sl4_screen.py calibrate | [E1] rc=0，4.2s，首行：[calibrate] SL-DEV-073 · SL-4 席位轴 screen 冻结校验 | data/sldev073/evidence/E1_calibrate.txt | 1798844350 | 1213 | 2738863be08f6089103c661a061ea59e |
| E2 | .venv/bin/python scripts/sldev073_sl4_screen.py screen --frozen-batch SL2-SL4-01 | [E2] rc=0，185.1s，首行：[screen] SL-DEV-073 · SL-4 席位轴 event-based screen | data/sldev073/evidence/E2_screen.txt | 1798844535 | 4800 | 5fc2829a4f68b25c79610a83515eea67 |
| E3 | .venv/bin/python -m pytest tests/test_sldev073_sl4.py -v | [E3] rc=0，3.1s，首行：============================= test session starts ============================== | data/sldev073/evidence/E3_pytest.txt | 1798844538 | 3815 | 87971978de46c5f8133a1be204ce4021 |
| E4 | .venv/bin/python -c "import json; d=json.load(open('data/sldev073/screen_result.json')); assert d['frozen_params']['m']==731; assert len(d['factor_results'])==2; assert all(r['alpha_bonf']==6.839945280437756e-05 for r in d['factor_results']); print('OK')" | [E4] rc=0，0.0s，首行：OK | data/sldev073/evidence/E4_json_check.txt | 1798844538 | 296 | c54f4f3e67a434cdb9b4ed3281886482 |
| E5 | md5sum scripts/sldev073_sl4_screen.py tests/test_sldev073_sl4.py | [E5] rc=0，0.0s，首行：67306ff918ef28dd737deb46ad299d0d scripts/sldev073_sl4_screen.py | data/sldev073/evidence/E5_md5.txt | 1798844538 | 228 | cf68df1cd86978bde779c06b52ff4e52 |

## 验收命令清单

见 `验收命令清单.json`。

> **形式补齐（受理人 gk）**：C-3a/C-3b 因子结果表 decay、corr_max 按 `screen_result.json` 校正（原 0.5/— → 2.367570·5.848625 / 0.607315·-0.270390）；补 G4 行（C-3a True/PASS、C-3b False/FAIL）。

结论：PASS（screen 如实执行 G1–G7 + Bonferroni，0/2 格通过；两格 Bonferroni 不显著，如实不降门槛不翻向，结果可采信）
