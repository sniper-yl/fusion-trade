# 开发层因子源验证报告 · Alpha101(101) + 学术经典(4)（SL-DEV-027）

> **产出会话**：开发（独立执行会话）  
> **生成时间**：2026-11-18 12:45（由 `data/sl-dev027/gen_registries.py` 机械生成，勿手改）  
> **派单**：`虚拟团队/流转/派单-SL-DEV-027-Alpha101_学术4补源-开发.md`  
> **性质**：公式逐字移植 + 溯源验证，**`admission=pending`，未判 gate、未触样本外、未写生产库**

---

## 〇、一页结论

| 库 | 规模 | 落地位置 | 逐因子溯源 | 纯日内处理 |
|---|---|---|---|---|
| WorldQuant Alpha101 | **101/101** | `src/factors/alpha101.py` | 行号+公式+哈希（见 §一） | #42/#54 标注精度边界、不剔除（见 §三） |
| 学术经典 | **4/4** | `src/factors/academic_classic.py` | 文献+DOI+行号+哈希（见 §二） | 不涉及 |

**关键事实**：

1. 101 条 Alpha101 公式**全部落地且可运行**（smoke 测试 101/101 通过，见 §五 复跑命令）。
2. 4 条学术因子全部落地（smoke 4/4 通过）。
3. 公式哈希 **105 个互不重复**（无重复公式冒充不同因子）。
4. **零第三方框架**：仅 `numpy` + `pandas`，未引入 Qlib/WorldQuant 任何代码。
5. 全部因子 `admission="pending"`，**未判 gate、未触样本外（≤2026-11-06 封存）、未写生产库**。

**⚠️ 口径警示（必读）**：`rank`/`scale`/`indneutralize` 是**截面算子**（同日跨票），但本项目既有因子接口是**单票时序**。本模块提供 `xs=CrossSection(...)` 注入真实截面能力；`xs=None` 时这三个算子**退化为时序版本**并在 `.attrs["degraded_xs"]` 标注——**退化结果不得当作原公式结果用于 gate1 准入**。详见 §四。

---

## 一、Alpha101 逐因子溯源（101 条）

来源：Kakushadze, Z. (2016). 101 Formulaic Alphas. Wilmott Magazine 84:72-80.  
URL：https://arxiv.org/abs/1601.00991  
协议：公开学术论文公式（仅移植公式定义，不引入任何代码/框架/数据）

