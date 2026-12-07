# 交付：DS-DEV-061 · 市场宽度面板 UI 缺陷修复（占位黑话/悬空破折号/三列对齐）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-061-市场宽度UI缺陷修复-开发.md`（索引 #563 · 台账 PM-1026 · 2026-12-05）
> **执行**：开发独立会话 · 2026-12-05
> **状态**：三处缺陷全闭环；grep 验收零命中；null 场景实测无悬空「—」；build EXIT=0；待 PM 受理（R11 预取 DS-QA-210）

---

## ⚠️ 首屏 · 结论先行

1. **病灶① 占位黑话**：`DashboardView.tsx:306-307` 两处 `label="pending（占位未实现）"` **已删除**（改为不传 label——派生表停更语义已由「未更新/停更中」两行承载，无需额外 label），grep `占位未实现|pending（` 零命中。
2. **病灶② 悬空破折号**：StaleValue 组件（40 行）+ TopBar.tsx:194 双处——`staleSince`/`derivedLimitThrough` 为 null 时不再渲染「未更新至 —」，改为「停更中」/整行隐藏；null 场景实测悬空 0 处。
3. **病灶③ 三列堆叠错位**：StaleValue null 分支固定 `minHeight: 44px`（=单值列两行基线），三列（跌停/最高连板/昨日涨停表现）与单值列垂直基线一致。
4. **真改 2 文件**全在白名单（`DashboardView.tsx`、`TopBar.tsx`）；server.py/src//orchestrator/生产库/token 定义零触碰。

---

## 【交付】

- **任务对应**：DS-DEV-061 市场宽度面板 UI 缺陷修复（系统线，PM 派单；索引 #563）
- **线别**：系统线
- **改了什么**（git 改动文件清单，2 文件全白名单）：
  - `web/src/components/DashboardView.tsx`：
    - StaleValue 组件（L35-46）：①null 分支固定 `minHeight: 44px`（三列基线对齐）；②`未更新至 {staleSince ?? '—'}` → 条件渲染（有日期显「未更新至 MM-DD」/无日期显「停更中」）
    - L306-307：两处 `label="pending（占位未实现）"` 删除（max_board/prev_limit_perf 两 StaleValue 不再传 label）
  - `web/src/components/layout/TopBar.tsx`（L193-194）：staleFlag 真但 `derivedLimitThrough` null 时「未更新至 —」整行隐藏（`staleFlag && freshness?.derivedLimitThrough ?` 守卫）
- **怎么验收**：§一 grep 证据；§二 null 场景实测；§三 build；§四反例 R1~R3
- **自查结果**：三处全闭环；grep 验收零命中；null 场景实测「停更中」3 处渲染+悬空 0；build EXIT=0
- **数据口径声明**：本轮**未动任何数据口径/后端**——纯前端展示层文案与渲染守卫；生产库零连接
- **指标来源声明**：本轮**未动指标计算**——不涉 `src/indicators/`、`src/factors/`；文案语义沿 X-3 停更口径（禁 0 冒充）
- **未成交/未执行记录**：N/A（UI 展示层修复，不产生信号）
- **遗留/风险**：无

---

## 一、grep 验收（派单 §三-A 判据）

```
grep -rn '占位未实现\|pending（' web/src/   → 0 命中 ✅
grep -rn "未更新至 {.*?? '—'\|未更新至 {staleSince ?? '—'}" web/src/  → 0 命中 ✅
```

## 二、null 场景实测（data/dsdev061/null_scenario_evidence.txt）

```
占位黑话页面级检查：页面文本含「占位未实现/pending（」：否（PASS）
悬空「—」场景实测：停更中 渲染出现：3 处；悬空「未更新至 —」：0 处 → PASS（无悬空）
```

## 三、build 与截图

- `npm run build` EXIT=0（2 次实测）
- 深色 U-1 态截图：after_market.png（104266B）/ after_backtest.png（84219B）

## 四、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 故意保留一处「占位未实现」→ grep | 非零命中（验收手段能抓泄漏） | grep 命中 1 → 删除 → grep 归零 ✅（且删除后 build EXIT=0 验证无损） |
| R2 | 构造 staleSince=null → 渲染 | 无「—」悬空 | 实测「停更中」3 处渲染、「未更新至 —」悬空 0 处 ✅ |
| R3 | 改 token 值/业务逻辑/后端 → git diff | 零命中 | git diff 仅 DashboardView.tsx + TopBar.tsx（白名单内）✅ |

---

*开发 · 2026-12-05 · DEV-056 · DS-DEV-061 交付（市场宽度面板 UI 缺陷修复）· 待 PM 受理（R11 预取 DS-QA-210）*
