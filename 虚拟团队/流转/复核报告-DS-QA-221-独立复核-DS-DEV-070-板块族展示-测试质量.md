# 复核报告 DS-QA-221 · DS-DEV-070 板块族展示（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DEV-070（索引 #574）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DEV-070.md` ｜ 本报告 mtime：2026-12-06T14:05
复核依据：`粗评-DS-DEV-070-板块族展示-PM.md`（PM-1067）+ `交付-DS-DEV-070-板块族展示-开发.md`（DEV-065）+ 派单文件

> 编号说明：交付件自述预取 222 为笔误，R11 todo 权威指定 **DS-QA-221**（QA 段水位 220），按 todo 取号。

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（展示层功能，无 web 单测设施） |
| 全量测试 | build 复跑 **EXIT=0 / 0 TS 错误**（QA 实测）✅ |
| 功能缺陷 | 无 |

---

## 二、复核范围逐条

### 1 · 个股板块标签 DB↔API 对照（sh.600512，随机反查有映射股）

| 项 | DB（只读反查） | API（/api/sector mode=stock） | 一致 |
|---|---|---|---|
| 行业路径 | 建筑地产/建筑 · 建筑装饰/基础建设/基建市政工程 · tdx_local · 2026-11-11 | tdx_l1/l2 + sw_l1/l2/l3 + source_tag + snapshot_date 全等 | ✅ |
| 概念 | 21 行 / distinct block_code=21 | concepts=21，block_code 集合**完全一致** | ✅ |

（20 vs 21 差系 name set 去重的 1 个重名/空名，非缺陷；block_code 层 21=21 全等）

### 2 · 板块指数列表（zs_index 604 行）+ as_of

| 项 | DB | API | 结论 |
|---|---|---|---|
| total | `COUNT(880xxx)` = 604 | total=604 | ✅ |
| as_of | MAX(snapshot_date)=2026-12-02 | as_of=2026-12-02 | ✅ 如实标注禁冒充 |
| 分页 | — | limit=5 → 5 条；首条 880081/轮动趋势/source=tdx_local/快照 12-02 | ✅ |

### 3 · 无映射股空态（R1）+ vendor 多源

- 随机取无概念股 sh.600606 → API concepts=**0**、industry **null**，HTTP 200 不 500 ✅
- UI 空态 grep：`无概念映射|如实空态` → StockDetailDrawer 3 + SectorIndexList 1 = 4 处在位 ✅
- vendor/source_tag 多源标注：概念 Tag hover code/vendor/source + 行业 source_tag 实测在位（tdx_local）✅

### 4 · 禁板块轮动/推断文案（R3）

`grep '轮动预测|资金流向解读|看好|建议关注|推荐买入'` = **2 命中，均系免责声明句本身**（SectorIndexList:81 + StockDetailDrawer:324「不含轮动预测或资金流向解读」）——**无真实推断文案** ✅

### 5 · build 复跑 + 白名单

- `npm run build` → **EXIT=0 / 0 TS 错误** ✅
- 070 白名单：`web/server.py` + `web/src/api.ts` + `StockDetailDrawer.tsx` + 新增 `SectorIndexList.tsx`（untracked 待结案批）✅
- 板块 4 表零触碰、生产库零写 ✅（白名单外 DashboardView/台账系 068 挂载与 PM 共享件，非 070）

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 只读端点；「快照点位」无数据源如实不展示禁编造（§六登记）；空态如实 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | N/A | 系统线开发单 |
| R4（指标单管线） | ✅ 通过 | 未动 indicators/；板块为事实归属 JOIN |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ✅ 通过 | 4 文件在工作区（结案批提交） |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DEV-070，编号正确 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | FastAPI + React 18 + antd，无变更 |
| C2（存储口径统一） | ✅ 符合 | 只读 URI（prod_ro） |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | ✅ 符合 | 前端展示层 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | 注释标 `[DS-DEV-070]`；source/snapshot 如实 |
| C8（规范外依赖） | ✅ 符合 | 无新依赖 |

**约束违反：0 条**

### 数据抽查 / 指标抽查 / 口径校验抽查

- 数据抽查：行业 7 字段 + 概念 21 block_code DB↔API 全等，index total/as_of 全等，无填充/插值 ✅
- 指标抽查：N/A（不涉 indicators/）
- 口径校验抽查：N/A（事实归属直读，无盘后重算对拍）

---

## 四、QA 自行取证

`data/dsqa221/evidence_070.json`（1,577 B，不入 git）：
- sh.600512 行业+概念对照 / index total=604+as_of=12-02 / 无映射股空态 / 禁推断文案 2 命中全系免责句 / build exit=0 / 白名单 4 文件

---

## 五、结论

**放行（PASS）**

- 个股板块标签：行业 7 字段 + 概念 21 block_code **DB↔API 全等** ✅
- 板块指数列表：total 604 / as_of=12-02 如实标注 / 分页可用 ✅
- 无映射股空态如实（R1）+ vendor 多源标注 ✅
- 禁板块轮动/推断文案：2 命中全系免责句，无真实推断（R3）✅
- build EXIT=0 / 0 TS 错误 ✅；白名单 4 文件合规 ✅
- **红线 0 触碰，约束 0 违反**

**CAVEAT（0 条，阻断性）**：无

**登记项（与粗评一致，非阻断）**：「快照点位」无数据源（zs_index 仅 4 列无点位/close）——按 R1 禁造数如实不展示，点位字段入库后另立数据单（交付 §六.1）。

---

*测试/质量（独立会话） · 2026-12-06 · QA-221 · DS-QA-221 · DS-DEV-070 · **PASS · 红线 0 · 约束 0 · CAVEAT 0（1 登记项非阻断）***
