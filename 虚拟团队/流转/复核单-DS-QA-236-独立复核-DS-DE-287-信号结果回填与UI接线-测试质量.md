# 复核单：DS-QA-236 · 独立复核 DS-DE-287（信号结果回填 + siglib UI 接线）

> **委托方**：PM（系统线）　**承接**：测试/质量　**性质**：R11 独立复核（写库单必派，05 §四 不享免 R11 豁免）
> **前置**：PM 粗评 PASS（`粗评-DS-DE-287-信号结果回填与UI接线-PM.md`，PM-1134）
> **复核对象**：`交付-DS-DE-287-信号结果回填与UI接线-数据工程.md`（mtime 12-07 22:4x）+ 取证 `data/dsde287/` + 代码改动（storage.py / scripts/dsde287/ / web/server.py / web/src BacktestView.tsx siglib 分支 / config/daily_chain.yaml）
> **补记**：本复核单为 PM 补全 R11 链（任务卡经索引对齐进 test 后粗评/复核单缺位，台账 DE-297 自注「委托卡尚未落盘」）——本回合补落，QA 按本单独立实测。

## 一、R11 五重点（独立重跑，不采信交付自述）

1. **E1 扩列与既有行零改动独立核**：signals 表 15 列 = 原 8 + 新 7（outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch/data_date）；写库前快照逐字段比对既有 8 列 equal=true；`migrate_schema` 幂等重跑无报错
2. **E2 回填真实性独立复算**：存量 345 条——有前向数据的抽 ≥10 条用 `_calc_subsequent_returns` 同口径独立重算逐位吻合；数据不足为 NULL（`fwd_ret_5d=0` 精确 0 行、无 NULL→0、无插值造数）；`outcome` 非空而 fwd5 空矛盾行 = 0；`batch` 如实 NULL（库内无批次表）
3. **E3 口径一致性独立核**：前复权 `apply_hfq`（R5 同基准，未引第三套口径）；`signal_price` 全行真实价（关注 logger.py 无数据时返回 0.0 的遗产行为，本表不得出现 0/NULL）；md5 before/after 对照可解释
4. **E4 端点与 UI 独立实测**：`/api/signals` 返回新字段 + summary（n_total/n_judged/n_fwd5 + hit_rate_5d/avg_fwd_ret_5d/sell_correct_rate/sell_fly_rate，NULL 不参统计）；siglib 子页 Playwright 复跑（bt:siglib fwdhist 图 + pill 条 + 8 列台账 + KPI）；console errors=0；**R-C1 禁字段（confidence/trigger_factor/position_suggestion）未露**；`npm run build` EXIT=0
5. **E5 零回退独立核**：既有表/行零改动（除 signals 扩列 + 新列回填外）；不触碰 filled 标记；不碰 074/075 在办视图分支；daily-chain step 配置核对（部署不属本单）

## 二、重点抽验（PM 转交）

- **快照合规**：写库走 `db_snapshot.py`（非 cp/shutil），快照不入 git
- **幂等性**：回填脚本二次执行等值 UPDATE 零落盘（db+wal+shm 三哈希一致）
- **遗留 1**：`signal_price` 遗产返回行为——本表实测无 0/NULL 须独立确认
- **遗留 2**：`batch` NULL 如实——确认无硬凑
- **遗留 3**：daily-chain step 已挂配置、生产部署待 PM——核对配置存在性与 depends_on，部署动作不属本单

## 三、反例（≥3）

| # | 反例 | 期望 |
|---|---|---|
| R1 | 数据不足硬填 0 / 编造命中率 / NULL→0 | FAIL（禁造数） |
| R2 | 前向收益用未复权价 / 引第三套口径 | FAIL（R11 红线，必须前复权） |
| R3 | 改既有 signals 8 列 / 改复权口径 | FAIL（仅扩列） |
| R4 | UI 照抄原型示意数字（SG2 种子随机值） | FAIL（须回填实算） |
| R5 | R-C1 研究结论字段上前台 | FAIL |

## 四、交付要求

`复核报告-DS-QA-236-独立复核-DS-DE-287-信号结果回填与UI接线-测试质量.md` 落 `虚拟团队/流转/`；首屏「产出会话：测试/质量」+ 复核对象 + 本复核单；mtime 晚于本复核单；取证 `data/qa236/`（不入 git）非零。

*PM · 2026-12-08 · PM-1134 · 复核单 DS-QA-236（DS-DE-287 R11 补派）*
