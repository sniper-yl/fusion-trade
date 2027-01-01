# 盘点报告：SL-DEV-073 · SL4席位轴screen执行-开发

> **单号**：SL-DEV-073（#5111）　**承接角色**：开发（DEV）　**attempt**：1
> **批次**：SL2-SL4-01　**盘点时间**：2027-01-02

## 一、交付物清单

| # | 文件 | 路径 | 行数 | 状态 |
|---|---|---|---|---|
| 1 | screen 脚本 | `scripts/sldev073_sl4_screen.py` | 920 | 新建 |
| 2 | 单元测试 | `tests/test_sldev073_sl4.py` | 240 | 新建 |
| 3 | screen 结果 | `data/sldev073/screen_result.json` | — | 生成 |
| 4 | 交付件 | `虚拟团队/流转/_queue/outbox/SL-DEV-073.1/交付-SL-DEV-073-SL4席位轴screen执行-开发.md` | — | 新建 |
| 5 | 验收命令清单 | `虚拟团队/流转/_queue/outbox/SL-DEV-073.1/验收命令清单.json` | — | 新建 |
| 6 | 证据文件 | `data/sldev073/evidence/E1-E5` | 5 文件 | 生成 |
| 7 | 盘点报告 | `虚拟团队/流转/盘点报告-SL-DEV-073-SL4席位轴screen执行-开发.md` | — | 新建 |

## 二、脚本架构

### `scripts/sldev073_sl4_screen.py`

**子命令**：
- `calibrate`：G-4 冻结指纹校验（7 文件 MD5）+ 名册一致性（12 项）+ trials_ledger 校验（trial_cells=729）+ sl1-regression 回归
- `screen --frozen-batch SL2-SL4-01`：事件型 IS 过筛

**关键函数**：
- `_verify_fingerprints()` — 校验 7 个 G-4 冻结指纹
- `_verify_roster()` — 校验名册 JSON（batch/factors/totals/direction/flip）
- `_verify_ledger()` — 校验 trials_ledger.json 的 r6_ledger.trial_cells=729
- `_run_sl1_regression()` — 跑 SL-2 panel screen sl1-regression 子命令
- `_collect_events(con)` — 收集 IS 窗口龙虎榜事件 (code, e)
- `_get_forward_returns(con, events, td)` — 计算前向收益（e close → as_of open → H=5 → open exit）
- `_compute_c1_c2_values(con, events, td)` — 计算 C-1/C-2 因子参考值（G7）
- `_preload_hot_seat_index(con, td)` — 一次性预加载热席位索引
- `_evaluate_event_factor(fid, fv, ret, c1_c2)` — 单因子 G1–G7 + Bonferroni 评估
- `cmd_calibrate(args)` — calibrate 子命令入口
- `cmd_screen(args)` — screen 子命令入口

### `tests/test_sldev073_sl4.py`

**39 项测试**，6 个测试类：
- `TestG4Fingerprints`（8 项）：G-4-1 ~ G-4-7 + all_pass
- `TestRosterLedger`（4 项）：名册 + 账本一致性
- `TestAlphaDisclosure`（11 项）：α_Bonf / α_sensitivity / m / m_cum / m_batch / m_prime / direction / flip / H / G7 阈值 / min_events
- `TestGates`（9 项）：G1 pass/fail、G5 pass/fail、G7 pass/fail、Bonferroni α 披露、空输入、事件数 caliber
- `TestDeterminism`（2 项）：同输入同输出、冻结参数常量
- `TestScreenResult`（5 项）：screen_result.json 结构校验

## 三、冻结参数

