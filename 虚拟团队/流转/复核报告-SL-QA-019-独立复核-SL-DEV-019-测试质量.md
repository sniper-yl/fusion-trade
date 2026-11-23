# 复核报告 · SL-QA-019 · SL-DEV-019 Alpha158 白名单 20 正式 IC 检验 · 独立复核（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理）
> **对应复核单**：`流转/复核单-SL-QA-019-独立复核-SL-DEV-019-测试质量.md`（守门人，2026-11-15 15:07）
> **复核对象**：`交付-SL-DEV-019-Alpha158白名单20正式IC检验-开发.md`（开发，2026-11-15 17:08）+`data/sl-dev019/`
> **报告时点**：2026-11-15 17:5x
> **性质**：外部因子族首次正式 IC 评估的独立质量判定——只验「数字真不真、边界守没守」，不判 gate、不替代守门人准入判定
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/开发不代写、不修改。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `src/`、未改注册表、未写生产库、未判 gate、未触样本外。V2 独立复算产物隔离至 `data/slqa019/`，不覆盖开发产物。

---

## 二、验收 6 项逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证 |
|---|---|---|---|
| V1 | 事前锁定有效性 | ✅达成 | `lock019.py` **不连接任何数据库**（0 处 connect）；`trials_ledger.json` mtime `2026-11-15 15:23:04`，md5=`bee77248491d2bee12c7e91004ecedaa` 与 `trials_ledger.md5` 存证一致；结果文件 mtime `2026-11-15T17:04:13`，**锁定早于结果 1 小时 41 分**；每阶段 `verify_lock()` 重算 md5 与存证比对，锁定文件未被改；`locked_before_evaluation=true` |
| V2 | 20 因子独立复跑 | ✅达成 | 基于 `data/sl-dev019/eval_stage.json`（开发留痕的 per-period IC 序列）独立复算报告阶段（`data/slqa019/qa_rerun_sl019_report.py`，不读生产库、不覆盖开发产物）：**20/20 computed**、**Bonf20 显著 20**、**入围 2**（`alpha158_price_0_vwap`、`alpha158_rolling_10_corr**）；与开发 `alpha158_whitelist20_results.json` 对拍 **max_abs_dev=7.105e-15**（逐位一致，远优于 1e-3 验收线）；短名副本 `results.json`/`summary.csv` 与 `alpha158_*` 主产物内容同构 |
| V3 | v1 全 A 池口径 | ✅达成 | `trials_ledger.json` 锁定 `universe=research_universe_v1 严格池（v1 全 A 截面，无两融 ∩ 过滤；与 SL-DEV-015 两融截面不同）`；规则：全 A（沪深含创业板/科创板，排北交所）∩ 流通市值≥30 亿元无上限 ∩ 剔除{ST/退市/停牌/上市不足 250 交易日/流动性后 10%}，月度再平衡，实现 `build_strict_pool`（与 013~017 同源）；**不 ∩ 两融**（口径偏差已在交付件 §二 追加登记 1 如实登记）；pool 并集 4888 票、期中位 1868、筛选日 203 |
| V4 | 零越权 | ✅达成 | 三层判定：①注册表 `factor_registry.sqlite` md5=`aa0f524be32e25bad161e231598f469b` 与基线精确一致、factor_meta 185 行、白名单 20 均 `draft`（M3 PASS）；②本会话三脚本 `sqlite3.connect` 全部 `mode=ro`，无 INSERT/UPDATE/DELETE，`lock019.py` 不连库（代码审计通过）；③生产库 33 表前后指纹 `fingerprint_before.json` vs `fingerprint_after.json` **逐字节相同（changed=[]，M2 PASS）**。并发归因：取证时点存在 DE-024 B 族两个写库进程（PID 11240/20864，其他会话），本会话 eval/report 阶段完全不读生产库，M2 结论**不推广为共享库通用结论**（方法论局限已在交付件 §六 如实登记） |
| V5 | R6 记账 | ✅达成 | `sl-dev019/trials_ledger.json` `r6_ledger`：cells **100→120（+20）**、experiments **10→11（+1）**；basis 引用 `sl-dev018` dispatch_note（11-14 早期草稿 87/8 已作废，当前全局 100/10 为 PM-236 最新权威回写）；两口径分列（检验格数 +20 与检验族实验 +1 互不替代，SL-RED-002 任务 2）；Bonferroni 分母本单为因子池规模 **20**（非全网格格数）；`trials_ledger.md5` 存证 + 锁定文件未被改（与 V1 共享证据） |
| V6 | 交付件一致性 | ✅达成 | 交付件 §三 表格与 `summary.csv`/`alpha158_whitelist20_results.json` 逐值一致（ic/icir/t/p/单调期占比/换手率/覆盖率/入围，四舍五入后一致）；`anchor_check.status=not_applicable_with_substitutes`（A6/macd/vol_ma5 三锚点属 SL-DEV-015 两融截面，本单为 v1 全 A 纯量价截面，强行对拍构成口径漂移，交付件已如实说明）；20 因子全列、无挑格 |

**小结**：6/6 达成。

---

## 三、关键数字（独立复算复现）

| 汇总 | 独立复算 | 开发交付 | 一致 |
|---|---|---|---|
| n_factors / n_computed | 20 / 20 | 20 / 20 | ✅ |
| Bonf20 显著 | 20 | 20 | ✅ |
| 原型入围（\|ICIR\|>0.5 且 \|t\|>2） | 2 | 2 | ✅ |
| \|ICIR\| 分位 min/p25/median/p75/max | 0.0640 / 0.1997 / 0.2842 / 0.3499 / 0.6375 | 同上 | ✅ |
| \|ICIR\|>0.3 计数 | 8 | 8 | ✅ |
| \|ICIR\|>0.5 计数 | 2 | 2 | ✅ |
| 最强因子 | `alpha158_price_0_vwap`（0.6375） | 同上 | ✅ |
| 失败期合计 | pre_first_screen 380 + pool_too_small 4840 = 5220 | 同上 | ✅ |
| 最大绝对偏差（逐字段对拍） | **7.105e-15** | — | ✅ |

复跑产物：`data/slqa019/qa_report.json`（20 因子汇总）+`qa_compare.json`（逐字段对拍），不覆盖开发产物。

---

## 四、口径与局限（如实登记，不阻塞）

1. **外部因子族结论仅供参考，不构成策略有效性**：不构成 gate1 准入、不构成预注册、不改变注册表 draft/deprecated/active 状态（白名单 20 均 `draft`）；gate 判定权归守门人。
2. **全部为样本内结果，未经样本外验证**：全部日期 ≤ 2026-11-06（M4 断言通过，max trade_date=2026-10-08）；样本外封存未动。
3. **读数时点绑定**：池并集 4888 票为 15:2x 读数时点实测；SL-EXPLORE 上午读数 4634 票，差异来自 DE-024 并发补退市票市值/股本；265 票按 R1 拒绝（`adj_factor` NULL，不造数）；若重跑 --load 须按新读数时点重新声明，不得据此判口径漂移。
4. **vwap 由 amount/volume 派生**（库无 vwap 字段，口径偏差已在交付件追加登记 2 登记）；行业映射为当前快照、无历史 as-of 版本（SL-DEV-007 C4 残余风险，已登记）；换手率为 MVP 近似、非 gate 判据。
5. **013 的 `load_hfq`/`apply_hfq` 内部为读写连接**，本单改为只读连接 + 同 SQL + 同复权公式（追加登记 1，数值口径等价，实现偏差已登记）。
6. **R6 基准并存口径**：016/017 链记 116/11→120/12，PM-236 判定 120/12 作废以 100/10 为准；本单按派单明文 + PM-236 执行 100/10→120/11，另一口径已在交付件并列登记、不擅自裁定、裁定权归 PM/守门人。
7. **表数措辞偏差**：派单/复核单写「28 表」系旧基线，实测当前生产库 33 表（DS-DE-056/059/060 等建表后扩表），本单按实际全量表逐条比对，措辞偏差如实登记、交 PM 裁定。

---

## 五、最终判定

### ✅ PASS（可交守门人闭环）

**理由**：
1. V1 事前锁定有效性坐实（锁定早于结果 1h41m、md5 存证一致、每阶段 verify_lock、lock019.py 不连库）；
2. V2 20 因子独立复跑逐位复现（max_abs_dev=7.105e-15，远优于 1e-3）；
3. V3 v1 全 A 池口径确认（不∩两融，规则与锁定一致）；
4. V4 三层零越权取证全过（注册表/FROZEN/33 表指纹，changed=[]）；
5. V5 R6 记账 100→120/10→11 与动态读回 basis 属实，两口径分列；
6. V6 交付件与原始产物逐值一致、20 因子全列无挑格。

**SL-DEV-019 数字真实、边界全守，20/20 Bonferroni 显著与 2/20 原型入围的结论成立（按当前锁定口径，样本内），可交守门人做闭环校验（R11 三机械校验：mtime 正序/独立署名/可复跑证据）。本复核不构成 gate 判定、不改变 R6 计数、不构成预注册。**

---

## 六、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| SL-DEV-019 闭环校验与台账回写 | 守门人 | R11 三机械校验（mtime 正序/独立署名/可复跑证据） |
| R6 基准并存口径裁定（100/10→120/11 vs 016/017 链 120/12→140/13） | 守门人/PM | 交付件 §二 已并列登记，本单不擅自裁定 |
| 表数「28 表」措辞偏差裁定 | PM | 实测 33 表，交付件已如实登记 |
| 022/019 编号冲突裁定 | PM | 交付件 §二 已记为上游笔误，实际按 019 执行 |

> 本复核不越界代决以上事项。

---

## 七、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V2 独立复算报告阶段 | `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe data/slqa019/qa_rerun_sl019_report.py`（基于 `data/sl-dev019/eval_stage.json` per-period 序列，不读生产库，产物落 `data/slqa019/`） |
| 对拍结果 | 读 `data/slqa019/qa_compare.json`（all_match_1e3=true，max_abs_dev≈7e-15）与 `qa_report.json`（20 因子汇总） |
| 锁定时序 | `stat` 比对 trials_ledger.json mtime（15:23:04）与结果 mtime（17:04:13）；`lock019.py` connect 调用数=0；`trials_ledger.md5` md5=`bee77248491d2bee12c7e91004ecedaa` |
| V4 零越权 | `diff fingerprint_before.json fingerprint_after.json`（逐字节相同）；注册表 md5 与 `aa0f524be32e25bad161e231598f469b` 比对；三脚本 `grep -iE "INSERT\|UPDATE\|DELETE\|commit\|connect"`（connect 均为 mode=ro，lock019 无 connect） |
| V6 一致性 | `diff` 交付件 §三 表格与 `summary.csv` 对照（四舍五入后一致） |
| 时序 | `stat -c '%y %n'` 比对 派单/交付/复核单/报告 mtime |

---

*测试/质量真独立会话出具 · 2026-11-15 17:5x · SL-QA-019 独立复核 SL-DEV-019 · 只读零越权、不判 gate、不触样本外、不改变 R6 计数*
