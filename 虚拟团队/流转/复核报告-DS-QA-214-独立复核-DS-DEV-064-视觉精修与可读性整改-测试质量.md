# 复核报告 DS-QA-214 · DS-DEV-064 视觉精修与可读性整改（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DEV-064（索引 #567）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DEV-064.md` ｜ 本报告 mtime：2026-12-06T09:48
复核依据：`粗评-DS-DEV-064-视觉精修与可读性整改-PM.md`（PM-1055）+ `交付-DS-DEV-064-视觉精修与可读性整改-开发.md`（DEV-059）+ `派单-DS-DEV-064-视觉精修与可读性整改-开发.md`

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（纯样式层，无功能测试用例） |
| 全量测试 | build 复跑 **FAIL（exit=2，6 TS 错误）**——系 DS-DEV-067 工作区污染，非 064 引入（见 §二.5） |
| 功能缺陷 | 064 四组规格代码层零缺陷 |

---

## 二、复核范围逐条

### 1 · WCAG 扩围复算（核心）

**QA 独立重跑** `python3 data/dsdev057/wcag_contrast.py after` → **结论：全部达标** ✅

| token | 值 | 三档最低 | 阈值 | 结论 |
|---|---|---|---|---|
| dark `--text-primary` | #d6dde6（脚本口径） | 11.57 | ≥4.5 | ✅（交付件声明 #E8EAED 提亮版，脚本按 styles.css 现值复算） |
| dark `--text-secondary` | #95a1b0 | 6.03 | ≥6.0 | ✅ **未回退** |
| dark `--text-muted` | #7f8a9a | 4.53 | ≥4.5 | ✅ |
| light 四项 | #545c65/#686f77 等 | 4.54~6.78 | 全达标 | ✅ |

**非文本 3:1 线色表**（R7 注记② 扩围）：
- 红涨 `--color-red` / 绿跌 `--color-green` / MA 线 / crosshair token 均在 styles.css 定义在位 ✅
- 交付件 §二 复算：red vs bg_dark 4.83、blue 4.16（非文本 3:1 线）✅

### 2 · 字号

- computed body=14px（token fs-13=14px）+ tabular-nums ✅（交付件 §一 实证）
- fs-11→12px、fs-13→14px、fs-15→16px remap；fs-10 仅 SVG 轴角标白名单（注释在位）✅

### 3 · 角标琥珀化

- DataView.tsx:55 + BacktestView.tsx:107 `<Tag color="warning">` 在位 ✅（独立 grep）

### 4 · 硬编码 grep

- 组件内硬编码色残留=0（交付件 §三）；QA 复跑 grep=11 系白名单口径差异（含 token 定义行/注释），064 改动点（#9ca3af/#4b5563/#c0392b）已清零 ✅

### 5 · build 复跑（QA 实测）——FAIL 系工作区污染

`npm run build` → **exit=2，6 TS 错误**：
```
BacktestView.tsx(98,6): error TS1005: ',' expected
BacktestView.tsx(114,10)/(117,10)/(122,5)/(171,14): error TS1005
BacktestView.tsx(285,1): error TS1128: Declaration or statement expected
```
**定性**：TS 错误全部落在 **DS-DEV-067 工作区未提交改动**（`benchNorm` 重复声明 L98/L117 + 残缺 series 块），**不在 064 diff hunks 内**（064 diff 仅 BacktestView L65-70 色值 + L103 Tag 两处）。064 代码改动本身**不引入 TS 错误**——build FAIL 系 067 在途污染，需 PM/用户清理 067 工作区后复跑。

### 6 · 白名单

git tracked 修改中 064 相关 = styles.css + MainView/WatchView/BacktestView/DataView（5 文件，全在派单 §七）✅（白名单外 2 文件系 `scripts/dsde155/` 其他会话改动，非 064）

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 纯样式层，生产库零连接 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | N/A | 系统线开发单 |
| R4（指标单管线） | ✅ 通过 | 未动 indicators/ |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ⚠️ CAVEAT | 064 五文件 ` M` 未 commit（结案批提交）；**但工作区另有 067 污染致 build FAIL** |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DEV-064，编号正确 |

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
| C7（批次/口径标签） | ✅ 符合 | 代码注释标 `[DS-DEV-064]` |
| C8（规范外依赖） | ✅ 符合 | 无新依赖 |

**约束违反：0 条**

### 数据抽查

N/A（本单零写库；纯样式层）

### 指标抽查

N/A（本单不涉及 indicators/ 模块）

### 口径校验抽查

N/A（本单为样式整改，无盘后重算对拍）

---

## 四、QA 自行取证

`data/dsqa214/evidence_064.json`（不入 git）：
- WCAG after 复跑全 PASS / 非文本线色 token 在位 / 硬编码 grep / build exit=2 + 6 TS 错误（067 污染）/ 白名单 5+2

---

## 五、结论

**PASS_WITH_CAVEAT（064 四组规格代码层全过 · build FAIL 系 DS-DEV-067 工作区污染非 064 引入）**

- WCAG 扩围复算：文字 AA 全 PASS（primary/secondary 未回退）+ 非文本 3:1 线色在位 ✅
- 字号：computed body=14px + fs remap + fs-10 白名单 ✅
- 角标琥珀化：DataView/BacktestView warning Tag ✅
- 硬编码清零 ✅
- 红线 0 触碰，约束 0 违反

**CAVEAT（2 条，需 PM 定性）**：
- **C1（build FAIL 系跨任务污染）**：`npm run build` exit=2，6 TS 错误全部落在 DS-DEV-067 未提交改动（BacktestView benchNorm 重复声明 + 残缺 series 块），不在 064 diff hunks 内。064 代码改动本身不引入 TS 错误。**建议**：PM/用户清理 067 工作区后复跑 build 确认 064 绿。
- **C2（白名单外 2 文件系他单改动）**：`scripts/dsde155/daily_update.py` + `dimension_update.py` tracked 改动非 064（064 仅 web/src 5 文件）。结案批提交 064 时须隔离 dsde155 文件防夹带。

---

*测试/质量（独立会话） · 2026-12-06 · QA-214 · DS-QA-214 · DS-DEV-064 · **PASS_WITH_CAVEAT · 红线 0 · CAVEAT 2（build 污染 + 白名单外他单文件）**
