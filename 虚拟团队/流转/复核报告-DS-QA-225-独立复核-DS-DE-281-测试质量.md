# 复核报告 DS-QA-225 · DS-DE-281 监控 min_bar 指向修正（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DE-281（索引 #578，台账 DE-291）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DE-281.md` ｜ 本报告 mtime：2026-12-06T19:40
复核依据：`交付-DS-DE-281-监控min_bar指向修正-数据工程.md`（DE-291）+ 粗评（PM-1083）+ 派单

**性质**：R11 独立复核；本报告独立重跑、只读核验、不采信交付自述。

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（配置指向修正单，无功能测试用例） |
| 全量测试 | 独立 curl 实测 + git diff 逐行核验全过 ✅ |
| 功能缺陷 | 无 |

---

## 二、复核范围逐条（QA 独立实测）

### 1 · mn 指向变更 diff（唯一变更）

`git diff web/server.py` QA 实测：`_FRESHNESS_DBS` mn 行**唯一变更**——
```
-    ("mn", "data/store_str_minute_history.db", "min_bar", "trade_date"),
+    ("mn", "data/store_sys_realtime.db", "min_bar", "trade_date"),
```
判定逻辑（latest 过滤非交易日 / lag 按交易日 / is_stale 阈值）、rt/bm 源、其他行**零改动** ✅

> 另注：diff 中含 DS-DEV-071 finance 端点（在途开发改动，**非本单**）——QA 已甄别排除，不计入 281 改动面。

### 2 · min_bar 行实测（/api/data/assets）

QA curl `http://127.0.0.1:8788/api/data/assets`（部署惯例实例，交付 §五.2 端口披露在位）实测：

| 项 | QA 实测 | 交付声明 | 结论 |
|---|---|---|---|
| latest | **2026-12-04** | 12-04 | ✅ |
| lag | **0** | 0 | ✅ |
| is_stale | **false** | false | ✅ |

（改前 11-09/19/stale 对照：8000 端口旧实例仍显旧值，交付 §五.2 披露端口不一致预存在——8788 为验证对象）✅

### 3 · 其他源零回归

QA 实测 8788 `/api/data/assets` 全 13 行：stock_daily / index_benchmark / stock_lianban / stock_limit_up / stock_zhaaban / realtime_daily_snapshot 等**均 latest=12-04/lag=0/is_stale=false**，与改前一致，**零回归** ✅
`/api/data/freshness` 四表（stock_daily/lianban/limit_up/zhaaban）均 12-04/0 ✅

### 4 · 验收方法口径（freshness vs assets）

交付 §五.1 如实披露：派单 §三-A② 指 `/api/data/freshness`，但该接口 `wanted` 四表过滤**不含 min_bar**；min_bar 属 `_FRESHNESS_DBS` 外部行，由 `/api/data/assets`（13 表全量）暴露，两者共用同一 `_freshness_payload()`（同口径）。**QA 复验口径误解处理正确**——以 `/api/data/assets` 验证成立 ✅

### 5 · 87G 归档库未读写

QA 只读 URI（`mode=ro&immutable=1`）查 87G min_bar MAX=**2026-11-09**（冻结值未变）；本单零写库、未对该库做任何写操作 ✅

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 零写库；仅配置指向变更 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | ✅ 通过 | 未重跑 gate/未消耗 OOS |
| R4（指标单管线） | ✅ 通过 | 未动 indicators/ |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ✅ 通过 | 改动在工作区（结案批提交） |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DE-281，编号正确 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | FastAPI 配置行变更，无技术栈变更 |
| C2（存储口径统一） | ✅ 符合 | 仍 SQLite 单库 |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | N/A | 后台监控层 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | 注释标 `[DS-DE-281]`；口径披露诚实 |
| C8（规范外依赖） | ✅ 符合 | 无新依赖 |

**约束违反：0 条**

### 数据抽查 / 指标抽查 / 口径校验抽查

- 数据抽查：13 行新鲜度全量 curl 实测，min_bar 修复 + 其余 12 行零回归 ✅
- 指标抽查：N/A（不涉 indicators/）
- 口径校验抽查：验收方法口径误解披露处理正确（assets vs freshness）✅

---

## 四、QA 自行取证

`data/dsqa225/evidence_281.json`（951 B，不入 git）：
- mn_diff_unique / min_bar_8788（12-04/0/false）/ other_sources（6 源零回归）/ 87g_untouched（MAX=11-09）/ freshness_endpoint / port_disclosure / in_progress_071 甄别

---

## 五、结论

**放行（PASS）**

五项复核范围全部独立实测通过：
1. mn 指向变更 diff **唯一**（判定逻辑/rt/bm 源零改动）✅
2. min_bar 行 latest=**12-04**/lag=**0**/is_stale=**false**（8788 实测）✅
3. 其他源零回归（13 行全量前后一致）✅
4. 验收方法口径误解处理正确（assets 替代 freshness，如实披露）✅
5. 87G 归档库未读写（只读 URI 查 MAX 一次合规）✅

- **红线 0 触碰，约束 0 违反**

**CAVEAT（0 条，阻断性）**：无

**登记项（2 条，非阻断）**：
- 端口部署不一致（8788 惯例 vs 8000 systemd 单元，预存在非本单引入）——交付 §五.2 如实登记，QA 复验确认
- 派单验收方法措辞（freshness 不含 min_bar）建议 PM 后续校准——交付 §五.1 已披露

---

*测试/质量（独立会话） · 2026-12-06 · QA-225 · DS-QA-225 · DS-DE-281 · **PASS · 红线 0 · 约束 0 · CAVEAT 0***