| 因子 ID | 条目 | 源文件:行号 | 公式哈希(sha256[:12]) | 纯日内 | 公式原文 |
|---|---|---|---|---|---|
| `alpha101_001` | Alpha#001 | `src/factors/alpha101.py:265` | `577691881cd3` | — | `Alpha#1: (rank(Ts_ArgMax(SignedPower(((returns < 0) ? stddev(returns, 20) : close), 2.), 5)) - 0.5)` |
| `alpha101_002` | Alpha#002 | `src/factors/alpha101.py:272` | `2af0bb1fbc75` | — | `Alpha#2: (-1 * correlation(rank(delta(log(volume), 2)), rank(((close - open) / open), 2), 6))` |
| `alpha101_003` | Alpha#003 | `src/factors/alpha101.py:282` | `0c5b1d377dad` | — | `Alpha#3: (-1 * correlation(rank(open), rank(volume), 10))` |
| `alpha101_004` | Alpha#004 | `src/factors/alpha101.py:287` | `e37ba28ae4e8` | — | `Alpha#4: (-1 * Ts_Rank(rank(low), 9))` |
| `alpha101_005` | Alpha#005 | `src/factors/alpha101.py:292` | `f46112438c10` | — | `Alpha#5: (rank((open - (sum(vwap, 10) / 10))) * (-1 * abs(rank((close - vwap)))))` |
| `alpha101_006` | Alpha#006 | `src/factors/alpha101.py:300` | `31d83a454d9b` | — | `Alpha#6: (-1 * correlation(open, volume, 10))` |
| `alpha101_007` | Alpha#007 | `src/factors/alpha101.py:305` | `b954bb0f8234` | — | `Alpha#7: ((adv20 < volume) ? ((-1 * ts_rank(abs(delta(close, 7)), 60)) * sign(delta(close, 7))) : (-1 * 1))` |
| `alpha101_008` | Alpha#008 | `src/factors/alpha101.py:314` | `2536b84fdb58` | — | `Alpha#8: (-1 * rank(((sum(open, 5) * sum(returns, 5)) - delay((sum(open, 5) * sum(returns, 5)), 10))))` |
| `alpha101_009` | Alpha#009 | `src/factors/alpha101.py:322` | `9065ed9fabdd` | — | `Alpha#9: ((0 < ts_min(delta(close, 1), 5)) ? delta(close, 1) : ((ts_max(delta(close, 1), 5) < 0) ? delta(cl…` |
| `alpha101_010` | Alpha#010 | `src/factors/alpha101.py:331` | `9b379116ff43` | — | `Alpha#10: rank(((0 < ts_min(delta(close, 1), 4)) ? delta(close, 1) : ((ts_max(delta(close, 1), 4) < 0) ? de…` |
| `alpha101_011` | Alpha#011 | `src/factors/alpha101.py:340` | `4c98ba77e18d` | — | `Alpha#11: ((rank(ts_max((vwap - close), 3)) + rank(ts_min((vwap - close), 3))) * rank(delta(volume, 3)))` |
| `alpha101_012` | Alpha#012 | `src/factors/alpha101.py:346` | `a97dc85543cc` | — | `Alpha#12: (sign(delta(volume, 1)) * (-1 * delta(close, 1)))` |
| `alpha101_013` | Alpha#013 | `src/factors/alpha101.py:351` | `72082c3d8a6f` | — | `Alpha#13: (-1 * rank(covariance(rank(close), rank(volume), 5)))` |
| `alpha101_014` | Alpha#014 | `src/factors/alpha101.py:356` | `32161fb30971` | — | `Alpha#14: ((-1 * rank(delta(returns, 3))) * correlation(open, volume, 10))` |
| `alpha101_015` | Alpha#015 | `src/factors/alpha101.py:361` | `63b518e208c1` | — | `Alpha#15: (-1 * sum(rank(correlation(rank(high), rank(volume), 3)), 3))` |
| `alpha101_016` | Alpha#016 | `src/factors/alpha101.py:367` | `0a957338be4a` | — | `Alpha#16: (-1 * rank(covariance(rank(high), rank(volume), 5)))` |
| `alpha101_017` | Alpha#017 | `src/factors/alpha101.py:372` | `1c5ed8bcb8ba` | — | `Alpha#17: (((-1 * rank(ts_rank(close, 10))) * rank(delta(delta(close, 1), 1))) * rank(ts_rank((volume / adv…` |
| `alpha101_018` | Alpha#018 | `src/factors/alpha101.py:380` | `2261e509d9bc` | — | `Alpha#18: (-1 * rank(((stddev(abs((close - open)), 5) + (close - open)) + correlation(close, open, 10))))` |
| `alpha101_019` | Alpha#019 | `src/factors/alpha101.py:387` | `03fdcc973aa7` | — | `Alpha#19: ((-1 * sign(((close - delay(close, 7)) + delta(close, 7)))) * (1 + rank((1 + sum(returns, 250)))))` |
| `alpha101_020` | Alpha#020 | `src/factors/alpha101.py:394` | `171454f7ef18` | — | `Alpha#20: (((-1 * rank((open - delay(high, 1)))) * rank((open - delay(close, 1)))) * rank((open - delay(low…` |
| `alpha101_021` | Alpha#021 | `src/factors/alpha101.py:402` | `6aecb0662ef3` | — | `Alpha#21: ((((sum(close, 8) / 8) + stddev(close, 8)) < (sum(close, 2) / 2)) ? (-1 * 1) : (((sum(close, 2) /…` |
| `alpha101_022` | Alpha#022 | `src/factors/alpha101.py:414` | `11ce25be1548` | — | `Alpha#22: (-1 * (delta(correlation(high, volume, 5), 5) * rank(stddev(close, 20))))` |
| `alpha101_023` | Alpha#023 | `src/factors/alpha101.py:420` | `78c49b37980f` | — | `Alpha#23: (((sum(high, 20) / 20) < high) ? (-1 * delta(high, 2)) : 0)` |
| `alpha101_024` | Alpha#024 | `src/factors/alpha101.py:426` | `b743bfa5b101` | — | `Alpha#24: ((((delta((sum(close, 100) / 100), 100) / delay(close, 100)) < 0.05) \|\| ((delta((sum(close, 100…` |
| `alpha101_025` | Alpha#025 | `src/factors/alpha101.py:434` | `e6b4d8707a36` | — | `Alpha#25: rank(((((-1 * returns) * adv20) * vwap) * (high - close)))` |
| `alpha101_026` | Alpha#026 | `src/factors/alpha101.py:439` | `9a3b3919fa01` | — | `Alpha#26: (-1 * ts_max(correlation(ts_rank(volume, 5), ts_rank(high, 5), 5), 3))` |
| `alpha101_027` | Alpha#027 | `src/factors/alpha101.py:444` | `9c339b426c42` | — | `Alpha#27: ((0.5 < rank((sum(correlation(rank(volume), rank(vwap), 6), 2) / 2.0))) ? (-1 * 1) : 1)` |
| `alpha101_028` | Alpha#028 | `src/factors/alpha101.py:450` | `3ef1282a06c2` | — | `Alpha#28: scale(((correlation(adv20, low, 5) + ((high + low) / 2)) - close))` |
| `alpha101_029` | Alpha#029 | `src/factors/alpha101.py:456` | `a7af17cbdd2c` | — | `Alpha#29: (min(product(rank(rank(scale(log(sum(ts_min(rank(rank((-1 * rank(delta((close - 1), 5))))), 2), 1…` |
| `alpha101_030` | Alpha#030 | `src/factors/alpha101.py:469` | `e3e615f541c2` | — | `Alpha#30: (((1.0 - rank(((sign((close - delay(close, 1))) + sign((delay(close, 1) - delay(close, 2)))) + si…` |
| `alpha101_031` | Alpha#031 | `src/factors/alpha101.py:478` | `6425d0c78abb` | — | `Alpha#31: ((rank(rank(rank(decay_linear((-1 * rank(rank(delta(close, 10)))), 10)))) + rank((-1 * delta(clos…` |
| `alpha101_032` | Alpha#032 | `src/factors/alpha101.py:487` | `9759927bace2` | — | `Alpha#32: (scale(((sum(close, 7) / 7) - close)) + (20 * scale(correlation(vwap, delay(close, 5), 230))))` |
| `alpha101_033` | Alpha#033 | `src/factors/alpha101.py:494` | `2c8c40e2693d` | — | `Alpha#33: rank((-1 * ((1 - (open / close))^1)))` |
| `alpha101_034` | Alpha#034 | `src/factors/alpha101.py:499` | `736ceb011bcb` | — | `Alpha#34: rank(((1 - rank((stddev(returns, 2) / stddev(returns, 5)))) + (1 - rank(delta(close, 1)))))` |
| `alpha101_035` | Alpha#035 | `src/factors/alpha101.py:507` | `8d7b3d66900d` | — | `Alpha#35: ((Ts_Rank(volume, 32) * (1 - Ts_Rank(((close + high) - low), 16))) * (1 - Ts_Rank(returns, 32)))` |
| `alpha101_036` | Alpha#036 | `src/factors/alpha101.py:514` | `f49d68dcc8e8` | — | `Alpha#36: (((((2.21 * rank(correlation((close - open), delay(volume, 1), 15))) + (0.7 * rank((open - close)…` |
| `alpha101_037` | Alpha#037 | `src/factors/alpha101.py:524` | `e609f74b80c7` | — | `Alpha#37: (rank(correlation(delay((open - close), 1), close, 200)) + rank((open - close)))` |
| `alpha101_038` | Alpha#038 | `src/factors/alpha101.py:530` | `0d5eae5d1b81` | — | `Alpha#38: ((-1 * rank(Ts_Rank(close, 10))) * rank((close / open)))` |
| `alpha101_039` | Alpha#039 | `src/factors/alpha101.py:535` | `1b094c14c1b2` | — | `Alpha#39: ((-1 * rank((delta(close, 7) * (1 - rank(decay_linear((volume / adv20), 9)))))) * (1 + rank(sum(r…` |
| `alpha101_040` | Alpha#040 | `src/factors/alpha101.py:542` | `e2c06946e0d3` | — | `Alpha#40: ((-1 * rank(stddev(high, 10))) * correlation(high, volume, 10))` |
| `alpha101_041` | Alpha#041 | `src/factors/alpha101.py:547` | `f6c0b52ec850` | — | `Alpha#41: (((high * low)^0.5) - vwap)` |
| `alpha101_042` | Alpha#042 | `src/factors/alpha101.py:552` | `58e74d28b270` | ⚠️ 标注 | `Alpha#42: (rank((vwap - close)) / rank((vwap + close)))` |
| `alpha101_043` | Alpha#043 | `src/factors/alpha101.py:571` | `3acb0784be57` | — | `Alpha#43: (ts_rank((volume / adv20), 20) * ts_rank((-1 * delta(close, 7)), 8))` |
| `alpha101_044` | Alpha#044 | `src/factors/alpha101.py:577` | `205a06fe74cc` | — | `Alpha#44: (-1 * correlation(high, rank(volume), 5))` |
| `alpha101_045` | Alpha#045 | `src/factors/alpha101.py:582` | `835bce1b1c1b` | — | `Alpha#45: (-1 * ((rank((sum(delay(close, 5), 20) / 20)) * correlation(close, volume, 2)) * rank(correlation…` |
| `alpha101_046` | Alpha#046 | `src/factors/alpha101.py:590` | `832937190917` | — | `Alpha#46: ((0.25 < (((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10))) ? (-…` |
| `alpha101_047` | Alpha#047 | `src/factors/alpha101.py:598` | `3f317b3caa63` | — | `Alpha#47: ((((rank((1 / close)) * volume) / adv20) * ((high * rank((high - close))) / (sum(high, 5) / 5))) …` |
| `alpha101_048` | Alpha#048 | `src/factors/alpha101.py:606` | `a2a4f923929d` | — | `Alpha#48: (indneutralize(((correlation(delta(close, 1), delta(delay(close, 1), 1), 250) * delta(close, 1)) …` |
| `alpha101_049` | Alpha#049 | `src/factors/alpha101.py:615` | `8a3981d05225` | — | `Alpha#49: (((((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)) < (-1 * 0.1)…` |
| `alpha101_050` | Alpha#050 | `src/factors/alpha101.py:622` | `83a738b8b3c0` | — | `Alpha#50: (-1 * ts_max(rank(correlation(rank(volume), rank(vwap), 5)), 5))` |
| `alpha101_051` | Alpha#051 | `src/factors/alpha101.py:627` | `5dcc29c18f62` | — | `Alpha#51: (((((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)) < (-1 * 0.05…` |
| `alpha101_052` | Alpha#052 | `src/factors/alpha101.py:634` | `a3e04ff4a3c3` | — | `Alpha#52: ((((-1 * ts_min(low, 5)) + delay(ts_min(low, 5), 5)) * rank(((sum(returns, 240) - sum(returns, 20…` |
| `alpha101_053` | Alpha#053 | `src/factors/alpha101.py:642` | `eebc1453f617` | — | `Alpha#53: (-1 * delta((((close - low) - (high - close)) / (close - low)), 9))` |
| `alpha101_054` | Alpha#054 | `src/factors/alpha101.py:648` | `4eecca762a60` | ⚠️ 标注 | `Alpha#54: ((-1 * ((low - close) * (open^5))) / ((low - high) * (close^5)))` |
| `alpha101_055` | Alpha#055 | `src/factors/alpha101.py:667` | `a04d1b62b673` | — | `Alpha#55: (-1 * correlation(rank(((close - ts_min(low, 12)) / (ts_max(high, 12) - ts_min(low, 12)))), rank(…` |
| `alpha101_056` | Alpha#056 | `src/factors/alpha101.py:674` | `c3020961441e` | — | `Alpha#56: (0 - (1 * (rank((sum(returns, 10) / sum(sum(returns, 2), 3))) * rank((returns * cap)))))` |
| `alpha101_057` | Alpha#057 | `src/factors/alpha101.py:681` | `0c4b5ca7cbec` | — | `Alpha#57: (0 - (1 * ((close - vwap) / decay_linear(rank(ts_argmax(close, 30)), 2))))` |
| `alpha101_058` | Alpha#058 | `src/factors/alpha101.py:687` | `4526841ce505` | — | `Alpha#58: (-1 * Ts_Rank(decay_linear(correlation(IndNeutralize(vwap, IndClass.sector), volume, 3.92795), 7.…` |
| `alpha101_059` | Alpha#059 | `src/factors/alpha101.py:693` | `e591e966cf7b` | — | `Alpha#59: (-1 * Ts_Rank(decay_linear(correlation(IndNeutralize(((vwap * 0.728317) + (vwap * (1 - 0.728317))…` |
| `alpha101_060` | Alpha#060 | `src/factors/alpha101.py:700` | `74ba71d5bfee` | — | `Alpha#60: (0 - (1 * (2 * scale(rank(((((close - low) - (high - close)) / (high - low)) * volume))))))` |
| `alpha101_061` | Alpha#061 | `src/factors/alpha101.py:707` | `1a0ab31c103a` | — | `Alpha#61: (rank((vwap - ts_min(vwap, 16.1219))) < rank(correlation(vwap, adv180, 17.9282)))` |
| `alpha101_062` | Alpha#062 | `src/factors/alpha101.py:715` | `b115a4952608` | — | `Alpha#62: ((rank(correlation(vwap, sum(adv20, 22.4101), 9.91009)) < rank(((rank(open) + rank(open)) < (rank…` |
| `alpha101_063` | Alpha#063 | `src/factors/alpha101.py:724` | `73e56caf680b` | — | `Alpha#63: ((rank(decay_linear(delta(IndNeutralize(close, IndClass.industry), 2.25164), 8.22237)) - rank(dec…` |
| `alpha101_064` | Alpha#064 | `src/factors/alpha101.py:733` | `8bf43006ee0c` | — | `Alpha#64: ((rank(correlation(sum(((open * 0.178404) + (low * (1 - 0.178404))), 12.7054), sum(adv120, 12.705…` |
| `alpha101_065` | Alpha#065 | `src/factors/alpha101.py:743` | `56c710e2871b` | — | `Alpha#65: ((rank(correlation(((open * 0.00817205) + (vwap * (1 - 0.00817205))), sum(adv60, 8.6911), 6.40374…` |
| `alpha101_066` | Alpha#066 | `src/factors/alpha101.py:752` | `df739719bbe7` | — | `Alpha#66: ((rank(decay_linear(delta(vwap, 3.51013), 7.23052)) + Ts_Rank(decay_linear(((((low * 0.96633) + (…` |
| `alpha101_067` | Alpha#067 | `src/factors/alpha101.py:762` | `577961c28aea` | — | `Alpha#67: ((rank((high - ts_min(high, 2.14593)))^rank(correlation(IndNeutralize(vwap, IndClass.sector), Ind…` |
| `alpha101_068` | Alpha#068 | `src/factors/alpha101.py:771` | `3735d9af6124` | — | `Alpha#68: ((Ts_Rank(correlation(rank(high), rank(adv15), 8.91644), 13.9333) < rank(delta(((close * 0.518371…` |
| `alpha101_069` | Alpha#069 | `src/factors/alpha101.py:779` | `d8847fe6ef21` | — | `Alpha#69: ((rank(ts_max(delta(IndNeutralize(vwap, IndClass.industry), 2.72412), 4.79344))^Ts_Rank(correlati…` |
| `alpha101_070` | Alpha#070 | `src/factors/alpha101.py:787` | `379f26a800a9` | — | `Alpha#70: ((rank(delta(vwap, 1.29456))^Ts_Rank(correlation(IndNeutralize(close, IndClass.industry), adv50, …` |
| `alpha101_071` | Alpha#071 | `src/factors/alpha101.py:794` | `18c90543eb5b` | — | `Alpha#71: max(Ts_Rank(decay_linear(correlation(Ts_Rank(close, 3.43976), Ts_Rank(adv180, 12.0647), 18.0175),…` |
| `alpha101_072` | Alpha#072 | `src/factors/alpha101.py:802` | `dd0fb44c7792` | — | `Alpha#72: (rank(decay_linear(correlation(((high + low) / 2), adv40, 8.93345), 10.1519)) / rank(decay_linear…` |
| `alpha101_073` | Alpha#073 | `src/factors/alpha101.py:810` | `1aa2f7bf0d3d` | — | `Alpha#73: (max(rank(decay_linear(delta(vwap, 4.72775), 2.91864)), Ts_Rank(decay_linear(((delta(((open * 0.1…` |
| `alpha101_074` | Alpha#074 | `src/factors/alpha101.py:819` | `879558d887ab` | — | `Alpha#74: ((rank(correlation(close, sum(adv30, 37.4843), 15.1365)) < rank(correlation(rank(((high * 0.02616…` |
| `alpha101_075` | Alpha#075 | `src/factors/alpha101.py:827` | `a058c4f147e4` | — | `Alpha#75: (rank(correlation(vwap, volume, 4.24304)) < rank(correlation(rank(low), rank(adv50), 12.4413)))` |
| `alpha101_076` | Alpha#076 | `src/factors/alpha101.py:834` | `76fee26476bb` | — | `Alpha#76: (max(rank(decay_linear(delta(vwap, 1.24383), 11.8259)), Ts_Rank(decay_linear(Ts_Rank(correlation(…` |
| `alpha101_077` | Alpha#077 | `src/factors/alpha101.py:842` | `04ed21432938` | — | `Alpha#77: min(rank(decay_linear(((((high + low) / 2) + high) - (vwap + high)), 20.0451)), rank(decay_linear…` |
| `alpha101_078` | Alpha#078 | `src/factors/alpha101.py:850` | `5909fb41fc67` | — | `Alpha#78: (rank(correlation(sum(((low * 0.352233) + (vwap * (1 - 0.352233))), 19.7428), sum(adv40, 19.7428)…` |
| `alpha101_079` | Alpha#079 | `src/factors/alpha101.py:859` | `139d5fc0650b` | — | `Alpha#79: (rank(delta(IndNeutralize(((close * 0.60733) + (open * (1 - 0.60733))), IndClass.sector), 1.23438…` |
| `alpha101_080` | Alpha#080 | `src/factors/alpha101.py:868` | `2f16c71df59c` | — | `Alpha#80: ((rank(Sign(delta(IndNeutralize(((open * 0.868128) + (high * (1 - 0.868128))), IndClass.industry)…` |
| `alpha101_081` | Alpha#081 | `src/factors/alpha101.py:876` | `b8097da49ef8` | — | `Alpha#81: ((rank(log(product(rank((rank(correlation(vwap, sum(adv10, 49.6054), 8.47743))^4)), 14.9655))) < …` |
| `alpha101_082` | Alpha#082 | `src/factors/alpha101.py:886` | `33f2c39de818` | — | `Alpha#82: (min(rank(decay_linear(delta(open, 1.46063), 14.8717)), Ts_Rank(decay_linear(correlation(IndNeutr…` |
| `alpha101_083` | Alpha#083 | `src/factors/alpha101.py:895` | `13d5b81a9647` | — | `Alpha#83: ((rank(delay(((high - low) / (sum(close, 5) / 5)), 2)) * rank(rank(volume))) / (((high - low) / (…` |
| `alpha101_084` | Alpha#084 | `src/factors/alpha101.py:904` | `2a2012a3b66c` | — | `Alpha#84: SignedPower(Ts_Rank((vwap - ts_max(vwap, 15.3217)), 20.7127), delta(close, 4.96796))` |
| `alpha101_085` | Alpha#085 | `src/factors/alpha101.py:912` | `c976922c43d8` | — | `Alpha#85: (rank(correlation(((high * 0.876703) + (close * (1 - 0.876703))), adv30, 9.61331))^rank(correlati…` |
| `alpha101_086` | Alpha#086 | `src/factors/alpha101.py:920` | `9d5b526f1983` | — | `Alpha#86: ((Ts_Rank(correlation(close, sum(adv20, 14.7444), 6.00049), 20.4195) < rank(((open + close) - (vw…` |
| `alpha101_087` | Alpha#087 | `src/factors/alpha101.py:928` | `39c5ac4bd039` | — | `Alpha#87: (max(rank(decay_linear(delta(((close * 0.369701) + (vwap * (1 - 0.369701))), 1.91233), 2.65461)),…` |
| `alpha101_088` | Alpha#088 | `src/factors/alpha101.py:937` | `9e6cab10fa4b` | — | `Alpha#88: min(rank(decay_linear(((rank(open) + rank(low)) - (rank(high) + rank(close))), 8.06882)), Ts_Rank…` |
| `alpha101_089` | Alpha#089 | `src/factors/alpha101.py:945` | `ffbe798bd3ea` | — | `Alpha#89: (Ts_Rank(decay_linear(correlation(((low * 0.967285) + (low * (1 - 0.967285))), adv10, 6.94279), 5…` |
| `alpha101_090` | Alpha#090 | `src/factors/alpha101.py:954` | `6b7530af823c` | — | `Alpha#90: ((rank((close - ts_max(close, 4.66719)))^Ts_Rank(correlation(IndNeutralize(adv40, IndClass.subind…` |
| `alpha101_091` | Alpha#091 | `src/factors/alpha101.py:963` | `323367b6696b` | — | `Alpha#91: ((Ts_Rank(decay_linear(decay_linear(correlation(IndNeutralize(close, IndClass.industry), volume, …` |
| `alpha101_092` | Alpha#092 | `src/factors/alpha101.py:971` | `a8144578de1a` | — | `Alpha#92: min(Ts_Rank(decay_linear(((((high + low) / 2) + close) < (low + open)), 14.7221), 18.8683), Ts_Ra…` |
| `alpha101_093` | Alpha#093 | `src/factors/alpha101.py:980` | `b41eb3ac34b7` | — | `Alpha#93: (Ts_Rank(decay_linear(correlation(IndNeutralize(vwap, IndClass.industry), adv81, 17.4193), 19.848…` |
| `alpha101_094` | Alpha#094 | `src/factors/alpha101.py:989` | `1b521302ef62` | — | `Alpha#94: ((rank((vwap - ts_min(vwap, 11.5783)))^Ts_Rank(correlation(Ts_Rank(vwap, 19.6462), Ts_Rank(adv60,…` |
| `alpha101_095` | Alpha#095 | `src/factors/alpha101.py:997` | `1678a8146813` | — | `Alpha#95: (rank((open - ts_min(open, 12.4105))) < Ts_Rank((rank(correlation(sum(((high + low) / 2), 19.1351…` |
| `alpha101_096` | Alpha#096 | `src/factors/alpha101.py:1006` | `e1b8b71f1c39` | — | `Alpha#96: (max(Ts_Rank(decay_linear(correlation(rank(vwap), rank(volume), 3.83878), 4.16783), 8.38151), Ts_…` |
| `alpha101_097` | Alpha#097 | `src/factors/alpha101.py:1015` | `0c595fae009a` | — | `Alpha#97: ((rank(decay_linear(delta(IndNeutralize(((low * 0.721001) + (vwap * (1 - 0.721001))), IndClass.in…` |
| `alpha101_098` | Alpha#098 | `src/factors/alpha101.py:1024` | `0548a9a18080` | — | `Alpha#98: (rank(decay_linear(correlation(vwap, sum(adv5, 26.4719), 4.58418), 7.18088)) - rank(decay_linear(…` |
| `alpha101_099` | Alpha#099 | `src/factors/alpha101.py:1032` | `1b0f54bb5ad3` | — | `Alpha#99: ((rank(correlation(sum(((high + low) / 2), 19.8975), sum(adv60, 19.8975), 8.8136)) < rank(correla…` |
| `alpha101_100` | Alpha#100 | `src/factors/alpha101.py:1040` | `19b8b5982b71` | — | `Alpha#100: (0 - (1 * (((1.5 * scale(indneutralize(indneutralize(rank(((((close - low) - (high - close)) / (…` |
| `alpha101_101` | Alpha#101 | `src/factors/alpha101.py:1050` | `d6b7318550e5` | — | `Alpha#101: ((close - open) / ((high - low) + 0.001))` |

