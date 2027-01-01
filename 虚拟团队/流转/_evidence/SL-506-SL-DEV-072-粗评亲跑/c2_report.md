# C-2 dzjy_inst_net_30d IS 检验报告（批次 SL2-C2-01）

## 口径披露（冻结）
- 因子：dzjy_inst_net_30d（大宗机构专用席位轴，适配；源表 stock_dzjy_detail）
- 构造：窗口 [rb-29, rb]（30 自然日含端点）内该票大宗行；截面 = 任一侧含「机构专用」的票；分子 = 买含卖不含金额 − 卖含买不含金额（两侧均含不计分子，自相抵）；分母 = 该票窗口内全部大宗行 deal_amount 之和
- 过滤：PIT 双表交集，`MIN_N=30`（不足不产出截面）
- 方向：预注册 `positive`，直接判 F = dzjy_inst_net_30d（`flip_allowed=false`，不得事后翻向）
- 持有期：H=5；IS 窗 2024-11-01~2026-11-20；数据起点 2024-05-01；样本：periods=493，observations=39460
- 格数：1 格（factor_cells=1，combo_layer_cells=0，m_batch=1，m_cum=728，m=729）
- α_Bonf = 0.05/m = 6.85871056e-05（z_equiv=3.981135）；154 并列披露对照（剔除组合层 84）m=645，alpha'=7.75193798e-05（z_equiv=3.951942）；主判只认 α_Bonf
- 154 裁定两列并列披露：主列（m=729）与对照列（m=645）并列，不互相替代；Holm/BH 仅诊断不替代 Bonferroni 主判
- 样本量前置门：2020+ PIT 月度调仓日 inc≥50 期数 = 69/84（≥60 放行；probe 留痕）

## 逐门结论（G1–G7）

| 门 | 指标值 | 门槛 | 结论 |
|---|---|---|---|
| G1 | IC=0.0047395，RankIC=-0.00341627 | IC>=0.03 且 RankIC>=0.03 | false |
| G2 | ICIR_ann=0.285836 | ICIR_ann>=0.5 | false |
| G3 | t_eff=0.401393 | |t_eff|>=2 | false |
| G4 | monotonicity=-0.00344828 | diagnostic only | 诊断 |
| G5 | g5_ret_used=0.00134794 | net_ret_slip10>0 | true |
| G6 | decay=0.23616 | decay>=0.5 (windows 1/5/10/20, >=186 periods) | false |
| G7 | corr_max=0.501506 | diagnostic |corr|<=0.7 vs gtja191_171 | true |

## 指标明细

| 口径 | IC | RankIC | ICIR_ann | t_eff | p_value |
|---|---|---|---|---|---|
| F = dzjy_inst_net_30d（入 G1–G7） | 0.0047395 | -0.00341627 | 0.285836 | 0.401393 | 0.688131 |
| raw dzjy_inst_net_30d（报告并列） | 0.0047395 | -0.00341627 | 0.285836 | 0.401393 | 0.688131 |

## decay 曲线（1/3/5/10/20，统计标签开放价口径，仅诊断）

| horizon | periods | mean_ic | mean_rankic |
|---|---|---|---|
| 1 | 493 | 0.000283772 | -0.00241847 |
| 3 | 493 | 0.00376026 | -0.00347558 |
| 5 | 493 | 0.0047395 | -0.00341627 |
| 10 | 488 | 0.00687973 | -0.00249878 |
| 20 | 478 | 0.00127982 | -0.00342584 |

- 有效期：493 交易日（要求 ≥186），pending=false
- OOS 标注：同段 OOS 仅标注，不作新证据，不消耗 R3 计数

## G4 / G7 诊断
- G4 单调性（diagnostic）：-0.00344828
- G7 相关性（diagnostic）：corr_max=0.501506，correlations=None

## Holm / BH 诊断（不替代 Bonferroni 主判）
- Holm：m=None，passed=[]
- BH：m=None，passed=[]

## 冻结与确定性
- 冻结件 MD5：fd60d7898c51428db8e54665a0d6abbd（虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md）
- 名册 MD5：04052a731d72fd7bdc2da32709bc7522（虚拟团队/流转/附件-C2-dzjy_inst_net_30d预注册名册-守门人.json）
- 账本 MD5：b9b277618a85bc894984f9e604cce0e3（data/trials_ledger.json）
- 样本起点：DATA_START=2024-05-01，回看窗口 30 自然日
- 脚本参数冻结：batch=SL2-C2-01，m=729，alpha_bonf=6.85871056e-05，alpha_sensitivity_ex84=7.75193798e-05；结果 JSON 无时间戳（确定性）

## 结论
- 过门数：1/5；`passed=false`，`rejected=true`，淘汰理由：G1 否决（IC≥0.03 且 RankIC≥0.03，不取绝对值、不翻转）; G2 否决（年化 ICIR<0.5）; G3 否决（|t_eff|<2）; G6 否决（decay<0.5 或早期样本不足）; Bonferroni 主判不显著（p=0.688 > α_Bonf=6.85871e-05）
