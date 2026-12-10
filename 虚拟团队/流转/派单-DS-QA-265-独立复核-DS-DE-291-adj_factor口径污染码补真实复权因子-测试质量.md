# 派单：DS-QA-265 · 独立复核 DS-DE-291（adj_factor 口径污染码补真实复权因子）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-265（索引 #609 备注，系统线测试/质量）
**R11 类型**：R11 独立复核（数据修补·写库/登记类）
**上游**：DS-DE-291（#609，PM-1235 立单；04:38Z 签派 R11）
> **补记说明（PM-1270）**：04:38:05Z 签派 R11 时只落了 todo + PENDING，**漏出本派单件**（DS-QA-261/262/263 均有件）；本件为补记，判据取自 `派单-DS-DE-291-adj_factor口径污染码补真实复权因子-数据工程.md` §三-A/B 原文，不新增/不改判据。编号说明：索引预取 DS-QA-256 与台账「回合 QA-256」（DS-QA-264 占用）撞号，按 PM-1238 先例顺延取 **DS-QA-265**（落盘前 grep=0 自证未占用）。

## 一、任务说明

- **复核对象**：DS-DE-291（#609）交付件 `流转/交付-DS-DE-291-adj_factor口径污染码补真实复权因子-数据工程.md` ＋ 取证目录 `data/dsde291/`（清单/分类/残余证据/快照）＋ 库内只读实测
- **PM 自查结论**：PASS（PM-1247 粗评：154 码 NULL=0、3 残余码 R3 保留 NULL+unfillable_reason、写库量 0、md5 stable；派单「代表码」系示例口径偏差、数据工程按权威清单分层交付正确，**不返工**）
- **本单任务**：R11 独立复核，**不得替代 PM 自查**，须给出 PASS/FAIL 必附命令+输出

## 二、判据（E1~E6 + R1~R5，取源派单 §三 原文）

### 正向门槛
- **E1** 污染码清单落盘（154 码逐码，含 code/NULL行数/处理结果/证据路径），与 DS-DE-288 发现口径可对账（差异须说明）。
- **E2** 可补码：走 routeA 补入真实 `adj_factor`，补后该码在处理范围内 NULL 计数下降；补入值来自真实源（记录源与取数命令/时间戳）。
- **E3** 不可补码：保留 NULL + `unfillable_reason` + 源端证据，无默认值/无造数。
- **E4** 写库合规：写前快照（db_snapshot.py）、写后对账（before/after JSON）、仅触达清单内码的目标字段/行；无 schema 变更。
- **E5** 回归不破坏：受影响表的既有非目标码/字段不变（抽样对账）；相关既有测试不回归（给出 pytest 命令与结果）。
- **E6** 交付件落盘，含清单摘要/逐类计数（已补/不可补）/before-after/快照路径/风险与遗留。

### 反向门槛（任一命中即 FAIL）
- **R1** 填默认值/猜测值/造数补齐 adj_factor（命中即 FAIL）。
- **R2** 绕过 routeA 通道或绕过 R3 约束直接改写污染口径（命中即 FAIL）。
- **R3** 触达清单外数据/改 schema/改既有清洗规则语义（命中即 FAIL）。
- **R4** 无 before/after 对账或无快照证据就宣称完成（命中即 FAIL）。
- **R5** 与 DS-DE-289-A 并发占用 daily_chain/proc_lock 或并发写库冲突（命中即 FAIL）。

## 三、必须独立实证（不采信自述）

1. 库内只读复算：`PRAGMA query_only=1` / `quick_check`，154 码 NULL 计数逐码实测（预期 154 码 NULL=0；全表残余 NULL 仅 3 码 1573 行）
2. 取证目录机读件核对：`data/dsde291/pollution_code_list.json`（154 码逐码）、`classification.json`、`residual_unfillable_codes.json`（3 码 unfillable_reason+源端证据）
3. 写库量 0 的独立性核验：写前/写后快照 md5 stable 复核（本单无有效写属正确分层交付，R3 守，判通过不判 FAIL）
4. 残余 3 码（sz.000805/sz.000787/sh.600003）NULL 保留、未填默认值/造数核验
5. 缺失值如实登记，禁 mock 正确值

## 四、约束

- 只读库；禁写库、禁 commit/push（结案批次由 PM 统一做）
- 禁替数据工程补交付件；禁代写他单 DONE 回执

## 五、产出

- 复核报告：`流转/复核报告-DS-QA-265-独立复核-DS-DE-291-adj_factor口径污染码补真实复权因子-测试质量.md`
- 回执：`sessions/qa/DONE_DS-DE-291.md`（front-matter：`task_id: DS-DE-291` / `stage: test` / `role: qa`），由**执行方会话自己**落盘
- 结案评审（test-review/close）须对照本报告结论
