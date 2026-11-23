# 复核报告 · DS-QA-030 · 独立复核 DS-DEV-010（UI 落地开发：标的全景页 + 候选清单合规改造）（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）
> **复核单**：`流转/复核单-DS-QA-030-独立复核-DS-DEV-010-UI落地开发-测试质量.md`（mtime 14:12:18）
> **复核对象**：`交付-DS-DEV-010-UI落地开发-开发.md`（mtime 14:04:59）+ 改动文件：`web/src/App.tsx`、`web/demo/DS-AR-021-Demo.html`、`web/src/copy.ts`、`web/package.json`、`FusionTrader_UI_Demo.html`、`web/server.py`、`web/dist/`
> **取证隔离**：`data/slqa030/`（`qa_verify.py` + `qa_evidence.json`，全程只读）
> **结论定级**：**PASS_WITH_CAVEAT**（主体通过，附一条核心留白 A-1 需后续端点单）

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单 13:29 < 交付 14:04 < 复核单 14:12 < 本报告（当前） | ✅ |
| 2 | 首屏产出会话 | 本报告首屏署名「测试/质量（真独立会话）」 | ✅ |
| 3 | 证据可复跑 | `data/slqa030/qa_verify.py` 一键重跑，输出 `qa_evidence.json`；构建已验证 `npm run build` 12.53s 通过 | ✅ |

**独立重跑命令清单**：
```bash
cd "D:/文档/WorkBuddy/FusionTrader"
# 1. 统计/合规重跑
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/slqa030/qa_verify.py
# 2. 构建复跑
cd web && npm run build
```

---

## 一、人话版结论（先看这段）

**UI 落地主体已达标：全景页五块齐、候选清单去 score、前台无 IC/门槛泄漏、ECharts 维持、人工闸门四步保留、只读契约守住、构建通过、零越权。**

**但有一处核心留白（附注 A-1）必须登记**：生产 `PanoramaView` 目前用 mock 数据、`server.py` 无全景页专用端点、`/api/watch` 已可用却未接入。这意味着"能看真实数据的界面"目标**尚未完全达成**（只有界面骨架、无真实数据流），但交付方已如实登记为"界面先落地、数据后接入"的诚实留白，不构成 FAIL。判定为 **可接受为分阶段交付**，需后续单补齐数据端点（K 线走 `/api/watch`、事件族/条件命中待 gate1 后）。给 **PASS_WITH_CAVEAT**。

---

## 二、验收口径 9 条（A-通）逐项重核

| # | 验收口径 | 独立实测 | 定级 |
|---|---|---|---|
| ① | 唯一基线 = `web/demo/DS-AR-021-Demo.html`，根目录原型已标"已废弃" | 根目录 `FusionTrader_UI_Demo.html` 顶部 `.deprecated-banner` 3/4 处命中，声明唯一基线 | ✅ PASS |
| ② | 全景页一屏五块齐备，纯展示拼接 | demo 第七页签含：行情分时、因子+验证状态、事件族、入选依据、执行入口（四步），全在库内字段展示拼接 | ✅ PASS |
| ③ | 候选清单无 score/rank/方向性打分，入选依据为条件命中事实 | **demo 唯一 score 在注释中描述去除动作**（非活跃）；生产 `App.tsx`/`copy.ts` 无 score/rank 输出；残留 3 处否定式合规声明（"不输出综合评分"） | ✅ PASS |
| ④ | 全景页因子只给原始值 + 验证状态，无 IC/门槛/通过率 | 全景页 `p.factors` 仅 `{name,value,state}`（反转 -0.124 等 + 待验证/暂不可用标签），IC/门槛/通过率收后台专业视图 | ✅ PASS |
| ⑤ | 图表库维持 ECharts，无 ag-grid/lightweight-charts | `package.json` 仅 `echarts ^5.5.1`，grep 0 命中 | ✅ PASS |
| ⑥ | 人工闸门四步状态条保持，未加权限分级 | 全景页执行入口四步（信号触发→计划生成→手动下单→成交回填），无 Ask/Auto/Full | ✅ PASS |
| ⑦ | 每项方案标注【照搬/适配/保持/不采纳】+ 业界来源 | 交付 §四 全表 11 项逐项标注，业界来源齐全，零"业界有成熟范式却自创" | ✅ PASS |
| ⑧ | 真实数据接入符合 `mode=ro`，禁用字段未上界面 | `server.py` 未改、`mode=ro+query_only` 守住，生产库 mtime 12:13:05 未变，pending/declared 数据未纳入全景页 | ✅ PASS |
| ⑨ | 无运维噪音/IC/gate 通过率上前台（最多一行 caption） | 全站无数据源通断/接口降级/运维告警；IC/门槛/通过率仅后台专业视图+演示标记；状态栏仅"资金流为估算值"一行 | ✅ PASS |