| 参数 | 值 | 来源 |
|---|---|---|
| batch | SL2-SL4-01 | 名册 |
| m_cum | 729 | 名册 totals |
| combo_layer_cells | 0 | 名册 totals |
| m_batch | 2 | 名册 totals |
| m | 731 | 名册 totals |
| α_Bonf | 0.05/731 = 6.839945280437756e-05 | 0.05/m |
| m_prime_ex84 | 647 | 名册 totals |
| α_sensitivity_ex84 | 0.05/647 = 7.727975270479135e-05 | 0.05/m' |
| direction | positive | 名册 factors |
| flip_allowed | false | 名册 factors |
| H | 5 | sl4_lhb_seat.py |
| IS | 2024-11-01 ~ 2026-11-20 | sl4_lhb_seat.py |
| DATA_START | 2024-05-01 | sl4_lhb_seat.py |
| min_events | 60 | 名册 factors |
| G7 阈值 | 0.8 | 派单（SL-4 专用） |

## 四、G-4 指纹校验结果

| # | MD5 | 状态 |
|---|---|---|
| G-4-1 | f8e2c316a16ab4d4881376bcbee98987 | OK |
| G-4-2 | 566d9c56c7a208e0d32cf23b9715b2ea | OK |
| G-4-3 | 26f508a122be1084b29c74d600fc5660 | OK |
| G-4-4 | d0e973b8b8f1378ebcdbcbcbc225993a | OK |
| G-4-5 | 2119abf89c126f1254103e3f14c4e8b2 | OK |
| G-4-6 | ba68616698d05ccd3b886864289230a2 | OK |
| G-4-7 | 4d6e74df640f324244fd7d871e11a56e | OK |

## 五、执行结果

### calibrate：rc=0 PASS

- G-4 指纹：7/7 OK
- 名册一致性：12/12 OK
- trials_ledger：trial_cells=729 OK
- sl1-regression：rc=0, all_match=true

### screen：rc=0 PASS

- 冻结校验：全 OK
- 事件数：31831（IS 窗口）
- 有效收益事件数：30958

| 因子 | n_events | IC | RankIC | ICIR_ann | t_eff | G1 | G2 | G3 | G4 | G5 | G6 | G7 | Bonf | all_pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lhb_inst_net_ratio | 17930 | 0.0163 | 0.0207 | 0.7691 | 1.0801 | F | T | F | T | F | T | T | F | False |
| lhb_hotseat_follow | 30231 | -0.0162 | -0.0315 | -0.9987 | -1.4025 | F | F | F | F | F | T | T | F | False |

两格因子均未通过 Bonferroni 主判（p >> α_Bonf=6.84e-05），all_pass=False。

### 单元测试：rc=0 PASS

39 项全部通过。

## 六、事件型 vs 截面型差异

| 维度 | SL-2（截面型） | SL-4（事件型） |
|---|---|---|
| 观测单位 | 逐日截面 (code, date) | 事件 (code, e) |
| 权重 | 截面等权 | 事件等权 |
| 零填充 | 是（全市场） | 否（无事件不入集） |
| IC 计算 | 逐日截面 IC 序列 | 逐日分组事件 IC 序列 |
| G7 阈值 | 0.7 | 0.8 |
| 因子来源 | panel_engine | sl4_lhb_seat.py |
| 收益锚 | 日 close→next open→H=5→open | e close→as_of open→H=5→open |

## 七、约束遵守

- ✅ 只读 URI `file:...?mode=ro&immutable=1`，零写库
- ✅ 未修改 `data/trials_ledger.json`
- ✅ 未修改 `src/factors/sl4_lhb_seat.py`、`src/factors/sl2_screen_engine.py` 等现有代码
- ✅ 未 commit git
- ✅ 未写 DONE 文件
- ✅ 未 claim/seal/return tickets
- ✅ 未使用 `git add .` / `git add -A`
- ✅ 所有 Python 命令使用 `.venv/bin/python`

## 八、问题与备注

1. 两格 SL-4 因子均未通过 Bonferroni 主判，这是实证结果而非代码问题。龙虎榜席位信号在 IS 窗口内 IC 弱且方向不稳定（lhb_hotseat_follow 方向为 negative），与冻结方向 positive 不一致。
2. G7 相关性诊断：两格因子与 C-1/C-2 因子的 Spearman 相关 |ρ| 均 ≤ 0.8，通过 G7。
3. 脚本完整复现 SL-2 的 G1–G7 门逻辑，适配事件型检验（逐日分组 IC 序列、事件等权、无零填充）。