---

## 二、学术经典 4 因子溯源

| 因子 ID | 名称 | 文献 | 源文件:行号 | 哈希 | 方向 |
|---|---|---|---|---|---|
| `academic_lowvol` | 低波动 | Ang, Hodrick, Xing & Zhang (2006), JF 61(1):259-299 | `src/factors/academic_classic.py:95` | `2de3d748ce23` | 低波动异象（Ang, Hodrick, Xing & Zhang 2006）。 |
| `academic_reversal` | 短期反转 | Jegadeesh (1990), JF 45(3):881-898; Jegadeesh & Titman (1993), JF 48(1):65-91 | `src/factors/academic_classic.py:74` | `2598ab47f5f0` | 短期反转（Jegadeesh 1990；Jegadeesh-Titman 1993 的短周期实现）。 |
| `academic_size` | 小市值(SMB) | Fama & French (1993), JFE 33(1):3-56, §II | `src/factors/academic_classic.py:55` | `87cf130818a1` | 小市值因子（Fama-French 1993 §II SMB 的规模维度）。 |
| `academic_turnover` | 换手率 | Amihud & Mendelson (1986), JFE 17(2):223-249; Datar, Naik & Radcliffe (1998), JFM 1(3):203-219 | `src/factors/academic_classic.py:115` | `d2e672073ad1` | 换手率因子（Amihud-Mendelson 1986 流动性溢价；Datar-Naik-Radcliffe 1998 换手率口径）。 |

