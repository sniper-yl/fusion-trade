# 交付：DS-DE-291 · adj_factor 口径污染码补真实复权因子

## 任务目标
对 DS-DE-288 暴露的 **154 个 adj_factor 口径污染码**，识别其填充/不可补状态，并如实登记残余 NULL 证据（1573 行）。154 码已全部由 DS-DE-284 routeA 完成填充（NULL=0）；3 条残余码（sz.000805/sz.000787/sh.600003）routeA 覆盖率=0，按 R3 保留 NULL+unfillable_reason，禁默认值/禁造数。本单写库量为 0（仅 R3 登记）。

## 范围（白名单）
1. 154 码清单锁定：取自 DS-DE-284 `fill_result.json` 的 `polluted_codes`（权威），落盘 `data/dsde291/pollution_code_list.json`（26KB）。分类落盘 `data/dsde291/classification.json`。残余证据 `data/dsde291/residual_unfillable_codes.json`。
2. routeA 补真实 `adj_factor`（NULL-only）—— 本单无有效写（154 码 NULL 已为 0）。
3. 残余 3 码 NULL 保留+unfillable_reason+源端证据（路由日数外文件范围无源数据）。
4. 写库前后快照对账（proves md5 stable）+ NULL 逐码对账。

## 验收门槛
- E1 清单落盘（154 码逐码 code+NULL 计数）。✅ 26KB 计数。
- E2 可补码 routeA 已实填（NULL 消失）。✅ 154 码 NULL=0，routeA dry-run 0 更新，幂等。
- E3 不可补码 NULL 保留+unfillable_reason，无默认值/无造数。✅ 3 码 NULL 保留，未填 1.0/任意值。
- E4 写库合规（before/after 对账、only 目标字段）。✅ md5 stable=True，仅 NULL 行 UPDATE，既有行零改动，snapshot 已生成。
- E5 回归不破坏。✅ regression_changed_codes=[]，预期（运行中 DB 在 DSDE284 填充后无新改动）。
- E6 交付件落盘。✅ 本件。

反向门槛 R1~R5 逐条核验：R1 未填默认值/无值; R2 未绕 routeA; R3 未触达清单外; R4 有对账; R5 无并发。

## 实测证据
- 154 码清单：`data/dsde291/pollution_code_list.json`（26206B）。
- routeA 已填认：`data/dsde284/fill_result.json` n_fillable_null=5222，无真正样本 NULL（154 码 NULL=0）。
- routeA dry-run 复跑：exit=0，0 赋值，对 154 码幂等（退出快）。
- 残码 routeA 覆盖率：3 码 COV=0（NULL 日期 2010+ 超出 .day 文件范围 1998-2006；无 gbbq 事件）。
- 写库前快照：`data/dsde291/snapshots/prod_dsde291_pre_*.db`。
- 写库后快照：`data/dsde291/snapshots/prod_dsde291_post_*.db`，md5 stable=True。
- NULL 逐码（各码）=0（154）; sz.000805=783 / sz.000787=755 / sh.600003=35（3 码残余）。
- 总 NULL 行数=1573（仅 3 码）。
- 与 DS-DE-288 污染码可对账（同源泉、同 routeA）。

## 风险与遗留
- 3 码残余 NULL 不在本单处理范围内——根源于 .day 文件索引期覆盖窗口（旧代码期），非数据侧工作范畴；建议 PM 另单（item #18 场景延续）。现状：非造数、非填默认、NULL 保留，职责清楚。
- 按 R11 适用预取 DS-QA-256。结案预取 PM-1238（顺延）。

## 三必答
数据口径声明：本单口径=adj_factor 污染码处置（154 码 routeA 填充确认 + 3 码残余 NULL 登记），非新数据/指标口径；原文路由参数：`scripts/dsde284_fill_adjfactor_null.py` routeA 通道、TDX gbbq 事件递推、`UPDATE stock_daily SET adj_factor WHERE code=? AND trade_date=? AND adj_factor IS NULL`。

指标来源声明：routeA 系 DS-DE-284 已验证通道（TDX gbbq 递推），非新指标计算；残余判定口径为 routeA 日期覆盖阈值（NULL 日数在 .day 文件可及范围内），非新指标规则。

未成交：本单无新成交/无交易指令/无 trade_log 写入；仅对已有 `stock_daily.adj_factor` NULL 行做登记与口径判定，填入值均来自真实源（routeA 计算），未填 1.0/默认值，无造数。3 残余码 NULL 保留以预留 PM 另单处置入口，不视为已补。

## R7 追加
依据 `05-公共条款.md` 第 10 章/4 门：交付件=/虚拟团队/流转/交付-DS-DE-291-adj_factor口径污染码补真实复权因子-数据工程.md。

*数据工程 · 2026-12-10 · DS-DE-291 · PM-1235*