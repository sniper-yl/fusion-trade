# 复核单-SL-QA-022 · 独立复核 SL-DEV-022（corr 族窗口×持有期衰减梯度正式检验）

> **产出会话要求（R11 硬条）**：本复核对应的《复核报告-SL-QA-022-….md》**只能由测试/质量会话独立重跑产出**。守门人/PM 一律不得代写、代签或"先写再让测试签名"。报告未到账前，SL-DEV-022 状态维持「已交付·待独立复核」。
> **独立性声明**：守门人本单的粗评（§六）性质＝PM 同源的自查，**不构成独立复核**，不得替代测试报告。

- 复核单编号：SL-QA-022
- 立单角色：守门人（策略线 gate/红线治理）
- 立单时间：2026-11-16（本单随 SL-DEV-022 交付审核完成后立即派发）
- 关联派单：`流转/派单-SL-DEV-022-corr族窗口持有期衰减梯度正式检验-开发.md`
- 关联交付：`流转/交付-SL-DEV-022-corr族窗口持有期衰减梯度正式检验-开发.md`（mtime 2026-11-16 13:03:46）
- 产物目录：`data/sl-dev022/`（trials_ledger.json / hypothesis_results.json / grid_parity_019.json / eval_stage.json / fingerprint_before.json / fingerprint_after.json / verify_zero_write.json / lock022.py / prototype_sl022.py / smoke_022.py / verify_zero_write.py / make_delivery.py）
- 前例参照（流程模板）：`复核单-SL-QA-021-独立复核-SL-DEV-021-测试质量.md`、`复核报告-SL-QA-020-….md`

---

## 一、复核对象与被检结论

- 被检任务：SL-DEV-022＝h5 出路 ③ 机制拆解（021）的**正式升级检验**（用户拍板立正式检验单，消耗 R6 配额）。
- 主判据：Spearman ρ(构造窗口 5/10/20/30/60, decay_pct)，5 点、单侧 α=0.05 事前锁定；第二定义 ρ(rank_autocorr_mean, decay_pct) 同向为 supported 必要条件；两定义矛盾→判「混合证据」停留假说层；均不显著→H_refuted。
- 开发侧自述结论：**H_refuted**（full 与 primary 2020 段两口径一致；decay 随窗口呈倒 U：24.50 / 31.84 / 34.43 / 31.33 / 26.60 %，非单调）。
- R6 自述：before 122 格/第 12 次 → after **135 格/第 13 次（+13/+1）**；事前锁定于结果计算之前。

## 二、独立复核必做项 V1~V6（逐项给 PASS/FAIL＋证据）

**V1 事前锁定真实性**
- 复核 `data/sl-dev022/trials_ledger.json` 的 mtime（应 11:17:03）早于面板构建（11:39~11:40）、`eval_stage.json`（12:54:26）、`hypothesis_results.json`（12:54:41）；
- 独立核对 `trials_ledger.md5` 存证与 `trials_ledger.json` 实际 md5 一致（守门人粗评实测值 `9549a271a9b7f7905a2eb11feb3edb0e`，复核方须独立重算，不得照抄）；
- 核 `lock022.py` 内锁定的判据原文（ρ 定义、单侧方向、α=0.05、三态判定、时间切分 ≥2020-01-01 主段）与交付件 §判据一致、**判后无改口径**。

**V2 R6 记账正确**
- 独立重算新格数＝13：4 个新 corr 因子 × 3 持有期（h5/h20/h40）＋ corr10×h40 ＝ 12＋1；复用格 corr10/vwap 的 h20/h5 引用 019/020 已发布值不重复计费（登记 10）；
- 核 before 值确为 021 链条末值 122/12（连续链 015→016→017→018→019/020→021 零消耗→022）；
- 核 after＝135/13 算术无误；**三口径冲突登记**（hypothesis_results.r6_ledger.conflict_registered）已由用户「采 122」终裁解决（PM-240），复核确认本单基准与终裁口径一致即可，不重开裁定。

**V3 网格逐字一致（无第二变量）**
- 复核 `grid_parity_019.json` 全部 6 项 equal 且 `all_equal: true`（n_T=4068、T_first 2010-01-04、T_last 2026-10-08 与 019 一致）；
- 核 `grid_horizon=20` 与 `fwd_horizons{5,20,40}` 拆分属实——唯一变量是前瞻持有期，网格截取不随 HORIZON 变化（登记 5）；
- 抽核 `hypothesis_results.per_factor_horizon` 各格 n_valid（h5/h20 应 3807、h40 应 3787）与 fails 分解自洽（n_valid＋Σfails＝4068，h40 尾部截断 20 期如实计入 below_min_n，不静默丢期，登记 8）。

