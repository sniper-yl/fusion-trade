# 交付 · SL-DEV-001 · 阶段1 C-6 G5 实现收编确认 + gate1 因子准入重跑（生产库全量）· 开发

> 线别：策略线（守门人派单 SL-DEV-001，台账 #102/#103）
> 承接角色：开发
> 依据：派单-SL-DEV-001-阶段1-C6-G5收编与gate1重跑-开发.md、gate单-阶段1-gate1-预注册-守门人正式.md（PR-阶段1-gate1-001）
> 性质：**本次为「重跑 + 初筛」，不是 gate1 放行**。gate1 状态仍为「未放行」，最终 admitted 由守门人按 Bonferroni 复裁。

---

## 〇、人话版结论（先看这里）

1. **重跑成功跑通**：复权因子补齐后（非 NULL 1,916,937 行 / 3,984 票），数据阻断已解除，生产库全量重跑正常完成（墙钟 1227.3s ≈ 20.5 分钟，峰值内存 649.6 MB，exit 0）。
2. **23 个内置因子一个都没过 gate1 初筛**（全部 `passed=False`）。根因高度一致：这些因子的 **IC 与排序IC 普遍为负**（即和「未来 5 日涨跌」呈反向相关），达不到「IC≥0.03 且 排序IC≥0.03」的门槛。通俗讲——这批因子当前的选股方向整体上和涨跌是反着的，信号质量没到预设标准。
3. **G5（因子间相关性 <0.7）这次是「真的算了」**：23 个因子同批评估 → `existing_factors` 非空 → **17/23 因子 `corr_ok=False`**（与其他因子相关性 ≥0.7 被判不通过）。这证明补的 G5 代码已真实生效，不再是恒 True 空门。
4. **这仅是第一道初筛结果**：最终谁算「准入」，要等守门人按 Bonferroni 多重检验校正（家族 α ≈ 0.00217）复裁——开发不代判、不写复核报告、不写 gate 单（R11）。
5. **这不代表系统坏了**：是当前这批因子的选股能力确实没达到门槛，完全符合派单「通过数为 0、甚至全部不可判定都是可接受的如实结果」的设定。造出好看的数字才是不可接受的。

---

## 一、G5 实现收编确认（验收 0）

- **只读核对，零改动**：`src/factors/cross_section.py` L136–154（`run_from_periods` 在 ≥2 因子时向 `validate_factor_cross_sectional` 传 `existing_factors`）、`src/factors/validation.py` L301–322（`G7_corr_neutral`：`abs(corr) >= 0.7 → corr_ok = False`）经逐行核对，本轮未改任何阈值/判据/逻辑。
- **代码层放行已存在**：`复核报告-DS-DEV-001~004-测试质量.md` 已对 G5 实现做测试/质量独立复核放行，并明确「不等同 gate1 放行」。
- **本次重跑首次真实触发 G5**：23 因子同批评估 → `len(flat)=23 ≥ 2` → `existing_factors` 非空。实证：结果集中 17/23 因子 `corr_ok=False`（见 §四 / `data/mvp_evidence/sl_dev001_verify.json` 的 `g5_corr_false`），确证 G5 已不再是恒 True 空门。

---

## 二、零污染与指纹 diff（验收 1）

- 重跑前后各跑一次 `scripts/db_fingerprint.py data/fusiontrader.db`：
  - 前：`data/mvp_evidence/sl_dev001_fp_before.json`
  - 后：`data/mvp_evidence/sl_dev001_fp_after.json`
- 全库 **23 张用户表**：**变化 2 张，其余 21 张逐表行数 + md5 完全一致**。

| 变化表 | 前 rows | 后 rows | 说明 |
|---|---|---|---|
| `factor_validation_results` | 1196 | 1265 | 预期内：重跑归档旧行 + 插 46 单票诊断 + 23 截面 |
| `factor_pool_scale` | 52 | 54 | 预期内：`pipeline.run` 逐 code 追加 caveat 登记行（见 §五） |

- **schema 变更**：`factor_validation_results` 的 `cross_section_periods` / `min_period_n` 两列**事先已存在**（前序已在库），本轮 `init_schema→migrate_schema` **零 ALTER、无 schema 变更**。除上表两列行数变化外，无任何表结构改动。
- 生产库改动前已备份：`data/fusiontrader.db.bak_pre_SLDEV001_20261107`。

---

## 三、全量测试（验收 2）

