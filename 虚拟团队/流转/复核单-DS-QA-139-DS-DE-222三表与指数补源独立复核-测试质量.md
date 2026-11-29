# 复核单 DS-QA-139 · DS-DE-222 三表建表与指数补源 独立复核（R11）→ 测试/质量

| 项 | 值 |
|---|---|
| 单号 | **DS-QA-139**（双查自证：流转目录 0 文件命中、台账 0 命中；DS-QA-138=DS-DEV-028 已结案） |
| 复核对象 | **DS-DE-222**（索引 #467）：`交付-DS-DE-222-UI前端三表建表与指数补源-数据工程.md`（含 §五 续令节） |
| 对应台账 | **DE-222**（首轮执行）、**DE-223**（续令补全） |
| 复核执行 | **测试/质量会话独立产出 `复核报告-DS-QA-139-…-测试质量.md`**（R11：报告唯一合法产出者=测试/质量） |
| 开单依据 | ⚠️ **用户 2026-11-29 当场指令**「R11 独立复核 - 完成后派 DS-QA-XXX 复核」——由数据工程会话代开本复核单（用户当场明确指令，优先级第 1 层；非按角色分工常态，留痕于此与台账 DE-223）。**R11 实质不变：复核报告必须由测试/质量独立重跑产出，任何角色不得代写。** |
| 性质 | 写库变更复核（生产库 + benchmark + SIM 三库六步写入） |

---

## 一、复核范围与必核项

| # | 必核项 | 方法要点 |
|---|---|---|
| 1 | 三表 schema 与 DEV-027 §四 DDL 逐列一致（生产库 market_judgement 9 列 / backtest_equity 3 / etl_run_log 8；SIM etl_run_log 同构） | `PRAGMA table_info` |
| 2 | 六步留痕完整：9 组锚点（首轮 bench/prod/sim + 修正 prod_fix/prod_fix2/sim_fix + 续令 round2/{bench,prod,sim}），每组含备份 md5/size/mtime、副本验证、指纹 changed=预期集合、无越界 | `data/dsde222/**/anchor.json` + fp_diff.json；抽 2 组复算备份 md5 |
| 3 | **market_judgement 11 行逐日真实性抽算**：抽 ≥3 日独立重算（指数收盘/涨跌 ← TDX .day；成交额/涨跌平 ← stock_daily；滚动 3 日 9000 亿条件；stage 确定性规则复现） | 自实现重算，不复用被复核函数；`data/dsde222/round2/backfill_facts.json` 对照 |
| 4 | 三禁字段（position_advice/allow_action/forbid_action）全 NULL；研判文本无方向指令/无因子加权分（只许事实陈述+预声明条件规则，示例阈值须标注待定版） | 查表 + 文本审读（裁定 §四.2） |
| 5 | **7 指数账**：逐源行数/覆盖起止 vs 源文件复算（TDX 5 文件 + csindex 官方）；gap 零重叠（000300/905/852 只含 >11-13 缺口）；重叠日两源一致性 rel≤1e-6 复测；csi932000 skipped_ohlc_null=2 的 R1 处置；既有 akshare 11,124 行零改动 | 独立重算 |
| 6 | 禁 mock：全脚本 grep；932000 登记口径（fact/cover/declared_unverified）与 csindex 实取一致 | grep + 查表 |
| 7 | 生产库其他表零改动：独立全表指纹复算（stock_daily 等 49 表）+ 六步守卫记录核对 | `all_table_fp` 自实现或复用只读 |
| 8 | backtest_equity 空表 + 无源登记真实性：核实仓库确无已落盘净值序列（find/grep 复测）；核实「重跑将失配」论断（11-28 后 adj_factor 已更新） | 独立取证 |
| 9 | etl_run_log 4 行（生产 2 + SIM 2）与锚点 ts 一致、detail 与事实一致 | 对照 anchor |
| 10 | curl 四端点复测：judgement 返回 11-29 视图行 / etl-logs 2 行 / equity 空曲线 200 / indices 现状（端点两处设计限制为已报 PM 事项，非缺陷） | curl |
| 11 | 边界：web/server.py、web/src/ 零 diff；未 git add/commit；未判 gate/OOS | git status + 文件核查 |

## 二、复核分层与判据

- 数据面（3/5/6/7/9/10）为事实层，独立重算逐项核对；
- 文本面（4）为口径审读（对照 AR-066 §四.2/§九.2 原文）；
- 红线自查：R1（无造数/缺失如实登记——重点核 csi932000 跳行、backtest_equity 无源登记、932000 首轮如实登记）、R7（证据链完整可复跑）、R11.1（本单报告 mtime 须晚于本复核单）、R12（编号 DS 前缀=系统线 ✓）。
- 已知非缺陷项（不扣分，已在交付/台账申报）：indices 端点两处设计限制（日历今日键 + 硬编码 3 码）、研判日更任务缺位、etl_run_log 双库位置待 PM 定版、既有 akshare 3 源止于 11-13。

## 三、边界

- 复核全程只读：库访问 `mode=ro`；未写任何库；未改 scripts/、src/、web/；未 git add/commit；
- 临时产物放 /tmp，复核后自清；
- 不判 gate/OOS、不消耗 R3/R6；
- 本单为**系统线**（DS 前缀），派单归 PM——本复核单由数据工程依用户当场指令代开，**主表 #467 状态回写仍归 PM**。

## 四、时点

- 复核单落盘：2026-11-29 09:5x；
- 报告须晚于本单 mtime（R11.1）；完成后交 PM 结案评审（粗评在独立复核之后的流程顺序以 `纲领/01-状态与流程定义.md` §三为准）。
