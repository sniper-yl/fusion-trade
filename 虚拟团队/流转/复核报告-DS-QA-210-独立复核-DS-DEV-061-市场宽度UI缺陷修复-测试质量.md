# 复核报告 DS-QA-210 · DS-DEV-061 市场宽度面板 UI 缺陷修复（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DEV-061（索引 #563）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DEV-061.md` ｜ 本报告 mtime：2026-12-06T00:46
复核依据：`粗评-DS-DEV-061-市场宽度UI缺陷修复-PM.md`（PM-1033）+ `交付-DS-DEV-061-市场宽度UI缺陷修复-开发.md`（DEV-056）+ `派单-DS-DEV-061-市场宽度UI缺陷修复-开发.md`

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（UI 缺陷修复，无功能测试用例） |
| 全量测试 | build 复跑 **FAIL（exit=2，3 TS 错误）**——系 DS-DEV-062 工作区污染，非 061 引入 |
| 功能缺陷 | 061 三病灶代码层零缺陷 |

---

## 二、复核范围逐条

### 1 · 病灶① 占位黑话

`grep -rn '占位未实现\|pending（' web/src/` = **0** ✅（独立重跑，与交付件一致）

### 2 · 病灶② 悬空破折号

- `DashboardView.tsx` StaleValue 组件：`staleSince` null 时渲染「停更中」（非「未更新至 —」悬空）✅
- `TopBar.tsx` L194-196：`staleFlag && freshness?.derivedLimitThrough` 守卫——derivedLimitThrough null 时「未更新至」整行隐藏 ✅
- TopBar L193 `derivedLimitThrough ?? '—'` 保留系实际日期值 null 占位（PM 粗评已判语义合理，不属悬空缺陷）✅

### 3 · 病灶③ 三列基线对齐

StaleValue null 分支固定 `minHeight: 44`（= 单值列两行基线）✅（代码在位；Playwright 截图核验留 PM/结案批）

### 4 · build 复跑（QA 实测）——FAIL 系工作区污染

`npm run build` → **exit=2，3 TS 错误**：
```
src/api.ts(131,34): error TS2554: Expected 1 arguments, but got 2.
src/components/DashboardView.tsx(170,16): error TS2552: Cannot find name 'Select'.
src/components/DashboardView.tsx(183,13): error TS2322: klineData indexKline 缺 volume
```
**定性**：TS 错误全部落在 **DS-DEV-062 工作区未提交改动**（api.ts 新增 `marketIndexKline` + DashboardView L170/L183 indexKline 用法），**不在 061 diff hunks 内**（061 diff 仅 6 hunks：L31-46 StaleValue / L66-83 / L83-95 / L112 / L162-190 / L338-346）。061 代码改动本身**不引入 TS 错误**——build FAIL 系 062 未 commit 工作区污染（api.ts + DashboardView L170/L183），需 PM/用户清理 062 工作区或结案批隔离后复跑。

### 5 · 白名单零越权

061 `web/src/` tracked 修改 = DashboardView.tsx + TopBar.tsx（2 文件，` M` 状态）✅
`web/src/` 白名单外 tracked 修改 = api.ts + TradingChart.tsx——**系 DS-DEV-062 未提交改动，非 061**✅（但工作区跨任务污染需 PM 定性）

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 纯前端展示层文案/渲染守卫；生产库零连接 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | N/A | 系统线开发单 |
| R4（指标单管线） | ✅ 通过 | 未动 indicators/；文案沿 X-3 停更口径 |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ⚠️ CAVEAT | 061 两文件 ` M` 未 commit（结案批提交，PM-1033 已注）；**但工作区另有 062 污染文件致 build FAIL** |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DEV-061，编号正确 |

**红线触碰：0 条**（R7 见 CAVEAT）

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | React 18 + antd v5，无技术栈变更 |
| C2（存储口径统一） | ✅ 符合 | 未涉及存储层 |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | ✅ 符合 | 前端展示层 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | 代码注释标 `[DS-DEV-061]` |
| C8（规范外依赖） | ✅ 符合 | 无新依赖 |

**约束违反：0 条**

---

## 四、QA 自行取证

`data/dsqa210/evidence_061.json`（不入 git）：
- 病灶① grep=0 / 病灶② StaleValue/TopBar 守卫在位 / 病灶③ minHeight:44 / build exit=2 + 3 TS 错误 / 白名单外 2 文件（api.ts/TradingChart.tsx = 062 污染）/ 061 diff 6 hunks

---

## 五、结论

**PASS_WITH_CAVEAT（061 三病灶代码层全过 · build FAIL 系 DS-DEV-062 工作区污染非 061 引入）**

- 病灶①：grep=0 ✅
- 病灶②：StaleValue null→「停更中」+ TopBar 守卫 ✅
- 病灶③：minHeight:44 三列基线 ✅
- 红线 0 触碰，约束 0 违反

**CAVEAT（2 条，需 PM 定性）**：
- **C1（build FAIL 系跨任务污染）**：`npm run build` exit=2，3 TS 错误全部落在 DS-DEV-062 未提交改动（api.ts marketIndexKline + DashboardView L170/L183 indexKline），不在 061 diff hunks 内。061 代码改动本身不引入 TS 错误。**建议**：PM/用户清理 062 工作区（stash 或隔离）后复跑 build 确认 061 绿，或结案批提交时隔离 062 文件。
- **C2（白名单外 2 文件系 062 污染）**：`api.ts` + `TradingChart.tsx` tracked 改动属 DS-DEV-062 未提交，非 061（061 仅 DashboardView.tsx + TopBar.tsx）。结案批提交 061 时须隔离 062 文件防夹带。

---

*测试/质量（独立会话） · 2026-12-06 · QA-210 · DS-QA-210 · DS-DEV-061 · **PASS_WITH_CAVEAT · 红线 0 · CAVEAT 2（build 污染 + 白名单外 062 文件）**
