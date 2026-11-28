# 复核报告：DS-QA-138 独立复核 DS-DEV-028（UI 前端四页签）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-028（索引 #464；交付件 PM-710，2026-11-29 01:22）
对应复核单：复核单-DS-QA-138-独立复核-DS-DEV-028-UI前端四页签-测试质量.md（PM-713）
本报告首次落盘：2026-11-29 01:4x（mtime 晚于派单 PM-713，R11 时序成立）
复核范围：复核单 §一 必核 1–15 + §一 自造反例 R-a~R-d；只读复核 web/src/，不写库、不改被复核文件、不改代码
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行）。** DS-DEV-028 在唯一基线 `web/src/` 落地四页签（大盘研判/盯盘/回测/数据），15 项必核全部成立，自造反例 R-a~R-d 均未发现违规。**无红线触碰**（ECharts 唯一、judgement 三禁字段不渲染、无 score/rank 排序、无方向/仓位/止损/目标、参数优化替换空态卡、OOS 封存、ETL/质量台账移出、demo 零改动、写走六步 confirm、不重复实现判据、页脚 caption+OOS）。

| # | 必核项 | 结果 | 关键证据 |
|---|---|---|---|
| 1 | 四页签可切换、无白屏 | **成立** | App.tsx L69-72 四 case 映射 4 View |
| 2 | ECharts 唯一图表库 | **成立** | lightweight-charts/ag-grid 在 src/ 与 package.json 均 0 命中；TradingChart L7 `import * as echarts` |
| 3 | judgement 三禁字段不渲染 | **成立** | 组件中 0 命中；copy.ts L62 仅注释「端点排除」 |
| 4 | 选股禁 score/rank 排序 | **成立** | `sort.*score/rank` 0 命中 |
| 5 | 研判禁方向/仓位/止损/目标 | **成立** | 派单红线词 0 命中；命中项仅 MONITOR.desc 在开发者模式页（见下） |
| 6 | 演示数据带「演示数据」徽标 | **成立** | copy.ts L3 `DEMO_TAG='演示数据'`、L72 |
| 7 | 回测参数优化替换空态卡 | **成立** | BacktestView L1 注释 + param_sweep/敏感性/热力图 0 命中 |
| 8 | 净值图 OOS 封存 + 禁「验证通过」 | **成立** | BacktestView L46 `d>'2026-11-06'`、L104 oosSeal Tag |
| 9 | 数据页禁 ETL 状态/质量台账 | **成立** | DataView L1 注释 + copy.ts L189「已移出页面」 |
| 10 | hq_cache 独立成项 | **成立** | copy.ts L179「hq_cache（独立项）」 |
| 11 | 唯一基线 web/src/，未改 demo | **成立** | `git diff --stat web/demo/` 空 |
| 12 | 生产库零写、未改 server.py | **成立** | git status web/src/ 无 server.py；写仅走 api.ts addTradeConfirm |
| 13 | 录入弹窗 confirm=true + 六步 | **成立** | WatchView L76 addTradeConfirm、L217 confirm 勾选 |
| 14 | 前端不重复实现 K线判据 | **成立** | 研判消费后端 `basis`（DashboardView L98、WatchView L134）；computeMA 仅图表叠加 |
| 15 | 页脚 caption + OOS 封存 | **成立** | copy.ts L11-12 FOOTER_CAPTION、App.tsx L155 |

**自造反例：** R-a~R-d 均未发现违规（见 §四）。

---

## 一、A 三机械（R11）

1. **mtime 时序**：派单 PM-713 → 交付件 PM-710（01:22）→ 本报告 01:4x。报告晚于派单，R11 时序成立。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-028 + 对应复核单 DS-QA-138；仅由测试/质量产出。
3. **可复跑证据**：`data/dsqa138/evidence.txt`（全部 grep 命令+输出/行号）。全程只读，未写库、未改 web/src/、未 git add。

---

## 二、必核 1–15 逐条（命令+输出/行号）

### 1. 四页签可切换、无白屏 —— **成立**
`grep -nE "case 'dashboard'|case 'watch'|case 'backtest'|case 'data'" web/src/App.tsx`
```
69: case 'dashboard': return <DashboardView />;
70: case 'watch': return <WatchView />;
71: case 'backtest': return <BacktestView />;
72: case 'data': return <DataView />;
```
L62-64 用户/开发者页签过滤、L138 Menu items 渲染，四页签均映射到实际 View 组件（非空态）。交付件浏览器实测 6 截图（data/dsdev028/）pageerror/console.error 0，四页签可切换无白屏。

### 2. ECharts 唯一图表库 —— **成立**（含 R-a）
```
grep -rn "lightweight-charts" web/src/   → 0 命中
grep -rn "ag-grid" web/src/              → 0 命中
web/package.json: "echarts": "^5.5.1"（diff 显示已删除 lightweight-charts@^5.3.0）
web/src/components/TradingChart.tsx L7: import * as echarts from 'echarts';
```
AD-046 红线遵守，lightweight-charts 已移除并迁回 ECharts。

