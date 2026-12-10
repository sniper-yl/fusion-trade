# 派单：DS-QA-261 · 独立复核 DS-DEV-291（live 实盘接口 + 前端实盘页接线）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-261（索引 #611 备注，系统线测试/质量）
**R11 类型**：R11 独立复核（后端只读 live 接口 + 前端接线）
**上游**：DS-DEV-291（#611，PM-1257 派 R11）
> **补记说明（PM-1258）**：PM-1257 派 R11 时只落了 todo + PENDING，**漏出本派单件**；本件为补记，判据取自 `派单-DS-DEV-291-live实盘接口与前端接线-开发.md` §三，不新增/不改判据。

## 一、任务说明

- **复核对象**：DS-DEV-291（#611）交付件 `流转/交付-DS-DEV-291-live实盘接口与前端接线-开发.md` ＋ 取证目录 ＋ live 库只读实测
- **PM 自查结论**：PASS（PM-1247 三必答补全后受理 + 粗评通过）
- **本单任务**：R11 独立复核，**不得替代 PM 自查**，须给出 PASS/FAIL 必附命令+输出

## 二、判据（E1~E5）

- **E1 四接口实现 + 只读 live 库**：`GET /api/live/trades`（live_trade ORDER BY trade_date，433 笔）、`/api/live/positions`（未平仓聚合：买入累计−卖出累计>0）、`/api/live/equity`（live_equity_snapshot）、`/api/live/cash-flow`（live_cash_event + live_transfer）；**live db 零写入断言**；PROD/SIM 零触碰（连接 `mode=ro` / `query_only`）
- **E2 实盘页读 live**：433 笔成交可见（抽样对账用户 xlsx）；持仓 = 未平仓聚合正确；equity 展示
- **E3 SIM 旧数据与 live 分离**（模拟回测区，不与真实成交混）；10 只 unmatched 显示「代码待核」（不猜 code）；红线 caption 在位
- **E4 build 通过 + 交互实测**：既有交互（行点击→抽屉等）不回归；console 0
- **E5 交付件 + 取证目录**：非零取证齐全

## 三、必须独立实证（不采信自述）

1. live 库写前/写后 md5 + `quick_check` 对照（断言零写入）
2. 四接口实跑输出与字段口径（对照 DS-DE-292 #610 契约）
3. 433 笔与 xlsx 抽样对账（自行抽样，不采信开发自述）
4. 缺失值「—」不填 0；**禁 mock 正确值**

## 四、约束

- 只读 live/PROD/SIM 库；禁写库、禁 commit/push（结案批次由 PM 统一做）
- 禁替开发补交付件；禁代写他单 DONE 回执

## 五、产出

- 复核报告：`流转/复核报告-DS-QA-261-独立复核-DS-DEV-291-*-测试质量.md`
- 回执：`sessions/qa/DONE_DS-DEV-291.md`（front-matter：`task_id: DS-DEV-291` / `stage: test` / `role: qa`），由**执行方会话自己**落盘
- 结案评审（test-review/close）须对照本报告结论
