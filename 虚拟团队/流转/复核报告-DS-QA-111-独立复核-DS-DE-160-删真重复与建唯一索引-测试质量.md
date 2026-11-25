# 复核报告 · DS-QA-111 · 独立复核 DS-DE-160（AR-068 落地：删真重复滚动行 2 条 + R-2 建唯一索引收尾）· 测试/质量

**产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
**派单**：`流转/派单-DS-DE-160-AR068落地删除真重复滚动行2条-数据工程.md`（PM-545 立单，索引 #406）
**被核对象**：`流转/交付-DS-DE-160-AR068落地删除真重复滚动行2条-数据工程.md`（含文末 R7 追加「R-2 建索引收尾」节，台账 DE-195/DE-197）
**口径来源**：`裁定-DS-AR-064-滚动重算落地数据模型缺口决策日字段与is_latest共存-架构.md`（**AR-068**，§Q3.1 先删后建、§Q1 索引落点）
**取证目录**：`data/dsqa111/`（`independent_verification_summary.md`，所有命令可复跑）
**本复核报告 mtime**：2026-11-25 ≈13:1x（晚于派单 11:0x / 交付件 11:5x / R7 追加 12:2x）
**复核性质**：全量 R11——不采信数据工程自述与 PM 结论，全部以只读直查生产库 + 取证文件 + 内存库复刻为准

**红线声明（全程遵守）**
- 零写生产库：全程 `mode=ro + PRAGMA query_only=ON`；UNIQUE 写拒绝行为用**内存库复刻**验证（零写生产库）
- 不删行、不改 is_latest、不代架构裁定 DS-AR-064、不跑 OOS 判定、不消耗 OOS 一次性判定权
- 不判 gate/admission/OOS/registry/资产、不代任何角色改产出、不起子代理、不装包、不常驻

---

## 〇、结论速览（三档）

**总评：PASS**

| 复核项 | 结论 | 关键证据 |
|---|---|---|
| **R-1 删重 4 项** | ✅ 达标 | fv=1344、id1339/1341 已删（现存 0）、id1338/1340 保留方在（现存 2）、MIN(ts)=2026-11-02T11:17:09.376017 逐位未变、同键重复组归零 |
| **R-2 建索引 3 项** | ✅ 达标 | 索引 `ux_fv_factor_hp_source_decision_date` 在位、UNIQUE、列序 `[factor,holding_period,source,decision_date]`、`WHERE window_end IS NOT NULL` 部分索引 |
| **UNIQUE 写拒绝** | ✅ 达标 | 内存库复刻：A 同键二次 INSERT 被拒（`UNIQUE constraint failed`）、B 静态 NULL dd 行不受约束（INSERT 成功） |
| **AR-063 判据** | ✅ 达标 | 删重 fp_diff `unexpected=[]`、建索引 fp_diff `changed_tables=[]`（纯 DDL 零行变更、正确且预期）、schema_diff `added=[ux_…]` |

**五项复核点全部达标**。**无红线触碰、无 FAIL 级缺陷**。
**复核放行 ≠ 守门人 admitted 裁定**；不判 gate/admission/OOS/registry/资产。

---

## 一、R-1 删重验证（4 项独立复算）✅

**方法**：只读直查生产库 `factor_validation_results`（mode=ro + PRAGMA query_only=1）。

| 验收项 | 期望 | 独立复算 | 判定 |
|---|---|---|---|
| fv 总行 | 1344 | **1344** | ✅ |
| id1339/1341 现存 | 0（已删） | **0** | ✅ |
| id1338/1340（真重复保留方） | 2（在） | **2** | ✅ |
| MIN(ts) | 2026-11-02T11:17:09.376017 未变 | **逐位吻合** | ✅（AR-064） |
| 同键重复组（window_end 非空） | 归零 | **0 组** | ✅ |

**裁定**：删重精确——仅 id1339/1341 被删、保留方完好、MIN(ts) 未变、同键重复组归零 ✅。

---

## 二、R-2 建唯一索引验证（3 项独立复算）✅

**方法**：只读直查 `sqlite_master` 与 `PRAGMA index_info`。

| 验收项 | 期望 | 独立复算 | 判定 |
|---|---|---|---|
| 索引名在位 | `ux_fv_factor_hp_source_decision_date` | **在位** | ✅ |
| 索引类型 | UNIQUE | **UNIQUE** | ✅ |
| 列序 | `[factor, holding_period, source, decision_date]` | **完全一致** | ✅ |
| WHERE 部分索引 | `window_end IS NOT NULL` | **完全一致** | ✅ |

