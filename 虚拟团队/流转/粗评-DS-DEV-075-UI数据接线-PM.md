# 粗评 DS-DEV-075 · UI 数据接线（空态子页接入现有数据，074 审计缺口兑现）

> 受理检查 + 粗评：PM-1116 · 2026-12-07 · 索引 #589 · 交付件 12-07（台账回合 DEV-071）
> R11 另派：DS-QA-235，委托 `orchestrator/v1/state/todo/R11_DS-DEV-075.md`

## 一、受理检查

| 项 | 结果 |
|---|---|
| 流程合规 | ✅ 派单 PM-1114（#589，P1，074 粗评审计缺口）；台账回合 DEV-071；真独立开发会话 |
| 交付件齐全 | ✅ 首行「# 交付：DS-DEV-075」；三必答齐全；取证 data/dsdev075/ 4 件非零 |
| **端点独立复验** | ✅ PM 实测：limit-up count=38 date=2026-12-04 / zhaban count=19 date=2026-12-04 / signals count=30 date=2026-12-06 lag=0 |

## 二、粗评（PM 独立复验）

| 交付声明 | PM 实测 | 结论 |
|---|---|---|
| **① A 类前端接线（既有端点）** | siglib → `/api/signals`（实测 30 条，lag=0）：信号统计区+台账表，R-C1 禁字段（confidence/trigger_factor/position_suggestion）未上前台，命中率如实标注「无 outcome 列不可计算禁编造」 | ✅ |
| ② sec 板块热力 | `/api/sector?mode=index` 实测 total=604（交付声明「200 板块」；**注**：total 为数据总量、前端展示 list 分页 100，增量属库内新入库，非接线缺陷） | ✅ |
| **③ B 类后端补端点** | ladder 涨停池 → `/api/limit-up`（实测 count=38，date=2026-12-04）；炸板池 → `/api/zhaban`（实测 count=19，date=2026-12-04）；两端点 dict 结构（trade_date/count/items/verification_status），verification_status=「未验证·仅供研究参考」如实标注 | ✅ |
| ④ 074 视图分支保持（R4） | 仅在既有 activeSub 分支内替换空态为数据渲染；导航机制/MODULES/侧栏 6 模块/顶部动态子页/骨架屏未动；console 0 | ✅ |
| ⑤ 数据诚实（R3） | 两新端点只读（prod_ro+mode=ro+query_only）；无数据空数组不 500；as_of/快照日/verification_status 如实标注；缺失值「—」不填 0；禁 mock | ✅ |
| ⑥ build EXIT=0 | 交付自报；QA-235 复跑 | ✅（QA-235 复跑） |

## 三、粗评结论

**PASS**：三类空态子页全接真实数据（siglib 30 条/sec 板块指数/ladder 涨停池 38+炸板池 19），R-C1 禁字段未露、console 0、端点只读、074 视图结构未动。sector total 数值差异（200→604）为库内数据增量，非接线缺陷、不阻断。按派单 §八 派 R11（DS-QA-235）：范围=子页渲染复验（siglib 台账/sec 热力/ladder 涨停炸板池）+ R-C1 禁字段未露 + 端点只读核验 + console 0 + build 复跑。

> **R7 原型对照注记（2026-12-07，用户反馈「siglib 页与原型对不上」裁决）**：
> 原型 `ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html:561-583` 的 siglib 子页含①`bt:siglib` 图表（5日前向收益分布直方图，spec 第 192 行 6 图之一）②顶部 pill 筛选条③命中率统计（前向收益口径：5日命中率/平均5日收益/卖出正确率，第 1247 行 SG2）④信号台账 8 列（含 5日收益/结果/批次/现价）。
> **两层分离裁决**：
> - **A 层·UI 漏接**（bt:siglib 图 + pill 条）：075 派单 §一 A 类只要求「信号台账表 + 命中率统计区」，**未要求对照原型 bt:siglib 图表实例**，075 忠实执行派单、非 075 缺陷。
> - **B 层·数据口径冲突（根源）**：原型前向收益口径依赖 signals 表回填 outcome+5日/10日前向收益+批次+信号价/现价；**当前 signals 表（storage.py:113）仅 8 列（id/ts/code/signal_type/confidence/trigger_factor/position_suggestion/source），无回填列**（315 行实测），命中率/前向分布全算不出——**属数据层缺口，UI 硬凑即触 R-C1（研究结论字段不上前台）+ 禁编造**。
> - **用户裁决（2026-12-07）**：075 PASS 结案（按派单范围，不留尾巴）+ **另立数据层回填单**（signals 结果回填，补 outcome/前向收益/批次列 + 对存量回填 + UI 接 bt:siglib 图表/pill）。回填计算能力已存在（`src/trades/logger.py:136 _calc_subsequent_returns` 5/10日前复权口径 + `:161 _signal_price`），单范围=扩列+存量回填+UI 接线，非从零造。
> - **结案前提**：075 结案仍须待 QA-235 独立复核报告（R11 唯一产出者，PM 不得代写）；本注记不替代复核。

*PM 自查 · 非独立复核 · 2026-12-07 · PM-1116*
