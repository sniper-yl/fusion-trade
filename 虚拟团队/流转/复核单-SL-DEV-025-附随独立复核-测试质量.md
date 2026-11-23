# 复核单 · SL-DEV-025 · 自研因子线候选池扩充（跨机制新增方向 + 只读预筛）· 附随独立复核

> **产出会话**：策略线守门人（派单方）
> **承接会话**：测试/质量（真独立会话，非 PM/开发/守门人自兼、非编排子代理）
> **派发依据**：R11 + `PM-174`（独立复核只能由测试/质量会话产出）；守门人 `SL-103` 粗评通过（粗评≠放行）后转派
> **日期**：2026-11-17 14:2x

---

## 一、复核对象

1. `流转/交付-SL-DEV-025-自研因子线候选池扩充-跨机制新增方向与只读预筛-开发.md`（mtime 2026-11-17 14:08:51）
2. 留痕 `data/sl-dev025/`（lock025.py 11:17:19 / trials_ledger.json 11:17:36 / trials_ledger.md5 / prototype_sl025.py 12:26:15 / fingerprint_before.json 11:25 / fingerprint_after.json 14:06 / prescreen_results.json 14:03:14 / prescreen.log / prescreen_summary.csv / shortlist.json / verify_zero_write.py / verify_zero_write.json 14:08:51）

## 二、R11 三机械校验（复核方须独立做，不采信自述）

1. **mtime 正序**：事前锁定（trials_ledger.json 11:17:36）< 预筛结果（prescreen_results.json 14:03:14）< 交付件（14:08:51）；**本复核单落盘时点 < 复核报告创建时点**。
2. **首屏署名**：复核报告首屏须署「测试/质量（真独立会话）」。
3. **可复跑证据**：报告须列独立重算/重跑的脚本、命令输出或 md5，不得只抄交付件。

> **⚠️ 时序校验特判（本单无独立派单文件）**：本单属 PM-225 提示词不落盘制度下的**会话指令派发单**（交付件 §四 明注「本单无独立派单文件，由用户会话指令派发」），故 mtime 正序校验以「**守门人派单回合台账（`SL-103`）+ 本复核单落盘时点**」为「派发在先」锚，替代派单文件 mtime。此为既成制度口径（024 型先例），如实执行、不算违规。

## 三、复核项 V1~V5（逐条独立核验，全过方可放行）

| # | 复核项 | 判据 | 核验方法（须独立重做） |
|---|---|---|---|
| **V1** | 探索豁免四前提（红线 R6 L95~100，核心） | a 用户拍板（会话指令留痕·台账指针）；b **事前锁定**：`trials_ledger.json` md5 独立重算＝`trials_ledger.md5` 存证值（守门人侧值 `a56d44c2…cfd2`，以你重算为准）、`locked_before_evaluation=true`、mtime 早于一切结果文件；c 首屏显式声明 shortlist 不得用于筛选/入围/准入/策略结论；d 只读自证：`prototype_sl025.py` 全部 connect 均 `mode=ro`、写 SQL（INSERT/UPDATE/DELETE/to_sql）零命中 | 重算 md5、stat mtime、grep connect/写 SQL |
| **V2** | 机制驱动 + 配额 | 4 候选（mech_lhb_concentration / mech_incentive_unlock / mech_cb_convert / mech_lhb_density_resid）均有经济学假说/预期方向/失效条件/与 024 共线预判；无旧价量算子堆砌、非同族换窗口；配额 16+4=20 ≤ 自定义 20（024 池 16 个可交叉核对 `data/sl-dev024/` 留痕）；`custom_factor_registry` 实测 0 行 | 逐条读候选定义与假说；与 024 交付件候选清单比对是否真「跨机制」 |
| **V3** | 样本与口径合规 | 截面＝universe_snapshot 历史成分 included=1（201 期月度，禁幸存者偏差）；as_of ≤ 2026-11-06（样本外封存未触）；官方 `preprocess(joint_neutralize=True)` + `cross_sectional_ic_one_period(min_n=30)` 与 024/gate1 同源；8 条口径偏差如实登记（含月末 h20 越封存线期跳过、覆盖窄登记、行业中性化用本地 tdxhy.cfg） | 独立读 shortlist/结果 JSON 与库（mode=ro）核对期数、as_of 边界、管线来源 |
| **V4** | 零越权 | 注册表 md5 `aa0f524be32e25bad161e231598f469b` 独立重算一致、185 行、draft 47/deprecated 138/active 0 未变；生产库 33 表指纹 before/after diff `changed=[]`；未判 gate、未发预注册、未改任何阈值常量 | 独立重算注册表 md5、diff 两份指纹 JSON |
| **V5** | 表述与诚实性（本单重点） | ①shortlist 标注 `not_admission=true`、越界词零命中；②**「残差=衍生非独立新证据」的诚实登记须属实**：独立复算 `mech_lhb_density_resid` vs 024 `mech_lhb_density` 逐期截面 Spearman 相关均值（交付件称 0.5817、<0.7 不判同族）与 `mech_lhb_concentration` vs `mech_lhb_density`（交付件称 0.888、判同族未入 shortlist）——两组数字若复算偏差大即打回；③本批 4 候选 vs 024 shortlist 两因子 \|corr\|<0.1 的「跨机制确认」复算抽查 | 只读重算相关矩阵抽查 ≥3 组；读 shortlist.json |

## 四、放行判据与打回条件

- **全过**：V1~V5 全 PASS + R11 三机械校验 → 放行，守门人闭环。
- **打回条件**（任一即打回）：md5/指纹/注册表复算不一致；connect 出现非 ro 或写 SQL；resid vs 母体相关复算与登记值显著偏差（±0.05 外）；shortlist 表述越界（把探索达标写成入围/准入/有效因子）。

## 五、产出要求

- 报告：`流转/复核报告-SL-DEV-025-测试质量.md`（首屏署测试/质量真独立会话 + mtime 晚于本复核单）。
- 只复核不改动：不改交付件/代码/库/注册表、不判 gate、不触样本外、不代写交付（R11）。
- 本单走**附随独立复核**，依据=交付件 §五 V1~V5 + 本单判据，**不占 QA 段独立编号**（024 型先例）。

## 六、依据

`01-红线与约束.md` R3/R6（L95~100 探索豁免正式条文）/R7/R11；台账 `SL-102`（025 路线拍板指针）/`SL-103`（守门人粗评）；`交付-SL-DEV-025-*.md`；`data/sl-dev025/` 全留痕；024 交叉基准＝`data/sl-dev024/`；`流转/台账回合编号规则.md`（唯一权威）。
