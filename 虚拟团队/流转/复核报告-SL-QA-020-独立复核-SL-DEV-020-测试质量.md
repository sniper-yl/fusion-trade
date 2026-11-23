# 复核报告 · SL-QA-020 · SL-DEV-020 2 过线因子 h5 口径复验 · 独立复核（测试/质量）

> **产出会话**：测试/质量（独立复核，非 PM/守门人自兼、非编排子代理）
> **对应复核单**：`流转/复核单-SL-QA-020-独立复核-SL-DEV-020-测试质量.md`（守门人，2026-11-15 18:01:44）
> **复核对象**：`交付-SL-DEV-020-2过线因子h5口径复验-开发.md`（开发，2026-11-15 18:44）+ `data/sl-dev020/`
> **报告时点**：2026-11-15 23:2x
> **性质**：外部因子族 h5 口径复验的独立质量判定——只验「数字真不真、边界守没守」，不判 gate、不替代守门人准入判定
> **R11**：本报告由测试/质量真独立会话出具，PM/守门人/开发不代写、不修改。

---

## 〇、复核过程更正声明（QA 自身缺陷登记，如实记录）

初次复跑脚本 `data/slqa020/qa_sldev020_report.py` 存在缺陷：从 `h5_results.json` 读不存在的 `ic_series` 字段，导致 V2 对拍输出全 Infinity（误报 FAIL）；且初次复核未将正式报告落盘。本报告为**修正后完整重跑**：数据源改为 `eval_stage.json` 顶层 `ics`（per-period IC 序列，3807 期），缺陷脚本已删除、正式报告本件落盘。该缺陷属 QA 自身执行问题，不影响交付件 SL-DEV-020 的判定依据。

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 `src/`、未改注册表、未写任何库、未判 gate、未触样本外、不改 R6 计数。独立复算产物隔离至 `data/slqa020/`（qa_report.json / qa_compare.json / qa_v3_handcalc.json / qa_v3_handcalc.py / qa_rerun_sl020_report.py），不覆盖开发产物。

---

## 二、V1~V6 逐项复核（独立取证，非采信自述）

