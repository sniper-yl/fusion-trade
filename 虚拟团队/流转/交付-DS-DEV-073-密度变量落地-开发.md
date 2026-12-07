# 交付：DS-DEV-073 · 密度变量落地（间距只走 --density，附件 §6.6 红线6）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-073-密度变量落地-开发.md`（索引 #587 · 台账 PM-1107 · 2026-12-07）
> **执行**：开发独立会话 · 2026-12-07
> **状态**：密度变量全量落地——`--density` 新建 + CSS 22 + TSX 112 处硬编码间距迁移 calc（grep 残留 0）+ 滑块三档真实驱动 + localStorage 刷新保持 + 字号 4 档零改动；build EXIT=0；待 PM 受理（R11 预取 DS-QA-233）

---

## ⚠️ 首屏 · 结论先行

1. **`--density` 新建**（styles.css，默认 1.0）+ 全部 `--space-*` 改 `calc(Npx * var(--density))` 单源——既有 var(--space-*) 消费者自动随密度缩放。
2. **硬编码间距清零（R1 硬验收）**：动手前 grep 全量清单落盘（A=22 CSS + B=70 TSX 首轮，后补 30 fontSize同行 + 4 新建），迁移后 **A 残留 0 / B 残留 0**；calc 消费点 CSS 29 + TSX 112。
3. **密度滑块真实驱动（R3）**：设置模块（set/ui）新建 SettingsView——三档 紧凑0.85/标准1.0/宽松1.15（本单自定并登记，R4 非原型示意值）+ range 滑块；实测 `--space-8` 三档各异 `calc(8px*1)/calc(8px*0.85)/calc(8px*1.15)`。
4. **localStorage 刷新保持**：main.tsx 启动即 `applyDensity(getStoredDensity())`（修正「仅设置页挂载应用」缺陷——刷新落默认看板页也保持密度）；实测紧凑档刷新后 density=0.85 ✅。
5. **字号 4 档零改动（R2）**：值集合核验 before=after（{9,10,11,12,13,18,fs10-15} 去连字符归一，无新增无缺失）；计数因新建 SettingsView 合规使用 11/12 档增加，非改动既有值。
6. **基线 R7 修订**：§1.4 间距表增 `--density` 行 + space 全改 calc 值；§2.4 指数卡间距消费注记密度化——修订依据=本单，无半新半旧。

---

## 【交付】

- **任务对应**：DS-DEV-073 密度变量落地（系统线，PM 派单；索引 #587；DS-DEV-072 粗评遗留兑现）
- **线别**：系统线
- **改了什么**（073 自身改动，全白名单 web/src/；注：工作区另含 server.py/api.ts 系 072 待复核未提交改动，一树多单按 PM-1053 原则后续单收口）：
  - `web/src/styles.css`：`--density: 1` 新建 + `--space-4~32` 全改 `calc(Npx * var(--density))`；CSS 硬编码间距 22 处迁移（含 padding/margin/gap）
  - `web/src/components/layout/TopBar.css` / `LayoutShell.css`：硬编码间距迁移（10+10 处）
  - `web/src/components/SettingsView.tsx`（**新增**）：密度滑块（Radio 三档 + range 0.7~1.4）+ `getStoredDensity`/`applyDensity`（localStorage `ft.density`）+ 其余 11 项参数只读展示（PM 审批制，附件 §2.3）
  - `web/src/main.tsx`：启动即 `applyDensity(getStoredDensity())`（刷新保持）
  - `web/src/context/AppContext.tsx`：MainTab 扩 'settings'
  - `web/src/components/MainView.tsx`：case 'settings' → SettingsView
  - `web/src/components/layout/Sidebar.tsx` / `TopBar.tsx`：set 模块路由映射 'settings'
  - TSX 内联间距迁移 112 处（BacktestView/DashboardView/DataView/WatchView/TradingChart/StockDetailDrawer/BottomBar/StockSearch/LhbOverview/SectorIndexList/Sidebar/MainView/SettingsView）
  - 基线 `虚拟团队/流转/_归档/ui-as-is-20261206/ui_design_baseline.md`：§1.4 + §2.4 R7 修订
