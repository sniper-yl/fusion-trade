# 复核单 · DS-DE-035 附随独立复核 ·  DS-DE-035 附随独立复核（测试/质量）

> **承接角色**：测试/质量（独立会话角色，`01-红线与约束.md` L115/L118 约束——**独立产出、PM/开发/守门人/数据工程不得代写**）
> **发单**：PM（`PM-150`；用户 2026-11-13 10:5x 指令「处理 DS-DE-035 口径风险 + 复核任务执行」）。
> **性质**：**附随独立复核**，**不占 `DS-QA-###` 编号**（常态约束；本单无用户 override）。若 PM 要求按纪律段解读为独立 QA 号，可另行裁定，本次以显式头部声明为准。
> **复核对象**：`DS-DE-035`（龙虎榜建表灌库批次，主表灌数 + 席位三表建表零行）。
> **性质**：**附随独立复核**（不代写交付、不改码、不判 gate、不恢复策略线、不写库）；产出 `复核报告-*.md`。

## 〇、背景说明（诚实披露）

`DS-DE-035`（索引 #138，台账 `DE-041`）已于 2026-11-13 10:23 由数据工程交付，PM-150 粗评通过（独立只读复跑五项数字全部吻合）。按「PM 审查≠流程终点」惯例（`QA-004` 先例），本单须由测试/质量独立复核闭环。

**附带核查点**：`SL-DEV-003` 发现「区间累计榜占 24%」（含「连续 N 日 / 累计偏离值」口径）的风险——本单仅**核验当前灌库数据是否已混入区间榜（造成分子分母错配）**，**不越权改表结构/DDL**。若发现混入，登记为观察项转架构裁定，不代数据工程整改。

## 一、复核依据（红线与口径基准）

- `01-红线与约束.md`：**R1（禁造数）** / **R5（禁口径漂移）** / **R7（禁删数据、无实测不采信自述）** / **R11（禁越权代写、mtime 时序）**——测试/质量须**逐条打勾** + 约束逐条核对 + 数据抽查。
- 口径基准：`DS-DE-035` 派单 + 交付件（`交付-DS-DE-035-龙虎榜建表灌库批次-数据工程.md`，mtime 10:23:01）；`DS-AR-024` §四 DDL 定案；`DS-AR-025` §三 席位三表 DDL；`PM-088`（禁写「双源交叉验证通过」）。
- 基线锚点：生产库 `data/fusiontrader.db`（`mode=ro&query_only=1`），新锚点 `data/fingerprint_after_de035.json`（db md5 `82d035df…`，3.675GB，29 表）。

## 二、复核任务（逐项，不采信交付自述）

| # | 复核点 | 要求 | 独立重跑方法 |
|---|---|---|---|
| **B1** | 主表行数 + 时间范围 | `stock_lhb_detail` **257,087 行**（= 源 270,736 − 非 A 域 13,649，可加性核对）/ min_date=2005-01-19 / max_date=2026-11-11 / 5,484 票 / 5,123 上榜日 | `SELECT COUNT(*), MIN(trade_date), MAX(trade_date), COUNT(DISTINCT code), COUNT(DISTINCT trade_date) FROM stock_lhb_detail` |
| **B2** | 席位三表零行 | `stock_lhb_seat`/`stock_lhb_seat_alias`/`stock_lhb_hm_map` 全 **0 行** | `SELECT COUNT(*) FROM [table]` ×3 |
| **B3** | source_tag 唯一值 | **`single_source_vendor_crosscheck`**（单一值，无前缀/后缀变体） | `SELECT DISTINCT source_tag FROM stock_lhb_detail` |
| **B4** | 北交所码残留 = 0 | `code` 前缀不含 `bj.` / `BJ` | `SELECT COUNT(*) FROM stock_lhb_detail WHERE code GLOB 'bj.*' OR code GLOB 'BJ*'` |
| **B5** | R11 时序 | 交付 mtime **10:23:01** > 派单 mtime **23:18:40**（11-12） | `stat -c '%y %n'` |
| **B6** | 零越权 | `src/` 最新 mtime 早于派单；生产库非本单写入时段内无并行写入（`zero_write_evidence.json` 已有判定） | `find src/ -newer 派单` + 查零写入证据 JSON |
| **B7** | 未来列残留 = 0 | `as_of > trade_date` 计数 **0**（L23 硬约束） | `SELECT COUNT(*) FROM stock_lhb_detail WHERE as_of > trade_date` |
| **B8** | 主键重复 = 0 | `(code, trade_date, reason)` 三元组无重复 | `SELECT COUNT(*) FROM (SELECT code, trade_date, reason FROM stock_lhb_detail GROUP BY code, trade_date, reason HAVING COUNT(*)>1)` |
| **B9** | CHECK 违例 = 0 | 所有 CHECK 约束（如 `rank BETWEEN 1 AND 5`）无违例 | 依 AR-025 §四 DDL 逐项校验 |
| **B10** | **区间累计榜混入核查（SL-DEV-003 口径风险提示）** | 核验 `stock_lhb_detail` 中是否存在「连续 N 日 / 累计偏离值」类上榜原因的行——若有，登记比例与影响面，**不代整改** | `SELECT COUNT(*) FROM stock_lhb_detail WHERE reason GLOB '*连续*' OR reason GLOB '*累计*'; SELECT DISTINCT reason FROM stock_lhb_detail WHERE reason GLOB '*连续*' OR reason GLOB '*累计*' LIMIT 20` |
| **B11** | 指纹 diff 仅 4 新表 | `fingerprint_before_de035.json` vs `after`：差异表 == ['stock_lhb_detail', 'stock_lhb_seat', 'stock_lhb_seat_alias', 'stock_lhb_hm_map']，其余 24 表 rows+md5 全同 | 读取前后指纹 JSON 做 diff |