**V4 主判据执行无改判**
- **独立重算**（推荐只读 `eval_stage.json` 日度 IC 序列或用 `prototype_sl022.py` 复跑关键段，避免全量重跑）：
  - 5 因子 decay_pct（(｜ICIR｜h20−｜ICIR｜h5)/｜ICIR｜h20）与 `decay_full` 一致；
  - ρ(窗口, decay) full＝0.10 / 单侧 p＝0.4364；primary 2020 段 ρ＝0.40 / p＝0.2523；control 2010-2019 ρ＝−0.10；
  - 第二定义 ρ(rank_autocorr_mean, decay)＝0.10 / p（support 侧）＝0.5636；
- 核三态判定逻辑：**两定义一致不显著 → H_refuted**（非「混合证据」）；判据方向、α、分段在事前锁定文件内原文可寻；
- 核时间切分未挪：主判据段＝`>=2020-01-01`（1637 期）、对照段＝2010-2019（2170 期），1637＋2170＋fails 结构自洽；对照段仅登记、不作验收（监督轮次08 G-3 盯③）。

**V5 零越权（只读/不改注册表/不触样本外）**
- 独立实测 `verify_zero_write.json` 对应物：注册表 md5＝基线 `aa0f524be32e25bad161e231598f469b`、factor_meta 185 行、status_counts deprecated 138 / draft 47、**corr 族 5 因子状态未改**（20/30/5/60 保持 deprecated，不得因本单结果出现任何解禁表述落地）；
- `diff fingerprint_before.json fingerprint_after.json` 应无差异（守门人粗评实测无 diff，复核方独立重跑）；
- as_of_max ≤ 2026-11-06、T_last 2026-10-08——样本外封存（gate1 未放行）未触碰；
- 代码审读：`prototype_sl022.py` 等全部 sqlite 连接为 mode=ro（verify_zero_write.code_audit 自证＋复核方抽查）。

**V6 结论层级与表述合规**
- 核交付件将 H_refuted 表述为「机制在本池不成立、021 反证获正式支持」，**未过拟合宣称**（不写「已验证」「新样本验证通过」；residual_risk 原文承认时间切分仅部分缓解）；
- 复用格 sanity：vwap 与 corr10 的本地重算值与 019/020 引用值逐位一致（decay_abs_diff＝0.0）——复核方至少独立对拍 1 个值；
- 附随单因子显著性表述（若有）分母须按 13 新格计并注明（本单主判据族级 ρ 不做 Bonferroni，派单 §一）；引用分母折算锁条（≥158）不适用本单正式检验性质，确认交付件未混用。

## 三、监督轮次08 G-3 三盯事项（复验落点）

| 盯项 | 要求 | 复核落点 |
|---|---|---|
| ① 事前锁定早于结果 | ledger 11:17:03 < 结果 12:54:41 | V1 |
| ② 矛盾判混合不取有利侧 | 两定义一致不显著→H_refuted，无改判 | V4 |
| ③ 对照段登记不作验收 | control 段 ρ=−0.10 仅登记 | V4 |

## 四、返工判定标准

任一 V 项 FAIL、或发现判据事后改动、R6 计数不符、注册表/库有任何写入痕迹、样本外被触碰 → 报告写明定位并判「不闭环·返工」；仅数字级可疑但不影响结论层级 → 可 PASS 带附注（参照 QA-021 V4 单位错误自曝先例）。

## 五、报告落盘要求

- 文件名：`流转/复核报告-SL-QA-022-独立复核-SL-DEV-022-测试质量.md`；
- 首屏必含：「产出会话：测试/质量」＋独立重跑命令/脚本清单（可复跑证据，R11 三机械校验之一）；
- mtime 必须晚于本复核单（三机械校验之一）。

## 六、守门人粗评（自查，非独立复核）

已核：事前锁定（lock022.py 11:16:47 → ledger 11:17:03，早于面板 11:39/结果 12:54，盯①达成）；ledger md5 实测与存证一致；三态判定口径正确（盯②）；对照段仅登记（盯③）；fingerprint diff 无差异；grid_parity all_equal=true；hypothesis_results 判据字段与派单一致、verdict 与 gates 匹配；residual_risk 措辞未过拟合宣称。**粗评倾向：交付合规、结论层级诚实。不闭环——待 SL-QA-022 报告到账后按 R11 校验闭环。**

## 七、闭环后动作（预留）

1. 守门人 R11 三机械校验报告 → 台账回合闭环 022；
2. **PM 回写闭环索引 #8 R6＝135 格/第 13 次**（F-2 唯一读法）；
3. corr 族状态维持注册表现状（H_refuted 不支持解禁；10/20/30/60 corr 若无独立准入证据不得 draft 化）；
4. h5 出路 ③ 就此收口：机制假说正式检验已尽，corr 簇「窗口=衰减机制」方向关闭。