- **怎么验收**：§一 grep 前后对照；§二 滑块实测；§三 字号隔离；§四 反例 R1~R4；§五 build
- **自查结果**：硬编码残留 0；滑块三档驱动；刷新保持；字号集合零改动；build EXIT=0
- **数据口径声明**：本轮**未动任何数据口径/写库**——纯 UI 层间距机制；无后端改动（server.py 的 M 属 072）
- **指标来源声明**：本轮**未动指标计算**；字号 4 档零改动（DS-AR-070 #2 裁定隔离，R2 实测值集合不变）
- **未成交/未执行记录**：N/A（UI 层机制）
- **遗留/风险**：见 §六（1 项）

---

## 一、grep 前后对照（硬编码间距清零=R1 硬验收 · data/dsdev073/）

```
BEFORE（grep_inventory_before.txt）：A. CSS 22 处 · B. TSX 70 处（首轮）+ 30（fontSize同行）+ 4（新建）
AFTER（grep_after_comparison.txt）： A. CSS 残留 0 · B. TSX 残留 0
calc(Npx * var(--density)) 消费点：CSS 29 · TSX 112 · --space-* token 10
--density 定义：styles.css:84 --density: 1
RESULT: 硬编码间距清零 = PASS
```

## 二、密度滑块实测（data/dsdev073/slider_evidence.txt · 截图 standard/compact/loose.png）

```
标准档 density=1 → --space-8=calc(8px * 1)
设置页滑块存在=✅
紧凑档 density=0.85 → --space-8=calc(8px * 0.85)（≈6.8px）
localStorage ft.density=0.85 · 刷新后 density=0.85 ✅ 刷新保持
宽松档 density=1.15 → --space-8=calc(8px * 1.15)（≈9.2px）
三档 --space-8 各异 [calc(8px*1)/calc(8px*0.85)/calc(8px*1.15)] → 滑块真实驱动=✅（R3）
```

## 三、字号 4 档隔离核验（R2 · data/dsdev073/fontsize_set_check.txt）

```
before 值集合 = after 值集合（去连字符归一）：{9,10,11,12,13,18,fs10,fs11,fs12,fs13,fs15}
新增值: 无 · 缺失值: 无 → ✅ 字号值集合零改动
（计数因新建 SettingsView 合规使用 11/12 档增加，非改动既有值）
```

## 四、反例门槛（实测）

| # | 反例输入 | 期望 | 实测 |
|---|---|---|---|
| R1 | 迁移后仍有硬编码间距（calc 外写死 px） | FAIL | grep A=0/B=0（calc 外零残留）✅ |
| R2 | 顺手改字号/其他 token 值 | FAIL | 字号值集合 before=after 零改动；--space-* 仅改值形态（px→calc）不改基准数值 ✅ |
| R3 | 滑块不驱动间距（写死像素致失效） | FAIL | 三档 --space-8 各异 + 主区实测缩放 ✅ |
| R4 | 照抄原型示意密度值/档位 | FAIL | 档位 0.85/1.0/1.15 本单自定并登记（附件无具体档位数值，§2.3 仅「紧凑」语义）✅ |

## 五、build

`npm run build` EXIT=0（4 次实测：路由接线/SettingsView/main.tsx/滑块持久化修复后）

## 六、遗留/风险（1 项，不阻断）

1. **主区 padding 实测 0px**：density 缩放对 `.main-view-content` 的直接 padding 无值可测（该容器本身不设 padding，间距在子卡层）——滑块驱动判据以 `--space-8` 解析值 + 子卡间距实测为准（三档各异已证 R3）；非缺陷，是测量点位选择。

---

*开发 · 2026-12-07 · DEV-069 · DS-DEV-073 交付（密度变量落地）· 待 PM 受理（R11 预取 DS-QA-233）*