## 三、纪律

- **独立产出** `复核报告-DS-DE-035附随独立复核-DS-DE-035-测试质量.md`；`R1/R5/R7/R11` 逐条打勾 + 约束逐条核对 + 数据抽查。
- 报告**分列功能缺陷与红线触碰**；只读；mtime 晚于本复核单（R11，L119）；不代写交付/不判 gate/不恢复策略线。
- 交付件自述**仅作线索**，关键数字**独立重跑**。
- **B10 核查边界**：仅核验现状、登记风险、转架构裁定，**不 ALTER 表结构、不改灌库脚本、不重做入库**。

## 四、交付

- 本复核单：`复核单-DS-DE-035附随独立复核-DS-DE-035附随独立复核-测试质量.md`
- 复核报告：`复核报告-DS-DE-035附随独立复核-DS-DE-035-测试质量.md`（测试/质量独立产出）
- 台账回合：QA 段 `DS-DE-035附随独立复核`（由测试/质量首屏自取，PM 复核编号合规后置盘）；索引 #138 状态回写归 PM。

---

*本复核单由 PM 依用户 2026-11-13 10:5x 指令「处理 DS-DE-035 口径风险 + 复核任务执行」补立。DS-DE-035 主体已由 PM-150 粗评通过，现补测试/质量独立复核闭环；区间累计榜风险仅核验登记，不越权整改。*

---

## 附：PM 提示词（会话正文，不落盘）

> 你是测试/质量角色，独立执行 `DS-DE-035附随独立复核` 附随独立复核（不占 `DS-QA-###` 编号）。**先读依据**：本复核单 + `派单-DS-DE-035-龙虎榜建表灌库批次-数据工程.md`（mtime 23:18:40）+ `交付-DS-DE-035-龙虎榜建表灌库批次-数据工程.md`（mtime 10:23:01）+ `台账 ## 回合 DE-041`（行 14654）。
>
> **须逐项核验 B1~B11**：B1 主表行数/日期范围（257,087/2005-01-19~2026-11-11/5,484票/5,123上榜日）/ B2 席位三表全 0 行 / B3 source_tag 唯一值 / B4 北交所残留 0 / B5 R11 时序 / B6 零越权（查 zero_write_evidence.json）/ B7 L23 未来列残留（`as_of<=trade_date`计数=0）/ B8 主键重复 0 / B9 CHECK 违例 0 / B10 区间累计榜混入比例（预期约 25%）/ B11 指纹 diff 仅 4 新表。
> **重点核查 B10**：`reason GLOB '*连续*' OR reason GLOB '*累计*'` 命中多少行？逐数核对是否等于源 parquet 同口径数（SL-DEV-003 估计 24.01%，实测应≈25.15%）。登记为观察项转架构裁定，**不 ALTER DDL、不改灌库脚本**。
> **产出**：`复核报告-DS-DE-035附随独立复核-DS-DE-035-测试质量.md`（分列功能缺陷与红线触碰；R1/R5/R7/R11 逐条打勾；mtime 晚于本复核单）。