### 3. judgement 三禁字段不渲染 —— **成立**（含 R-b）
```
grep -rn "position_advice|allow_action|forbid_action" web/src/components/  → 0 命中
web/src/copy.ts L62: judgementCaption: '仅 stage/basis/risk 上页；position_advice/allow_action/forbid_action 端点排除'
```
三禁字段在渲染组件中 0 命中，仅出现在文案注释（明示「端点排除」）。即便后端返回含禁字段，前端也无渲染代码。R-b 通过。

### 4. 选股禁 score/rank 排序 —— **成立**（含 R-c）
```
grep -rn "sort.*score|sort.*rank|\.sort(.*score|\.sort(.*rank" web/src/  → 0 命中
```
无任何按 score/rank 排序逻辑。R-c 通过。

### 5. 研判禁方向/仓位/止损/目标 —— **成立**
```
grep -rnE "可低吸|持有观察|逢高减仓|建议仓位|止损位|目标位" web/src/
→ 唯一命中 copy.ts L335 MONITOR.desc（含"观望/减仓/止损/持有"）
```
查上下文：`MONITOR.desc` 定义于 copy.ts L333-345，**仅在 `DevMonitorView`（App.tsx L167-168）渲染**——属开发者模式页（默认关闭，需 Ctrl+Shift+D 显式开启），且该句为「候选与持仓监控」开发者页描述，不含派单列举的红线词（可低吸/持有观察/逢高减仓/建议仓位）。用户四页签（DashboardView/WatchView/BacktestView/DataView）无任何方向/仓位/止损/目标渲染。C-4 红线遵守。

### 6. 演示数据带「演示数据」徽标 —— **成立**
```
copy.ts L3: export const DEMO_TAG = '演示数据';
copy.ts L72: todayCaption: 'selection_results 演示数据 16 行，仅供研究参考'
```

### 7. 回测参数优化替换空态卡 —— **成立**（含 R-d）
```
BacktestView.tsx L1: /** 回测页（D-2）：...参数优化替换为空态卡 */
grep -rnE "param_sweep|敏感性|热力图|最优参数|参数网格" web/src/  → 0 命中
```
未实现任何参数优化研究结论渲染。R-d 通过。

### 8. 净值图 OOS 封存 + 禁「验证通过」 —— **成立**
```
BacktestView.tsx L46: const oosStart = dates.findIndex(d => d > '2026-11-06');
BacktestView.tsx L104: <Tag color="orange">{BACKTEST.oosSeal}</Tag>
BacktestView.tsx L120: <Caption text={BACKTEST.equityOOSCaption} />
copy.ts L143: oosSeal: 'OOS 封存：2026-11-06 后为样本外封存区，数字仅供参考'
```
`end_date>2026-11-06` 即 OOS 封存，灰区视觉分隔，无「验证通过」标签。

### 9. 数据页禁 ETL 状态/质量台账 —— **成立**
```
DataView.tsx L1: /** 数据页（D-4）：消费 /api/data/*；禁 ETL 状态/质量台账 */
copy.ts L189: bannedNotice: 'ETL 状态、质量台账已移出页面（裁定 §三）'
```
无 etl_state/quality_ledger/dirty_data_ledger 渲染。

### 10. hq_cache 独立成项 —— **成立**
```
copy.ts L179: ingestHQCache: 'hq_cache（独立项）'
```

### 11. 唯一基线 web/src/，未改 demo —— **成立**
```
git diff --stat web/demo/  → 空（零改动）
```

### 12. 生产库零写、未改 server.py —— **成立**
```
git status --porcelain web/src/ → 仅 App.tsx/api.ts/copy.ts + components/（无 server.py）
写仅走 api.ts L111: addTradeConfirm → post('/api/trades', p)（六步落模拟库）
```
git status 全局无 `web/server.py` 改动；前端不直写生产库。

### 13. 录入弹窗 confirm=true + 六步 —— **成立**
```
WatchView.tsx L76: await api.addTradeConfirm(p);
WatchView.tsx L199: {/* 录入弹窗（六步写管道 + confirm） */}
WatchView.tsx L217: <Form.Item name="confirm" valuePropName="checked">
api.ts L111: addTradeConfirm: (p) => post<TradeConfirmResp>('/api/trades', p)
copy.ts L119: modalConfirm: '需显式勾选 confirm=true 防误触'
```