**窗口参数（与文献一致，禁改）**：

| 因子 | 窗口 | 与文献一致性 |
|---|---|---|
| `academic_size` | 当期流通市值（无滚动） | FF1993 SMB 按 6 月末市值分组，单票信号 = −ln(mv) |
| `academic_reversal` | 5 交易日 | Jegadeesh(1990) 月度反转；短周期标准实现 5 日（**口径偏差已登记**） |
| `academic_lowvol` | 20 交易日 | AHXZ(2006) 月内日收益 std；20 交易日≈1 月 |
| `academic_turnover` | 20 交易日 | Datar(1998) 月度换手率；20 交易日≈1 月 |

---

## 三、纯日内/T+1 不可实现因子处置（派单 §三）

**处置原则**：派单 §三：纯日内/T+1 不可实现因子剔除，或统一延迟一日并标注「延迟一日实现」。本单处置：Alpha#42 / Alpha#54 两条**公式字面均只依赖日频可得字段**（vwap 由 amount/volume 还原；OHLC 日频可得），故**不剔除**，但标注精度边界（KEPT_WITH_CAVEAT），供下游 gate1 判断时知情。

**剔除清单**：（空——无因子被剔除）

**标注精度边界（保留实现）**：`alpha101_042, alpha101_054`

| 因子 | 状态 | 理由 |
|---|---|---|
| `alpha101_042` | KEPT_WITH_CAVEAT | 公式仅用 vwap/close，日频可算；但 vwap 由 amount/volume 还原，属当日估计值，需要 intraday 成交明细才是原文精度 → 标注「口径可用但依赖当日 vwap 估计」 |
| `alpha101_054` | KEPT_WITH_CAVEAT | 公式仅用 OHLC，日频可算；但 high/low/close 的日内次序信息在日频被压缩，原文精度需 intraday tick → 标注「日频近似可得，日内精度不可得」 |

