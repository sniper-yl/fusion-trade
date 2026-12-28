# 派单：SL-AR-041 · 龙虎榜席位历史回补口径裁定（seat_uid / AR-025 续期 / 别名枚举 / DDL）· 架构

> **单号**：SL-AR-041（#5062，策略线）｜**承接**：架构（SL-AR 段）｜**线**：SL-*
> **性质**：只读裁定单（零写库、不改现有表、不构造因子、不跑回测/OOS、不消耗 R3）
> **前置**：SL-DE-144（#5060，已结案）已证席位历史**可回补**：东财按日整市场接口 2005~2026 全覆盖，约 250~260 万行、10,756 次请求、串行约 1.5h / 3 并发约 0.5h；`OPERATEDEPT_CODE` 可作规范码；现存 `stock_lhb_seat` 仅 15 日 9,418 行、`stock_lhb_seat_alias` 0 行（AR-025 定为人工维护表）。
> **目标**：为 SL-DE-145 执行单出**四项口径裁定 + DDL 草案 + 验收判据**，使回补可一次做对、可幂等重跑、可回滚。

---

## 一、必答四项（逐条给结论，不接受「视情况」）

### 1. `seat_uid` 基

- 候选：① 东财 `OPERATEDEPT_CODE`（现成、稳定）；② `seat_name` 规范化后哈希；③ 二者组合。
- 必核：同码异址（DE-144 O-3 例 10140801）、伪码 0 / 10000128629 / 99999（O-1）、2005 机构席位带券商码（O-2）、上交所/深交所命名差异（O-4）。
- 输出：唯一 uid 生成规则、冲突处理、可回溯字段（保留原始 `seat_name` 与 `code`）。

### 2. AR-025 合并/更名续期

- 现规则：`stock_lhb_seat_alias` 为人工维护、无自动合并（DS-DE-086/102）。
- 必答：券商并购/营业部更名时，uid 复用还是新增？历史行是否回填新 uid？alias 表由谁维护、更新频率、是否需要 `valid_from/valid_to`。
- 输出：续期规则 + 对历史因子的影响评估（是否改变已测因子样本）。

### 3. 席位类型枚举分类

- 现 `seat_type` 取值与覆盖率须实测；给出规范枚举（如：机构专用/券商自营/沪股通/深股通/游资/其他）与判定规则（名称关键词 + 代码段 + 人工白名单）。
- 必答：`stock_lhb_inst_portrait_daily`（38 行/1 日）是否作为分类依据；游资映射 `stock_lhb_hm_map`（127 行）如何接入。

### 4. DDL 与表结构

- 二选一：① 新建 `stock_lhb_seat_history`（推荐：不改现役表、可回滚）；② 扩展 `stock_lhb_seat` 加 `seat_uid` 等列。
- 必含：字段清单（code/trade_date/reason/direction/rank/seat_name/seat_uid/seat_type/buy_amt/sell_amt/net_amt/buy_ratio/sell_ratio/as_of/vendor/source/source_tag/level_tag）、主键/唯一键、索引（code+trade_date、seat_uid+trade_date、as_of）、分区/分表建议（如需要）。
- 必答：历史 9,418 行如何迁移/对齐；`as_of` 口径（次一交易日）是否沿用；幂等键与重跑策略。

---

## 二、交付要求

1. **裁定表**：四项各一行「结论 / 依据 / 风险 / 对 SL-DE-145 的硬约束」。
2. **DDL 草案**：可直接在 `/tmp` 临时库 dry-run（只读主库，禁写生产库），给出 `CREATE TABLE` + 索引 + 幂等 upsert 语句；dry-run 结果附证据。
3. **回补执行规格**（供 SL-DE-145）：批次划分（按年/按日）、并发数、失败重试、断点续跑、行数校验（接口行数 vs 入库行数）、回滚脚本。
4. **验收判据**（≥8 条）：覆盖率（2005~2026 每年 ≥1 日抽样）、行数对账、uid 唯一性、伪码剔除、as_of 正确率、别名表维护流程、零写现役表、可回滚。
5. **证据矩阵**：`## Evidence Matrix` 七列，实算 MD5/size/mtime，禁占位符；`validate_evidence_matrix` 须 `(True, [])`。

---

## 三、边界与红线

- 只读主库（`mode=ro&immutable=1`）；**禁写生产库**；DDL 只在 `/tmp` 临时库 dry-run。
- 不构造因子、不跑回测/OOS、不消耗 R3；不改 `LOCKED_CONFIG`、G1–G7、复权口径。
- 不改现役表 `stock_lhb_seat` / `stock_lhb_seat_alias` / `stock_lhb_detail`；不复制生产库。
- 引用 DE-144 结论须给件名+MD5；外部资料标「未查证·待核」。

---

## 四、台账与状态

- 台账回合：`AR-151`（落笔前 grep 台账 `AR-151`=0）。
- 索引：`#5062 SL-AR-041` 已派发 → 执行中 → 待复核。
- 交付件：`交付-SL-AR-041-龙虎榜席位历史回补口径裁定-架构.md`。

---

*策略线守门人 · 2026-12-26 · SL-AR-041 派单（待通道恢复后 pre_dispatch_check + 投递）*