---

## 三、核心关注点裁定

### A-1（核心）：PanoramaView mock + 无全景端点 + /api/watch 未接 → **PASS_WITH_CAVEAT（附注 A-1）**

**实测证据链**：
- `App.tsx` L705 `const mock: PanoramaData` 含 2000+ 字符模拟数据（K 线、分时、因子、事件、入选依据、执行计划）
- `server.py` **无** `/api/panorama` 或全景相关端点（grep `panorama` 0 命中）
- `/api/watch` **已实现且可用**（L254-270，返回 `apply_hfq` 单点复权收盘价、`UNVERIFIED` 状态），但全景页未接入
- demo 31 处"演示数据"标记保留，交付 §八 如实登记"界面先落地、数据后接入"为诚实留白

**独立判定**：
1. **全景页是否符合派单 §一"能看真实数据的界面"目标？** → **否**。只有界面骨架与联动，数据全为 mock，真实数据流（K 线/事件/条件命中）未接入。
2. **K 线 `/api/watch` 已可用为何未接？** → 交付方留白：事件族/条件命中需选股结果快照支撑，属 gate1 放行后口径，本单不预设。K 线端点虽可用但未并入全景页聚合端点设计。
3. **该留白是 incomplete 需返工，还是可接受为分阶段交付？** → **可接受为分阶段交付**。理由：① 界面骨架、五块聚合、候选清单合规、联动、闸门、只读契约、构建、零越权——主体验收 9 条全过；② 留白已如实登记、非隐瞒；③ `/api/watch` 现成可用，后续单补全景页聚合端点即可（不涉及架构变更）。**不构成 FAIL，给 PASS_WITH_CAVEAT 附注 A-1：需后续单补齐 `server.py` 全景页数据端点。**

### A-2（前台噪音边界·B63-01）：前台无 IC/门槛/通过率泄漏 → **PASS**

**实测证据**：
- `App.tsx` 前台代码（除"策略验证"后台视图外）grep `\bIC\b|门槛|通过率|icir|ic_ir` **0 命中**
- 仅 L519-520 后台专业视图 `策略验证（后台）` 含 IC/t/ICIR 显示，且标"演示数据"、带"结论只依据这一行"注释，隔离在后台页签
- demo 后台专业视图同样标"演示数据"

**结论**：前台候选清单 + 全景页**完全无研究结论泄漏**，符合用户 B63-01"IC 值/门槛判定/通过率不上页面"要求。"后台专业视图 + 演示标记"边界恰当，无需收紧。

### A-3（构建复跑）：`npm run build` 独立跑通 → **PASS**

- `tsc --noEmit` + `vite build` **12.53s 通过**
- 产物：`index.html` 0.41kB、`index-*.js` 2.01MB（gzip 651kB）、`index-*.css` 3.19kB
- 仅 chunk 大小警告（非错误），工程已落地、可部署

---

## 四、三档标注（B）+ 零越权（C）重核

| 项 | 独立实测 | 定级 |
|---|---|---|
| B 三档标注 | 11 项全标注【照搬/适配/保持/不采纳】+ 业界来源；零自创（唯一适配项源于规范 §五2 硬约束） | ✅ PASS |
| C 零越权 | 未写库、未改 registry、未升 admission、未解锁 DA-SYS-05、未判 gate、未触 OOS、未改 `src/factors/`、未代写复核报告、未改索引主表 | ✅ PASS |

---

## 五、边界声明（红线）

- 本复核**只判工程交付质量**：**不判 gate、不升 admission、不解锁 DA-SYS-05、不触 OOS**。
- 未改任何源码/交付件/台账/索引主表；未起子代理；全程只读。
- DA-SYS-05 仍 lock、gate1 仍 0/23，复核放行不改变任何 pending 状态。
- 报告首屏署名测试/质量真独立会话，mtime 晚于复核单，证据可复跑（`data/slqa030/qa_verify.py` + `npm run build`）。

---

## 六、依据

`派单-DS-DEV-010`（#260）；`交付-DS-DEV-010`（14:04:59）；`粗评-DS-DEV-010-PM`；`复核单-DS-QA-030`（14:12:18）；`web/src/App.tsx`、`web/demo/DS-AR-021-Demo.html`、`web/server.py`、`web/package.json`、`web/dist/` 实测；`docs/ui_data_access.md`；产品规范 V2.1 §五2；用户长期 B62-02/B63-01；R1/R5/R7/R11。

---

*测试/质量独立复核 · 2026-11-19 · DS-QA-030 · 结论 PASS_WITH_CAVEAT（附注 A-1：全景页 mock 留白，需后续端点单补齐真实数据流）· 9 条验收全过、A-2/A-3 无实质问题、零越权、R11 三机械校验过、证据可复跑*