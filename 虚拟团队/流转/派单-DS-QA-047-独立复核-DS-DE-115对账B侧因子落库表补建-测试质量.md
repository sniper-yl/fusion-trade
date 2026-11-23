# 派单 · DS-QA-047 · 独立复核 DS-DE-115（对账 B 侧逐票因子落库表补建方案①）（测试/质量 · 系统线）

> **单号**：DS-QA-047（QA 段前最大 DS-QA-046；落盘前 `grep DS-QA-047` 全库=0 自证，只增不复用。**编号由 PM 统一分配**，§五.2 分配即登记）
> **派发角色**：项目经理 PM（兼产品）——系统线派单权唯一持有者
> **承接角色**：测试/质量（真独立会话，非子代理，非编排子代理）
> **线别**：系统线（DS-DE-108 第2项 B 侧对拍源补建，落实架构 `DS-AR-050` 并案项）
> **复核对象**：`交付-DS-DE-115-DA-CMN-02对账B侧因子落库表补建-数据工程.md`（mtime 2026-11-20 17:32:05）+ `派单-DS-DE-115`（16:19:06）+ `data/dsde115/` 全证据 + `scripts/dsde115_*.py` + `scripts/de038_parity_check.py` 改造后
> **复核定位**：**验证"建表 + de038 第2项真实对拍改造"真实性**，R11 独立复核。**复核放行 ≠ de038 第2项出实测值 ≠ R5 死线闭环 ≠ DS-DE-108 结案**（见 §四）

---

## 一、复核背景
架构 `裁定-DS-AR-050` 并案指出：`de038_parity_check.py` 第2项 `2_indicator` 原 L195~212 无条件 `cmp_notrun += 1`，即使 T+1 补跑也永远出不了 PASS/MISMATCH。PM 派 DS-DE-115 补 B 侧对拍源（方案①建 `post_close_daily_factors` 表）。交付件称：表建成 2728 行、de038 第2项死代码删除改为真实对拍、dry-run 双路径实证通过、当日真实运行仍 NOT_RUN（诚实）。PM 已独立复跑（单测 12/12、dry-run 双路径、B 侧表 2728 行、生产库 mtime 14:17:57 未变），按 R11 派独立复核。

## 二、前置状态核实表（派单规范强制）

| 核查项 | 核查结果 | 核查人/时间 |
|---|---|---|
| 白名单检查 | 非白名单任务（DS-QA-047 不在 DS-QA-034 / DS-AR-046 / DS-DE-101 / DA-SYS-05 / hm_map / DS-SYS-05 之列） | PM 19:5x |
| 读索引实行 | 复核对象 DS-DE-115 在索引 #307，PM 本次已从"已派单·在途"改为"已交付·粗评 PASS_WITH_CAVEAT·待 R11" | PM 19:5x |
| 读台账最新回合 | DS-DE-115 交付回合 DE-133（2026-11-20 17:3x），交付件 mtime 17:32:05 | PM 19:5x |
| 读交付件 mtime | 2026-11-20 17:32:05 > 派单 16:19:06，正序成立 | PM 19:5x |
| hm_map 专项核查 | 不涉及（本单为 de038 第2项对拍源补建，非 hm_map registry 写库） | PM 19:5x |
| 三源一致性 | 索引 = 台账 DE-133 = 交付件 mtime，一致 | PM 19:5x |
| 派单前置脚本 | `pre_dispatch_check.sh DS-DE-115` 返回"允许生成派单" | PM 19:54 |

## 三、常规复核项（逐项给结论）
1. **建表真实性**：`store_sys_realtime.db.post_close_daily_factors` 是否真实建成、行数（PM 实测 2728）、主键 `(code,trade_date)` UPSERT 幂等、字段齐（factor_json / price_caliber / source_tag / hist_rows / as_of / ingested_at / note）；建表时零数据行（R1）；建表前后 md5 留痕齐。
2. **B 侧写入源**：`scripts/dsde115_post_close_factors.py` 是否读生产库 `stock_daily` **mode=ro** raw 未复权 OHLCV → `src.indicators.compute_all` 唯一入口（R4 零旁路公式）；防造数硬闸（目标日 > 生产库最新日 exit 2 拒写、当票无 post_close 行跳过）；实跑 2728/2731 写入、3 只跳过如实。
3. **口径契约（关键·DS-DE-112 同型坑）**：A/B 23 因子键集 identical、`price_caliber='raw'` 列级固化、de038 对拍拒收非 raw 行。PM 实测取 A 侧三只票用 raw 路径重算 23/23 吻合（rel=0）；请测试独立复核此"raw 口径"契约是否真成立——若误用 hfq 会否现 100% 假 MISMATCH。
4. **de038 第2项改造**：原 L195~212 无条件 `cmp_notrun += 1` 是否真删除；B 侧改读 `post_close_daily_factors.factor_json`；对拍核心提取模块级 `compare_factor_maps()` 单一逻辑来源；阈值 `indicator_rel_parity=0.001` 硬编码未放宽（比 AR-049 契约 0.005 取严）；B 侧无当日行→NOT_RUN、有行出 PASS/MISMATCH；其余第1/3~7项零改动（diff 仅第2项+阈值）。
5. **验证矩阵**：单测 `scripts/dsde115_test_compare.py` 12 用例（PM 复跑 ALL PASS）；dry-run 40 票 920 对 0 误报 + 注入 3×1% 扰动精确抓出 3 对 MISMATCH（`data/dsde115/dryrun_parity_output.log`）；改造后 de038 真实运行报告 `data/de038/parity_report_2026-11-20T17-28-51plus08-00.json` 第2项=NOT_RUN（诚实）。
6. **零越权**：生产库 mode=ro、mtime 14:17:57 未变；未改 `src/`；未判 gate、未触 OOS、未升 admission；未起子代理；未写 `复核报告-*.md`（R11）；既有 `data/dsde108/`、`data/de038/` 历史报告未动（R7）。

## 四、结论与边界
- 结论三档 PASS / PASS_WITH_CAVEAT / FAIL，逐项给结论+依据，不得回避。
- **三处 PM 已知关注点请测试独立裁定**：① 阈值 0.001 vs AR-049 契约 0.005 的取严差异（交付件已上报、未改契约）——是否合规；② `stock_daily` 近10日 `adj_factor` 全 NULL（卡 de038 第3项复权对账，归 DS-DE-117 回填链，非本单范围）——交付件如实上报是否充分；③ 表字段契约按派单 §3.1 待 PM 转架构确认定稿——本复核不替架构裁定。
- 报告落 `虚拟团队/流转/复核报告-DS-QA-047-....md`，QA 段回合自取；**不改主表状态行**。
- **复核放行 ≠ de038 第2项出实测值 ≠ R5 死线闭环 ≠ DS-DE-108 结案**：真实 PASS/MISMATCH 实测值须等 11-21 T+1 B 侧入库（DS-DE-117 链）→ 因子作业落 11-21 → 补跑 de038 四项全出实测值 → 另立 R11 → PM 粗评。本复核只认证"建表与改造真实"。

## 五、依据链
`交付-DS-DE-115` 全文；`派单-DS-DE-115`；`裁定-DS-AR-050` §一并案/§三；台账 PM-397/399/401 + DE-133；PM 本轮独立复跑记录；`data/dsde115/` 全证据；`scripts/de038_parity_check.py` L90/L224~283；`01-红线与约束.md` R1/R4/R5/R7/R11；`系统线任务派单编号规则.md` §五.2。

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