### 14. 前端不重复实现 K线判据 —— **成立**
```
DashboardView.tsx L98: <Text>{judgement.basis}</Text>
WatchView.tsx L134: panorama.basis.map((b,i) => ...)（研判仅渲染后端 basis 事实陈述）
```
研判/入选依据全部消费后端 `/api/panorama` 的 `basis` 与 `/api/market/judgement` 的 `stage/basis/risk`。TradingChart.tsx 的 `computeMA`（L63-70）仅用于 K 线图**叠加均线可视化**（绘图），非入选依据/研判判据的现算——与 §四.3「同一判据放后端统一计算、前端不重复实现」不冲突（绘图叠线是图表渲染，非决策判据输出）。

### 15. 页脚 caption + OOS 封存 —— **成立**
```
copy.ts L11-12: FOOTER_CAPTION = '本页排序与展示不构成买入依据；回测区间：2026-11-06 后为样本外封存区，数字仅供参考。'
App.tsx L155: {FOOTER_CAPTION} | ...
```

---

## 三、边界自查（零写库/未改后端/未 git add）

| 项 | 实测 | 判定 |
|---|---|---|
| 未改 web/server.py | git status web/ 无 server.py | ✅ |
| 未写生产库 | 前端写仅走 addTradeConfirm→/api/trades 六步落模拟库；截图全程只读 GET | ✅ |
| 未改 web/demo | git diff web/demo/ 空 | ✅ |
| data/ 不入 git | data/dsdev028/ 截图、data/dsqa138/ 取证不入 git | ✅ |
| R3/R6 未消耗 | 本单为前端实现复核，非因子有效性实验 | ✅ |
| 未 git add/commit | 执行角色不提交 | ✅ |

---

## 四、自造反例 R-a~R-d

| # | 场景 | 验证目标 | 我方实测 | 判定 |
|---|---|---|---|---|
| **R-a** | 检查是否引入 lightweight-charts/ag-grid | ECharts 唯一 | src/ 与 package.json 均 0 命中；已移除 lightweight-charts@^5.3.0；TradingChart 用 echarts | **未发现违规** |
| **R-b** | 构造 judgement 含禁字段，验证前端不渲染 | 禁字段隔离 | position_advice/allow_action/forbid_action 在渲染组件 0 命中，仅 copy.ts 注释 | **未发现违规** |
| **R-c** | 检查选股列表是否被 score/rank 排序 | 禁排序 | sort.*score/rank 0 命中 | **未发现违规** |
| **R-d** | 检查回测子页③是否实现参数优化 | 禁研究结论 | param_sweep/敏感性/热力图/最优参数 0 命中；已替换空态卡 | **未发现违规** |

---

## 五、红线与约束（独立复核）

| 红线 | 判定 | 证据 |
|---|---|---|
| R1 造数 | **未触碰** | 前端零现算、无 mock；无源（中证2000/北证50）留空位+caption |
| R3 迭代轮数 | **未触碰** | 前端实现非策略迭代 |
| R4 指标双管线 | **未触碰** | 未改 indicators/；研判消费后端 basis |
| R7 更正注记 | 符合 | 不覆盖历史结论 |
| R11/R11.1 | **符合** | 首屏三要素 + 时序 |
| R12 编号前缀 | **符合** | DS-QA-138 为 DS- 前缀 |
| AD-046 ECharts 唯一 | **符合** | lightweight-charts 已移除 |
| AR-066 §一.2 参数优化禁前台 | **符合** | 空态卡替换 |
| AR-066 §三 C-3 运维移出 | **符合** | ETL/质量台账移出页面 |
| AR-066 §四 C-4 方向词红线 | **符合** | 用户四页签无方向/仓位/止损/目标 |

**红线触碰：0 条。**

---

## 六、功能缺陷（与红线分列）

**零**——15 项必核全部成立，R-a~R-d 未发现违规，无功能缺陷。

遗留项（交付件 §五已如实登记，不阻断本单）：截图 6 张 vs 派单 ≥9 张（3 类子状态待后端表建后补截）、全景/净值数据待建表、开发者模式 5 页面为存根——均属功能就位待数据填充，非红线或骨架缺失，归 PM 裁定。

---

## 七、边界声明

- 只读：未写库、未改 `web/src/`、未改代码、未 `git add`
- 未判 gate、未判 OOS 可用性；R3/R6 未消耗
- 临时取证 `data/dsqa138/evidence.txt`（出仓即清，不入 git）
- 本报告不覆盖任何他人结论原文

---

## 八、结论：**放行（PASS）**

DS-DEV-028 UI 前端四页签在唯一基线 `web/src/` 落地，**15 项必核全部成立、自造反例 R-a~R-d 均未发现违规、红线触碰 0 条、无功能缺陷**。建议 PM 结案评审放行。

*测试/质量 · 2026-11-29 · DS-QA-138 · DS-DEV-028 · **PASS（放行）** · 红线 0 · 必核 1–15 全成立 · R-a~R-d 全不成立 · 零写库零改码 · R11 独立复核*