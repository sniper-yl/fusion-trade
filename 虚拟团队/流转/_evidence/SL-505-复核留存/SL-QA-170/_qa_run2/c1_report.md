# C-1 zb_cnt_30d IS 检验报告（批次 SL2-C1-01）

- 因子：`zb_cnt_30d`（炸板轴 · 适配，`stock_zhaaban`，30 自然日 `[rb-29, rb]` 含端点，同日同码去重计 1，无事件不入截面，与 PIT 名册交集后 `MIN_N=30`）
- 方向：预注册 `negative`，检验用正向等价 `F = -zb_cnt_30d`（`flip_allowed=false`，不得事后翻向）
- 持有期：H=5；IS 窗口：2024-11-01 ~ 2026-11-20；数据起点：2024-05-01（LOOKBACK_DAYS=130）
- 格数：1 格（factor_cells=1，combo_layer_cells=84，m_batch=85，m_cum=643，m=728）

## 多重检验与 154 裁定双列披露

- 主判列（计入组合层 84）：m=728，`alpha_Bonf=0.05/728=6.86813186813e-05`（z≈3.9808）
- 对照列（不计组合层 84，敏感性披露，不替代主判）：m=644，`alpha_sensitivity_ex84=0.05/644=7.76397515528e-05`（z≈3.9516）
- `sensitivity_downgrade=false`（主判过而对照不过时为 true，降级警示）
- Holm / BH（FDR 0.05）仅诊断输出，不替代 Bonferroni 主判

## 样本

- periods=493，observations=105085，MIN_N=30，signal_dates=493
- 不足 MIN_N 被丢弃日期数=0，无事件票排除累计=1250089

## 主检验列（同时列 raw zb_cnt_30d 与 F = -zb_cnt_30d）

| 口径 | IC | RankIC | ICIR_ann | t_eff | p_value |
|---|---|---|---|---|---|
| F = -zb_cnt_30d（入 G1–G7） | 0.0128065 | 0.0260765 | 0.934316 | 1.31204 | 0.189506 |
| raw zb_cnt_30d（报告并列） | -0.0128065 | -0.0260765 | -0.934316 | -1.31204 | 0.189506 |

- Bonferroni 主判：`bonferroni_pass=false`（p=0.189506 vs alpha_Bonf=6.86813186813e-05）
- 最终结论：`passed=false`，`rejected=true`，淘汰理由：G1 否决（IC≥0.03 且 RankIC≥0.03，不取绝对值、不翻转）; G3 否决（|t_eff|<2）; Bonferroni 主判不显著（p=0.19 > α_Bonf=6.86813e-05）

## 逐门结论（G1–G7）

| 门 | 结论 | 值 | 门槛/说明 |
|---|---|---|---|
| G1 | false | IC=0.0128065, RankIC=0.0260765 | IC>=0.03 and RankIC>=0.03 |
| G2 | true | 0.934316 | icir_ann>=0.5 |
| G3 | false | 1.31204 | |t_eff|>=2 (Newey-West) |
| G4 | 诊断 | monotonicity=-0.0373225 | diagnostic only |
| G5 | true | net_ret=0.00414259 | net_ret>0 |
| G6 | true | decay=61.5206 | decay>=0.5 (windows 1/5/10/20, >=186) |
| G7 | true | corr_max=0.261406 | diagnostic |corr|<=0.7 vs gtja191_171 |
| Bonferroni | false | p=0.189506 | p<=alpha_bonf=6.86813186813e-05 |

## G4 / G7 诊断输出（非阻塞）

- G4 单调性诊断（仅输出不卡）：monotonicity=-0.0373225
- G7 相关性/中性化诊断（对照 custom_factor_registry 唯一登记行 gtja191_171）：corr_max=0.261406，gate=true

## 淘汰理由

- G1 否决（IC≥0.03 且 RankIC≥0.03，不取绝对值、不翻转）; G3 否决（|t_eff|<2）; Bonferroni 主判不显著（p=0.19 > α_Bonf=6.86813e-05）

## 冻结校验

- 冻结件 MD5=d3b513b7e01930a34c26dfc67d44bc39（虚拟团队/流转/预注册-C1-zb_cnt_30d冻结-守门人.md）
- 名册 MD5=495859f555184501cedfc76ae306d908（虚拟团队/流转/附件-C1-zb_cnt_30d预注册名册-守门人.json）
- 账本 MD5=8d92a57f9b92ae3a32f86b1cc101c844（data/trials_ledger.json，执行方只读未改）