**如实登记**：经逐条核对 Kakushadze (2016) 原文，#42/#54 的公式体内**不含** intraday 专属字段（如 tick 级买卖盘、盘口深度、逐笔成交），均为日频 OHLCV 可算。坊间所谓「纯日内因子」是对其经济含义的误读（依赖日内成交结构），非公式不可算。**如实登记：本单不剔除，标注精度边界。**

---

## 四、截面算子退化口径（关键约束）

Alpha101 中 `rank` / `scale` / `indneutralize` 按原文是**截面算子**（同日跨票排序/归一/中性化），
而本项目既有因子接口（`alpha158.py`）是**单票时序** `f(df) -> Series`。本模块的处理：

| 情形 | 行为 | 标注 |
|---|---|---|
| `xs=CrossSection(rank_fn=...)` | 调用真实截面排序，口径与原文一致 | 无 |
| `xs=None`（默认） | 退化为窗口内时序分位 | `.attrs["degraded_xs"] = "rank"` |

**铁律**：退化结果**不得**当作原公式结果用于 gate1 准入；接入验证引擎（后续 `SL-AR-005`）
时必须由截面层注入 `CrossSection`，并补「截面版 vs 退化版」对照测试。

---

## 五、可复跑证据（≥5 类命令）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe

# ① pytest：45 项单测（含 101 因子 smoke + 公式哈希 + 退化标注）
$PY -m pytest tests/test_sl_dev027_alpha101_academic.py -q