索引 SQL（生产库实测）：
```sql
CREATE UNIQUE INDEX ux_fv_factor_hp_source_decision_date
ON factor_validation_results(factor, holding_period, source, decision_date)
WHERE window_end IS NOT NULL
```

**裁定**：索引与 AR-068 §Q1 裁定逐字吻合 ✅。

---

## 三、UNIQUE 写拒绝验证（内存库复刻）✅

**方法**：UNIQUE 写拒绝行为无法在只读生产库验证，故用**内存库**复刻生产 `sqlite_master` 中的 fv 建表 SQL 与索引 SQL，灌入生产真实键值做写入测试——**零写生产库**。

### 测试 A：同键滚动行二次 INSERT 应被拒

- 灌入 id1338 真实键值（factor=alpha101_040、hp=h20、source=rolling_icir、decision_date=09-30、window_end=09-29）
- **第一次 INSERT**：OK
- **第二次 INSERT（完全相同行，复刻 DE-159 同刻插入场景）**：被拒
  - `IntegrityError: UNIQUE constraint failed: factor_validation_results.factor, factor_validation_results.holding_period`
  - **`UNIQUE` 关键字命中** ✅

### 测试 B：静态 NULL dd 行不受约束

- 灌入 id1335 真实键值（factor=gtja191_171、hp=h5、source=post_close、decision_date=NULL、window_end=10-14）
- **INSERT**：成功
- **NULL decision_date 不进索引键、不受唯一约束** ✅

**方法说明（首次测试误判纠正）**：首次测试用 `SELECT *` 全列插入因列数不匹配 `IndexError`，改用显式列名列表后正确触发 UNIQUE 约束。**教训**：内存库复刻须确保 SELECT 列名与 INSERT 列名显式对齐，不可依赖位置隐式匹配。

---

## 四、AR-063 判据（两段）

### 删重段（114941 三件套）

| 项 | 结果 |
|---|---|
| changed_tables | `[factor_validation_results]`（仅目标表） |
| unexpected | `[]` |
| target_changed | `[factor_validation_results]` |

### 建索引段（122241 三件套）

| 项 | 结果 |
|---|---|
| changed_tables | `[]`（纯 DDL、零行数据变更） |
| unexpected | `[]` |
| schema_diff added_indexes | `[ux_fv_factor_hp_source_decision_date]` |

**AR-063 判据说明**：建索引是**纯 DDL**——索引对象新增、但**没有任何表行数据变化**，按"逐表数据 md5"口径 `fp_before == fp_after`、`changed_tables=[]` 是**正确且预期**的（非"漏检"）。索引对象由 `schema_diff` 单列取证。**unexpected=[] 硬门满足** ✅。

---

## 五、PM-551/PM-556 结论交叉印证

- **PM-551**：裁定 R-2 归 DE-160 会话接续执行（本单已完成）
- **PM-556**：独立核 R-2 索引在位、UNIQUE 写拒绝内存库复刻、静态 NULL dd 不受约束
- **本复核独立确认**：PM-551/PM-556 结论与独立复算一致 ✅

---

## 六、三档总评

| 档位 | 判定 | 理由 |
|---|---|---|
| **PASS** | ✅ | R-1 删重 4 项 + R-2 建索引 3 项 + UNIQUE 写拒绝 2 项 + AR-063 判据两段全部达标 |
| CAVEAT | — | 无 |
| FAIL | — | 无 |

**最终定级：PASS**

---

## 七、边界遵守

- ✅ 全程只读（mode=ro + query_only=1），零写生产库
- ✅ UNIQUE 写拒绝行为用内存库复刻验证（零写生产库）
- ✅ 不删行、不改 is_latest、不代架构裁定 DS-AR-064
- ✅ 不跑 OOS 判定、不消耗 OOS 一次性判定权
- ✅ 不判 gate/admission/OOS/registry/资产
- ✅ 不起子代理、不装包、不常驻
- ✅ 首屏真独立署名、mtime 晚于派单/交付件、证据可复跑

---

## 八、后续跟进项（不阻断结案）

1. **B1 滚动管道恢复生产消费**：DEV-017（QA-108 已 PASS）+ DS-DE-160（本单 PASS）+ 守门人会签后生效。
2. **B3 历史回放**：199 期 × 3 因子 = 597 行演练数据未落库，归 AR-065 条件⑥待用户拍板。
3. **AR-051 调度实装**：定时触发，建议随管道定稿一并实装。

---

**复核人**：测试/质量（真独立会话）
**台账登记**：本回合追加至 `虚拟团队/05-台账.md` QA 段（取实际最大 QA 号 +1，只增不复用；当前正文最大 QA-110，本单取 QA-111）。
**证据完整性**：所有命令可在相同环境（`C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`、只读生产库）完整复跑。

（完）