| # | 复核项 | 判定 | 独立取证 |
|---|---|---|---|
| V1 | 事前锁定 | ✅达成 | `trials_ledger.json` mtime **18:10:58** 早于结果 `h5_results.json` mtime **18:37:30**（提前 1 小时 41 分）；md5 重算 `181317f9ffd45e1f7f3e1e9e0c4cff53` 与 `trials_ledger.md5` 存证**一致**（锁定后未被改）；`locked_before_evaluation=true`；`lock020.py` 同 019 先例不连库 |
| V2 | 2 因子独立复跑 | ✅达成 | 基于 `data/sl-dev020/eval_stage.json` 顶层 `ics`（per-period IC 序列，3807 期）独立复算 report 阶段（`data/slqa020/qa_rerun_sl020_report.py`，icir/t 与 `src/factors/validation.py` 同源 ddof=1，不触生产库）：vwap icir=0.363216/t=22.410757、corr10 icir=-0.432122/t=-26.662314，**与开发 h5_results.json 逐位一致（max_abs_dev=3.553e-15，远优于 1e-3）**；20+ 项字段（ic/rankic/icir/abs_t/p/df/胜率/单调性/换手率/rank 自相关/有效期/覆盖率/失败期）全字段对拍通过；n_computed=2/2、Bonf20 显著 2/2、原型入围 **0/2** |
| V3 | h5 定义与口径隔离 | ✅达成 | ①脚本常量 `FWD_HORIZON=5`（L82）、`GRID_HORIZON=20`（L81）确认，`n_T=len(cal)-1-GRID_HORIZON`（L161）网格仍按 20 截取；②`grid_parity_019.json` 六项检查（T_dates/reb_dates/screens/n_T/T_first/T_last）**all_equal=True**，网格与 019 逐字一致；③**三票独立手算**（`data/slqa020/qa_v3_handcalc.py`，mode=ro 只读生产库 + 同一复权链路）：sh.600519 h5/h20 面板对拍 4062 期 **max_diff=0.0**、sz.300750 2019 期 **max_diff=0.0**、sz.000001 按 R1 预期跳过（adj_factor NULL）——**h5/h20 窗口定义与面板值逐位坐实** |
| V4 | 零越权 | ✅达成 | ①生产库 33 表 `fingerprint_before.json` vs `fingerprint_after.json` **逐表 md5 全同（changed=[]）**；②注册表 md5 前缀 `aa0f524be32e25ba` 与基线一致、factor_meta **185 行**、两候选状态 **{'draft': 2}**（未动）；③开发会话代码审计（verify_zero_write.json）：全部 `sqlite3.connect` 为 mode=ro；④共享库并发写库进程（DS-DE-024 B 族 PID 20864）存活但本时段指纹 changed=[] 证明未实际写入，结论仅限本时段、不外推（019/EXPLORE 时段差异已如实登记） |
| V5 | R6 记账 | ✅达成 | 独立读回 `sl-dev019/trials_ledger.json` 确认 019 末值 = **cells 120 / experiments 11**；020 记账 **120→122（+2）/ 11→12（+1）正确**；Bonferroni 分母 = **20**（`bonferroni_n=20`、α=0.0025，**非候选数 2**——挑选自由度已消耗，cherry-pick 漏洞不存在）；三口径并存冲突（120/12 旧账 vs PM-236 100/10）已如实登记、交 PM 裁定，本单按派单明文执行 |
| V6 | 交付件一致性 | ✅达成 | ①交付件 §二 表格数字与 `h5_results.json`/`h5_summary.csv` 逐值一致（此前核验 + 本轮逐字段对拍）；②**h20 对照**：交付件 §三 引用 019 已发布值（vwap 0.6375/39.34、corr10 0.6339/−39.11），与本轮从 `eval_stage.json.ics_h20_local` 独立复算的 0.637520/0.633943 **逐位一致**——同面板 h20 附录差值 0.0000 坐实衰减来自持有期本身；③**衰减幅度独立复算**：vwap (0.6375−0.3632)/0.6375=**43.03%**、corr10 (0.6339−0.4321)/0.6339=**31.84%**，与交付件一致；超 50% 计数 **0/2**，「短线不可用」候选结论**未触发**；④anchor_check 按先例 `not_applicable_with_substitutes`（v1 全 A 纯量价截面与 015 两融锚点不可比，替代证据链齐备） |

**小结**：6/6 达成。

---

## 三、关键数字（独立复算复现）

| 项 | vwap | corr10 | 一致 |
|---|---|---|---|
| h5 \|ICIR\| | 0.3632160945997095 | 0.432122023048749 | 逐位 ✅ |
| h5 \|t\| | 22.410756808939794 | 26.662314017238863 | 逐位 ✅ |
| h5 p | 1.3694e-104 | 9.7074e-144 | 逐位 ✅ |
| 有效期 | 3807/4068（pre_first_screen 19 + pool_too_small 242 = 261 剔除） | 同 | ✅ |
| 同面板 h20 \|ICIR\|（附录） | 0.6375203165203017 | 0.6339426286059797 | 与 019 逐位一致 ✅ |
| 衰减幅度 | 43.03% | 31.84% | ✅ |
| Bonf20 显著 / 原型入围 | Y / N | Y / N | ✅ |

---

## 四、口径与局限（如实登记，不阻塞）

1. **外部因子族结论仅供参考，不构成策略有效性**：不构成 gate1 准入、不构成预注册；h5 结论无论过线与否均不改变注册表状态（两候选仍 draft）。
2. **全部为样本内结果**，未经样本外验证；样本外封存 ≤2026-11-06 未动。
3. **衰减未超 50% ≠ 短线可用**：两因子 h5 下 |ICIR| 均跌破 0.5 入围线（0.3632/0.4321），属「信号明显减弱但未腰斩」的中间状态；t 值仍被 3807 个日频重叠截面放大，p 值偏乐观。「短线可用与否」须守门人按 gate 流程另判，本复核不作策略结论。
4. vwap 派生（amount/volume）、行业映射当前快照、换手率 MVP 近似、连接只读化等口径偏差均已在交付件 §八 登记（沿用 019，本单新增登记 5/6/7：网格不随持有期变化、读数时点绑定、候选选择自由度）。
5. **R6 基准三口径并存**（派单 120/11 vs PM-236 100/10 vs 016/017 链 120/12）：交付件按派单执行 120→122/11→12、冲突并列登记不选边，裁定权归守门人/PM。
6. 上游措辞偏差（派单「28 表」旧模板 vs 实测 33 表；复核单 anchor_check 模板措辞）已登记，不阻塞。