# ② 重建溯源索引（行号/公式哈希与源码恒一致）
$PY data/sl-dev027/gen_source_index.py

# ③ 重建注册表 + 本报告（派生自索引）
$PY data/sl-dev027/gen_registries.py

# ④ 因子数核对：alpha101=101 / academic=4
$PY -c "import sys;sys.path.insert(0,'.');import src.factors.alpha101 as A,src.factors.academic_classic as C;print(len(A.FACTOR_FUNCS),len(C.FACTOR_FUNCS))"

# ⑤ grep：确认零第三方框架（不得出现 qlib/worldquant 等 import）
grep -nE "^\s*(import|from)\s+(qlib|worldquant|alphalens|zipline)" src/factors/alpha101.py src/factors/academic_classic.py || echo 'OK: 无第三方框架'

# ⑥ stat/md5：生产库未写 + 产物指纹
stat -c '%y' data/fusiontrader.db
md5sum data/sl-dev027/factor_source_index.json
```

---

## 六、边界与零越权声明

| 项 | 状态 |
|---|---|
| `admission` | **pending**（全部 105 因子） |
| 生产库写入 | **无**（本单只写 `src/factors/` + `data/sl-dev027/` + `docs/`） |
| gate 判定 | **未判**（判定归守门人 `SL-AR-005` 后追加第一段验证） |
| 样本外 | **未触**（≤2026-11-06 封存） |
| 复核报告 | **未写**（R11：交真独立测试/质量会话） |
| 子代理 | **未起**（PM-196） |
| Alpha158 既有代码/白名单/注册表 | **未改** |
| 第三方框架 | **零引入**（仅 numpy + pandas） |

---

*开发 · SL-DEV-027 · 公式逐字移植 + 溯源验证 · admission=pending · 待守门人派 SL-AR-005 追加第一段验证*
