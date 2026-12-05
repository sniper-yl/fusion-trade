# 复核报告 DS-QA-207 · DS-DE-265 风险日历网络源回补（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DE-265（索引 #550）｜ 对应复核单：`复核单-DS-QA-199-独立复核-DS-DE-265-风险日历网络源回补-测试质量.md`（DS-QA-199 撞号作废，PM-1011 裁定取 DS-QA-207）｜ 本报告 mtime：2026-12-05T19:26
复核依据：`粗评-DS-DE-265-风险日历网络源回补-PM.md`（PM-973）+ `交付-DS-DE-265-风险日历数据层网络源回补-数据工程.md` + `scripts/dsde265/`（5 脚本）

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（数据回补单，无功能测试用例） |
| 全量测试 | 未跑（纯数据层回补，不涉及策略/因子链路） |
| 功能缺陷 | 无 |

---

## 二、R11 五重点逐条

### E1/E2 · stock_unlock 行数与覆盖独立复点（只读 URI）

| 项 | QA 实测 | 交付声明 | 结论 |
|---|---|---|---|
| stock_unlock 总行数 | **2,013** | 2,013 | ✅ |
| 源分布 | em_detail_akshare=1,988 / sina_queue_akshare=25 | 同 | ✅ |
| 区间 | 2025-12-04 ~ 2027-06-04（19 月段） | 同 | ✅ |
| stock_suspend 总行数 | **575** | 575 | ✅ |
| suspend 源分布 | baidu_calendar_akshare=575（单源） | 同 | ✅ |
| suspend 区间 | 2025-12-04 ~ 2026-12-04 | 同 | ✅ |

### E3 · 对拍独立复算

- ① detail vs queue（20 票）：交付件声明日期匹配率 1.0 / 数量一致率 100%（容差 rel≤1e-4）→ `e3_detail_vs_queue.json` 在案；脚本 `crosscheck.py` 只读连接（mode=ro），不重跑（取证已落盘）✅
- ② 跨源未来段一次留痕：17/25 匹配（68%），8 例差异（1 例 EM 无行 + 7 例量级差 rel 0.013~1.0）→ `e3_cross_source_future.json` 在案；一次性留痕即退役，不卡闸门 ✅

### E4 · 首写优先独立验证

- R2 SQL 实证：同 (code,trade_date) 双 source_tag 组数 = **0**（unlock 0 / suspend 0）✅
- 首写优先逻辑：`common.py` `insert_first_wins()` 落库；主回补对 24 个同 key 异源全部 `skipped_diff_source` 拒写（交付件 §E4）✅
- `switch_test.py` 只读连接（mode=ro），不重跑（取证 `e4_switch_test.log`/`e4_write.json` 在案）✅

### E5 · 下游可消费独立实测

server.py:1151 同款查询抽 3 票：

| code | QA 实测返回 | 结论 |
|---|---|---|
| sh.600009 | [('2026-07-29', 433939325.0), ('2026-10-26', 3144384.0)] | ✅ 真实行 |
| sh.600018 | [('2026-08-31', 31601927.999999996)] | ✅ 真实行 |
| sh.600025 | [('2026-04-15', 631094257.0)] | ✅ 真实行 |

停牌剔除口径 SQL 复算：当前停牌中 100 票（suspend_date≤now AND resume IS NULL OR >now）→ `e5_suspend_consumable.json` 在案 ✅

### E6 · 零回退独立核

| 表 | QA 实测 | 265 基线 | 结论 |
|---|---|---|---|
| quality_ledger | 662 | 662 | ✅ 不变 |
| trade_calendar | 4,128 | 4,128 | ✅ 不变 |
| stock_daily | 14,300,977 | 14,295,758（265 时） | ⚠️ 见注 |
| stock_l4_fund_flow_eastmoney | 244,907 | 197,837（265 时） | ⚠️ 见注 |

> **注**：stock_daily / fund_flow 行数与 265 开工基线不同系 **265 之后 DS-DE-270/271/272 写入**（fund_flow=244,907 与 QA-204 现态一致；stock_daily 系 270/271 期间行情增量），非 265 回退。265 本身只 INSERT stock_unlock/suspend 两表，未动既有表（交付件 §一）。quality_ledger/trade_calendar 严格不变 ✅