`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **89 passed**（要求 ≥86）。

（注：117 条 RuntimeWarning 为 numpy 对常数序列求相关的固有告警，与 DS-DEV-004 测试套件同源，非错误；不影响判定。）

---

## 四、落库与导出（验收 3）

- `is_latest=1` 合计 **69 行**：46 行单票诊断（`SINGLE_STOCK_TIMESERIES`，passed 恒 None）+ 23 行截面（`CALIBRATED_CROSS_SECTIONAL`）。与派单预期（≈69）一致。
- `data/factor_admission.csv`：**恰 23 行**，仅含 `CALIBRATED_CROSS_SECTIONAL`（单票诊断行不进 CSV，符合 B-4）。
- 实际行数与预期一致；CSV 的 `passed` 列 23 行全为 `False`（仅代码初筛，详见 §八）。

---

## 五、逐因子结果（验收 4）

口径：`src/factors/validation.py` `validate_factor_cross_sectional`；阈值 IC/RankIC≥0.03、ICIR>0.5、|t|≥2.0、G6 有效截面期≥2、G5/G7 |corr|<0.7（均取自代码与台账 #95，未改）。

| 因子 | IC | 排序IC | ICIR | t值 | 有效截面期 | 最小N | G1 | G2 | G3 | G6 | G5/G7 | passed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| amount_ma5 | -0.0216 | -0.0802 | -0.129 | -0.62 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| amount_ratio | -0.0320 | -0.0647 | -0.326 | -1.56 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| boll_lower | -0.0337 | -0.0639 | -0.188 | -0.90 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| boll_mid | -0.0312 | -0.0638 | -0.163 | -0.78 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| boll_pctb | -0.0458 | -0.0927 | -0.264 | -1.26 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| boll_upper | -0.0302 | -0.0640 | -0.153 | -0.73 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| boll_width | 0.0209 | -0.0249 | 0.101 | 0.48 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| dollar_volume_proxy | -0.0274 | -0.0858 | -0.181 | -0.87 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| flow_proxy | -0.0045 | -0.0176 | -0.058 | -0.28 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| limit_streak | 0.0429 | -0.0033 | 0.511 | 2.45 | 23 | 2551 | ✗ | ✓ | ✓ | ✓ | ✗ | ✗ |
| limit_up_flag | 0.0317 | -0.0034 | 0.407 | 1.95 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| ma_10 | -0.0333 | -0.0671 | -0.174 | -0.84 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| ma_20 | -0.0312 | -0.0638 | -0.163 | -0.78 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| ma_5 | -0.0340 | -0.0683 | -0.179 | -0.86 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| **ma_60** | -0.0249 | -0.0462 | -0.128 | -0.59 | **21** | **2514** | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| ma_bias_20 | -0.0465 | -0.0832 | -0.245 | -1.18 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| macd_dea | -0.0456 | -0.0778 | -0.277 | -1.33 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| macd_dif | -0.0472 | -0.0798 | -0.286 | -1.37 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| macd_hist | -0.0278 | -0.0322 | -0.204 | -0.98 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| rsi_14 | -0.0530 | -0.0976 | -0.290 | -1.39 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| turnover_anomaly | -0.0263 | -0.0528 | -0.306 | -1.47 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |
| vol_ma5 | 0.0169 | -0.0108 | 0.175 | 0.84 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✓ | ✗ |
| vol_ratio | -0.0263 | -0.0528 | -0.306 | -1.47 | 23 | 2551 | ✗ | ✗ | ✗ | ✓ | ✗ | ✗ |

**关键观察**：
- **G1（IC/RankIC）全 23 因子 ✗**——几乎所有因子 IC 与排序IC 为负，排序IC 无一 ≥0.03。这是 23 因子全不通过的主因。
- **G5/G7（`corr_ok`）**：6 因子 ✓（boll_width、flow_proxy、ma_60、macd_hist、rsi_14、vol_ma5），**17 因子 ✗**——即与其他因子相关性 ≥0.7 被判不通过。G5 真实生效的确证。
- limit_streak 是唯一 G2✓+G3✓ 的因子（ICIR=0.511、t=2.45），但仍因 G1✗ 与 G7✗ 整体不通过。
- **逐期有效 N 分布（验收 4 要求）**：各因子 `per_period_n` 全量数组见 `data/mvp_evidence/sl_dev001_verify.json`（键 `factors[].per_period_n`）。要点：① 单期最小 N 介于 2551~3018（仅 ma_60 首期 2514），**全部 ≥30**，无任何一期因样本不足被剔除；② **头两期长窗口因子缺值单列**：`ma_60` 有效截面期 = **21**（非 23），因 2024-11-29 / 2024-12-31 行情累计仅 20/42 交易日，`ma_60` 实质缺值，按实际非 NaN 期计，与预注册 §3 口径一致；其余 22 因子有效截面期 = 23。

---

## 六、执行参数与边界证据（验收 5）

- **实际命令**：`python -m src.factors.admission --db data/fusiontrader.db --csv data/factor_admission.csv`（不带 `--cs-max-codes` = 全量；未传任何期号）。
- **实际 `--codes`**：未传 → 默认取末期 `universe_snapshot` 前 2 只 = **sh.600004、sh.600006**（仅用于单票诊断，不影响截面全量）。
- **`--cs-max-codes`**：**空（全量）**。
- **实测耗时**：**1227.3 s（≈20.5 min）**；**峰值内存**：**649.6 MB**（见 `data/mvp_evidence/sl_dev001_run.json`）。
- **schema 前后差异**：无（见 §二）。
- **第 24 期（2026-10-30）自然跳过证据**：`universe_snapshot` 共 **24** 个调仓期（首 2024-11-29，末 2026-10-30）；只读 SQL 核验 `trade_date > 2026-10-30` 行情行数 = **0** → 末期无未来 5 日收益窗口 → `build_period_frame` 返回空 → 该期贡献 0 有效截面；各因子 `per_period_n` 长度 = 23（ma_60=21），印证末期被自然跳过（R1，未补造任何数据）。
- **`factor_pool_scale` 新增登记**：新增 **id 53、54** 两行（builtin=23 / custom=0 / total=23），caveat 仍为硬编码原文「IC method not calibrated … Pending universe expansion」。**caveat 未更新**——`pipeline.py` 该文案为硬编码、本单禁止改（派单 §四 已声明），如实标注，不冒充新口径。

---

## 七、三个必答字段（验收 6，04-协议格式.md §2）

1. **数据口径声明**：生产库 `data/fusiontrader.db` 全量；`stock_daily` 2,490,328 行 / 3,984 票（复权因子已回填 1,916,937 行，缺口闭合）；`universe_snapshot` 24 期。因子值取 `trade_date <= rebalance_date` 截断，未来收益取 `> rebalance_date` 后第 5 交易日收盘；截面单期 N 下限 30（实际最小 2514，无期被剔）；末期 2026-10-30 无未来数据自然跳过。单票诊断仅 2 只（默认），截面全量每期约 2,700 只。
2. **指标来源声明**：IC / 排序IC / ICIR / t值 / IC 胜率 / `corr_ok` 全部来自 `src/factors/validation.py` `validate_factor_cross_sectional`（截面 `CALIBRATED_CROSS_SECTIONAL`）；单票诊断来自 `validate_factor`（`SINGLE_STOCK_TIMESERIES`，`passed` 恒 None，不参与准入）。阈值（IC/RankIC≥0.03、ICIR>0.5、|t|≥2.0、G6 有效期≥2、G5/G7 |corr|<0.7）取自 `validation.py` 与台账 #95，本轮未改动。
3. **未成交·未执行记录**：本单为 gate1 因子准入重跑，**无任何回测信号、模拟/真实成交动作**，如实写「无」。

---

## 八、边界声明（验收 7 / 验收 8）

- **标签**：本报告标注 **「未经新样本外验证」**（R3 D-6）——样本外（2026-11-06 之后）由守门人封存，开发未传入任何期号。
- **CSV 的 `passed` 仅为代码初筛**：本次 23 因子全 `False`；**最终 `admitted` 由守门人复裁侧按 Bonferroni（α≈0.00217）判定**，开发不代判。
- **G5（相关性/中性化 <0.7）本次已真实判定**（17/23 `corr_ok=False`），不再是恒 True。
- **G6 的 IC 衰减子项仍未实现**：截面路径 G6 现为「有效截面期数 ≥2」（本次 23 因子全 ✓）；**单调性未输出**。
- **严禁写成「六硬门槛全部通过」**：实际六硬门槛中 G1（IC/排序IC）23 因子全 ✗ 即已判不通过；G5 另有 17 因子 ✗。本次结果 = 0/23 通过代码初筛，gate1 远未达放行条件。

---

## 九、文件与证据清单

| 类别 | 路径 |
|---|---|
| 交付文档 | `虚拟团队/流转/交付-SL-DEV-001-阶段1-C6-G5收编与gate1重跑-开发.md` |
| 准入清单 | `data/factor_admission.csv`（23 行，仅截面） |
| 前指纹 | `data/mvp_evidence/sl_dev001_fp_before.json` |
| 后指纹 | `data/mvp_evidence/sl_dev001_fp_after.json` |
| 综合核验 | `data/mvp_evidence/sl_dev001_verify.json`（含逐因子、指纹 diff、per_period_n、G5 列表） |
| 运行性能 | `data/mvp_evidence/sl_dev001_run.json`（墙钟/峰值内存/RC） |
| 生产库备份 | `data/fusiontrader.db.bak_pre_SLDEV001_20261107` |
| G5 代码层放行 | `虚拟团队/流转/复核报告-DS-DEV-001~004-测试质量.md` |

> 临时脚本 `scripts/_sl_monitor.py`、`scripts/_sl_verify.py` 与 smoke 副本 `data/_sl_smoke.db`、`data/_sl_smoke.csv` 已于交付后清理（smoke 副本按派单「跑完自行清理」执行）。

---

## 十、后续流转（R11，开发不代做）

开发交付 → 测试/质量独立写 `复核报告-阶段1-gate1重跑-测试质量.md`（须把 G5 真实判定与「不再是恒 True」一并核）→ 策略线守门人读两份 → Bonferroni 换算 → `gate单-阶段1-gate1-守门人复裁.md` → 通过才置 gate1 PASS。gate1 未放行前，gate2~gate6 不得推进。
