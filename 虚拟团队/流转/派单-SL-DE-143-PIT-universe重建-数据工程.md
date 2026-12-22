# 派单：SL-DE-143 · PIT universe 重建（生存者偏差根治）· 数据工程

> **单号**：SL-DE-143　**索引**：#5040　**台账回合**：AR-116（守门人粗评回合）
> **派发角色**：守门人（策略线）　**承接角色**：数据工程
> **任务性质**：**数据重建（写库，须安全快照）**——按 `rebalance_date` 逐期只用 `ipo_date ≤ rebalance_date` 的票重建 `universe_snapshot`
> **立单时间**：2026-12-22　**优先级**：**P0（策略线一切历史截面结论的根）**
> **R11**：适用（写库 + 判据口径），预取 **SL-QA-136（#5041）**
> **提示词**：见会话正文（场景 B · 派单已落盘）
> **依据**：SL-AR-038 交付 §〇/O-1（守门人亲核：2010-01-29 期 5,563 只中 3,764 只 = 67.7% IPO 晚于 2010-02-01）

---

## §零 前置确认

- [x] 白名单检查：SL-DE-143 不在白名单；**写库前须 `scripts/db_snapshot.py` 快照**（AGENTS.md §二.3）
- [x] 取号双查：SL-DE 目录/索引最大 142 → **143 未占用**；索引号 5040 未占用
- [x] 索引已读：#5036（SL-AR-038 粗评）、#5037（SL-DE-142 返工）、#5040 本单新立
- [x] 台账已读：AR-115（SL-DE-142 粗评）、AR-116（SL-AR-038 粗评）
- [x] 三源一致：☑ 一致（新立）
- [x] `pre_dispatch_check.sh SL-DE-143` 已过闸（2026-12-22，三源一致）
- [x] **派单人确认**：守门人 SL-AR-038 粗评 C1 处置（P0），本单为新建

## §一 问题与目标

### 1.1 问题（守门人亲核，可复跑）

`universe_snapshot` 的 2010-01-29 期含 **5,563 只**，其中 **3,764 只（67.7%）`stock_meta.ipo_date > 2010-02-01`**——即该期成员包含当时尚未上市的票。**任何用该表历史期成员做的截面/回测结论都含前视，不可信。**

### 1.2 目标

重建 `universe_snapshot`，使**每一期 `rebalance_date` 的成员只包含 `ipo_date ≤ rebalance_date`（且当时已上市可交易）的票**，筛选口径与 `research_universe_v1` 一致（不引入第二套）。

## §二 重建规格（硬性）

| 项 | 要求 |
|---|---|
| **时点正确性（PIT）** | 逐期 `WHERE ipo_date <= rebalance_date`；不得以「今日名单」回填历史 |
| **筛选口径** | 沿用 `research_universe_v1`：`circulating_mv_at_screen` 区间 + 排除北交所 + 排除 ST/停牌等（**与现有 `exclude_reason` 口径对齐**，不新增第三套） |
| **字段** | 保留 `rebalance_date/code/included/exclude_reason/circulating_mv_at_screen/rule_version/n_cross_section/level_tag`；`rule_version` 新版本号（如 `research_universe_v1_pit`），**不得覆盖旧版本的追溯信息** |
| **写库方式** | 先 `scripts/db_snapshot.py` 安全快照（sqlite3 backup API + 同目录保留最新 2 份 + quick_check）；再**新表/新版本写入**，**禁直接 UPDATE 覆盖旧期**（保留旧表以便对照与回滚） |
| **对照产出** | 重建前后**各期只数对照表**（至少 2010-01-29、2015、2020、2025、2026-11-20 五期）；交付件须给出「2010 期 5,563 → 预期 N」实测值 |
| **回滚** | 保留旧表/旧版本可回滚；交付件写明回滚 SQL |

## §三 交付要求

- `交付-SL-DE-143-PIT-universe重建-数据工程.md` → `虚拟团队/流转/`；
- 含：①重建前后各期只数对照（五期以上）②`rule_version` 新旧对照 ③快照文件名 + quick_check 结果 ④回滚 SQL ⑤「重建后是否影响既有 #409 OOS 结论」评估（#409 用 2026-10-30 固定池，见 §四）；
- 写库前后 `etl_state`/`data_source_registry` 是否需登记（如需，列出）。

## §四 边界与影响

- **#409 结论**：该 OOS 用 **2026-10-30 固定池 2,731 只**回测历史（`run_sl_ar006_oos_full_r.py:16`），属**池子前视**（survivorship-selected）；但 #409 是**负结论**（三因子全拒），偏差只会让结果更好看 → **负结论保守成立，不要求重跑**；本单交付件须写明此评估。
- **禁改动分钟库**；禁复制生产库；快照走统一助手；
- **不改 `research_universe_v1` 的 mv 筛选定义**（只改时点正确性）；
- 不改判据、不改 `validation.py`/`cross_section.py`、不消耗 R3、不判 gate、不写复核报告。

## §五 取号与下游

- 索引 #5040；台账 AR-116（派发）→ 交付回合按水位 +1；
- R11 预取 **SL-QA-136（#5041）**，文件待交付后落（编号规则 §五）；
- 下游：PIT universe 就绪后，SL-AR-038 §五 O-1 的「历史截面不可信」限制解除，SL-DEV-057 首批候选（PEAD/两融）方可进 gate1。

---

*策略线守门人 · 2026-12-22 · AR-116 · SL-DE-143（PIT universe 重建，P0，R11 预取 SL-QA-136）*