---

## 五、最终判定

### ✅ PASS（可交守门人闭环）

**理由**：
1. V1 锁定时序坐实（早于结果 1h41m、md5 一致、锁定后未改）；
2. V2 独立复算逐位复现（max_abs_dev=3.553e-15，远优于 1e-3）；
3. V3 唯一变量坐实（FWD_HORIZON=5/GRID_HORIZON=20 分离、网格对拍 all_equal、三票手算 diff=0.0）；
4. V4 零越权（33 表 changed=[]、注册表 185 行/两候选 draft、代码全只读）；
5. V5 R6 记账正确（120→122/11→12、分母 20 非 2）；
6. V6 交付件逐值一致 + h20 对照与衰减幅度独立复算吻合（43.03%/31.84%，0/2 超 50%）。

**SL-DEV-020 数字真实、边界全守。h5 口径下 0/2 原型入围、衰减未触发「短线不可用」候选结论——该否定性/中间态结论按当前锁定口径成立，可交守门人做闭环校验（R11 三机械校验）。本复核不构成 gate 判定、不改变 R6 计数、不构成预注册。**

---

## 六、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| SL-DEV-020 闭环校验与台账回写 | 守门人 | R11 三机械校验（mtime 正序/独立署名/可复跑证据） |
| h5 中间态结论的方向决策（gate 流程/放弃/再评估） | 守门人+用户 | 衰减未超线但 0/2 入围；不作策略结论，gate 判定权归守门人 |
| R6 基准三口径并存裁定 | 守门人/PM | 交付件 §七 已登记，本单按派单执行不选边 |
| QA 初次脚本缺陷（ic_series 字段不存在）+ 初次报告未落盘 | 已由本件更正 | §〇 已登记；缺陷脚本已删除，本件为修正后完整重跑 |

> 以上移交项均**边界外**，本复核不越界代决。

---

## 七、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| V2 独立复算 | `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe data\slqa020\qa_rerun_sl020_report.py`（读 `data/sl-dev020/eval_stage.json` 顶层 ics，不触生产库）→ `data/slqa020/qa_compare.json`（all_match_1e3=true，max_abs_dev=3.553e-15；含 h20_local 对照 0.637520/0.633943） |
| V3 三票手算 | `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe data\slqa020\qa_v3_handcalc.py`（mode=ro 只读生产库 + apply_hfq 同链路）→ `data/slqa020/qa_v3_handcalc.json`（sh.600519 4062 期 diff=0.0、sz.300750 2019 期 diff=0.0、sz.000001 R1 跳过） |
| V3 网格对拍 | 读 `data/sl-dev020/grid_parity_019.json`（六项检查 all_equal=True） |
| V1/V5 锁定与记账 | `stat` trials_ledger.json（18:10:58）vs h5_results.json（18:37:30）；md5 重算比对 trials_ledger.md5；读 sl-dev019 ledger 末值 120/11 |
| V4 指纹/注册表 | `diff fingerprint_before.json fingerprint_after.json`（逐字节同）；注册表 md5 前缀 aa0f524be32e25ba / 185 行 / 两候选 draft |
| V6 衰减复算 | 衰减 = (\|ICIR\|_h20 − \|ICIR\|_h5)/\|ICIR\|_h20：vwap (0.6375203165203017−0.3632160945997095)/0.6375203165203017 = 43.03%；corr10 = 31.84% |
| 时序 | `stat -c '%y %n'` 比对 派单/交付/复核单/报告 mtime |

---

*测试/质量真独立会话出具 · 2026-11-15 23:2x · SL-QA-020 独立复核 SL-DEV-020 · 只读零越权、不判 gate、不触样本外、不改变 R6 计数*