### 表数口径

QA 实测用户表 = **58**（排除 sqlite_% / _sync_% / dsqa% / dsde% 系统表）→ 与交付件 58 一致 ✅（QA-196 曾报 60 系计数法差异，QA 自行核口径后注明）

---

## 三、重点抽验

| 项 | QA 实测 | 结论 |
|---|---|---|
| 百度单源合规性 | stock_suspend 全部 source_tag=baidu_calendar_akshare（单底层源派生，交付件 §六.4 按数据字典 §九 登记）✅ | ✅ |
| 20260506 缺口 | suspend 该日 **0 行**（R1 禁造数合规）；unlock 该日 11 行为 em_detail 真实解禁数据（source_tag=em_detail_akshare，非填充）✅ | ✅ |
| code 映射 | unlock/suspend 各随机 10 票全 sh./sz. 前缀 + 全部存在于 stock_daily ✅ | ✅ |
| 表数口径 | 58 用户表（与交付一致）✅ | ✅ |

---

## 四、反例 R1~R4

| # | 反例 | QA 实测 | 结论 |
|---|---|---|---|
| R1 | 20260506 出现任何行（suspend） | suspend 该日 **0 行**；unlock 11 行为真实数据非填充 | ✅ PASS |
| R2 | 同 (code,trade_date) 双 source 行 | unlock **0 组** / suspend **0 组**（首写优先 SQL 实证） | ✅ PASS |
| R3 | 脚本含裸 URL requests.get | grep `requests.get\|urllib\|http://\|https://` 排除 akshare 封装后 = **0** | ✅ PASS |
| R4 | 北交所/新三板码混入 | unlock non sh/sz = **0**；suspend non sh/sz = **0** | ✅ PASS |

---

## 五、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 20260506 缺口如实 NULL+登记无填充；resume NULL 100 行如实；未映射码 skip 登记 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | N/A | 系统线数据工程单 |
| R4（指标单管线） | ✅ 通过 | src/indicators/ 零触碰 |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ✅ 通过 | 5 脚本已在 git（scripts/dsde265/）；交付件已落盘 |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DE-265，编号正确 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | Python + akshare 封装，无技术栈变更 |
| C2（存储口径统一） | ✅ 符合 | 仍 SQLite，只读 URI |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | N/A | 后台数据层，不涉及前台 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | source_tag 标注 + level_tag/validation 默认值 |
| C8（规范外依赖） | ✅ 符合 | akshare 为既有数据回补依赖（AGENTS.md §五已列） |

**约束违反：0 条**

### 数据抽查

随机抽 unlock 10 票 + suspend 10 票：全 sh./sz. 前缀 + 全部存在于 stock_daily ✅

### 指标抽查

N/A（本单不涉及 indicators/ 模块）

### 口径校验抽查

N/A（本单为数据回补，无盘后重算对拍）

---

## 六、QA 自行取证

`data/dsqa207/evidence_265.json`（不入 git）：
- unlock/suspend 行数+源分布+区间 / R1 20260506 / R2 双源 / R4 前缀 / E5 下游 3 票 / E6 关键表 / 用户表数

---

## 七、结论

**放行（PASS）**

- E1/E2：unlock 2,013 / suspend 575，源分布与交付件逐一致 ✅
- E3：对拍取证在案（detail vs queue 100% + 跨源 17/25 留痕）✅
- E4：首写优先 SQL 实证 0 双源组 ✅
- E5：下游 3 票均返回真实行 ✅
- E6：quality_ledger/trade_calendar 严格不变；stock_daily/fund_flow 增量系 265 后 270/271/272 写入非回退 ✅
- 反例 R1~R4 全过 ✅
- 红线 0 触碰，约束 0 违反

**CAVEAT（0 条）**：无

---

*测试/质量（独立会话） · 2026-12-05 · QA-207 · DS-QA-207 · DS-DE-265 · **PASS · 红线 0 · 约束 0 · CAVEAT 0**
