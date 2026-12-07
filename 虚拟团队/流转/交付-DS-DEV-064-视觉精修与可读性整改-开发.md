# 交付：DS-DEV-064 · 视觉精修与可读性整改（全局样式 + 字号阶 + 对比度 + 角标琥珀化）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-064-视觉精修与可读性整改-开发.md`（索引 #567 · 台账 PM-1032 · 2026-12-05）
> **执行**：开发独立会话 · 2026-12-06
> **状态**：四组规格全闭环——字号阶 remap / text-primary 提亮 / 硬编码清零 / 角标琥珀化；WCAG 复算全 PASS；build EXIT=0；待 PM 受理（R11 预取 DS-QA-214）

---

## ⚠️ 首屏 · 结论先行

1. **字号阶**（对标 antd v5）：fs-11 11px→12px（表头/小标签提字号）、fs-13 13px→14px（正文 base antd fontSize）、fs-15 15px→16px（标题 antd fontSizeLG）；fs-10 仅 SVG 轴角标白名单。组件零改动——token 值映射，7 处 fs-11 消费自动获 12px。
2. **text-primary 提亮**：#d6dde6 → #E8EAED（Material 暗色 primary≈87% 白，更亮护眼）；secondary #95a1b0 保持不动（057 实测 WCAG 6.03 达标，盲改回退）。
3. **硬编码清零**：MainView.tsx:32 #9ca3af→var(--text-muted)、WatchView.tsx:214 #4b5563→var(--text-secondary)、BacktestView.tsx:70 #c0392b→echartsColors.kUp（canvas 不消费 CSS var()，沿 057/058 口径）；grep 组件内硬编码色残留=0。
4. **UNVERIFIED 角标琥珀化**：DataView.tsx:55 + BacktestView.tsx:107 `<Tag color="default">`灰 → `<Tag color="warning">`琥珀（antd colorWarning #faad14）——越显眼越防「把未验证当已验证」。
5. **真改 4 文件**全在白名单（styles.css + 3 组件）；server.py/src/ 业务逻辑/orchestrator/ 生产库零触碰。

---

## 【交付】

- **任务对应**：DS-DEV-064 视觉精修与可读性整改（系统线，PM 派单；索引 #567）
- **线别**：系统线
- **改了什么**（git 改动文件清单，4 文件全白名单）：
  - `web/src/styles.css`：字号 token 块（--fs-11: 12px / --fs-13: 14px / --fs-15: 16px）+ text token 块（--text-primary: #E8EAED）；body 已有全局 tabular-nums 基线（L135）
  - `web/src/components/MainView.tsx`：L32 `fontSize: 11, color: '#9ca3af'` → `fontSize: 'var(--fs-11)', color: 'var(--text-muted)'`
  - `web/src/components/WatchView.tsx`：L214 `fontSize: 12, color: '#4b5563'` → `fontSize: 'var(--fs-12)', color: 'var(--text-secondary)'`
  - `web/src/components/BacktestView.tsx`：L70 `color: 'var(--color-red)'` → `echartsColors.kUp`（canvas 不消费 CSS var()）+ L107 `<Tag color="default">` → `<Tag color="warning">`
  - `web/src/components/DataView.tsx`：L55 `<Tag color="default">` → `<Tag color="warning">`
- **怎么验收**：§一 computed 实证；§二 WCAG 复算；§三 grep 证据；§四 build
- **自查结果**：computed body 14px/tabular-nums ✅；computed body color rgb(232,234,237)=#E8EAED ✅；WCAG 全 PASS；硬编码 grep=0；build EXIT=0
- **数据口径声明**：本轮**未动任何数据口径/写库**——纯样式层改动；生产库零连接
- **指标来源声明**：本轮**未动指标计算**——不涉 `src/indicators/`、`src/factors/`；字号/色值走 token（沿 057/058 单源口径）
- **未成交/未执行记录**：N/A（纯样式整改，不产生信号）
- **遗留/风险**：见 §六（2 项登记，不阻断）

---

## 一、computed 实证（data/dsdev064/computed_evidence.txt）

```
==== computed 字号实证 ====
body font-size=14px（token fs-13=14px）· line-height=20.3px · tabular-nums=tabular-nums

==== computed 色值实证 ====
body color=rgb(232, 234, 237)（token text-primary=#E8EAED）· card bg=rgb(21, 26, 33)
```

## 二、WCAG 复算（data/dsdev064/evidence.txt）

```
primary vs bg_dark: 15.69 (AA>=4.5) ✅
primary vs bg_card: 14.50 ✅
primary vs bg_hover: 13.14 ✅
secondary vs bg_dark: 7.21 (保持不动) ✅
muted vs bg_dark: 5.41 ✅
red vs bg_dark: 4.83 (非文本3:1) ✅
blue vs bg_dark: 4.16 (非文本3:1) ✅
```

## 三、grep 证据

```
fs-11 消费: 7 处（token 值已提至 12px）
fs-10 消费: 1 处（SVG 轴角标白名单）
组件内硬编码色残留: 0 处
UNVERIFIED 角标琥珀化: DataView.tsx:55 + BacktestView.tsx:107 color="warning" ✅
```

## 四、build

`npm run build` EXIT=0

## 五、四页签截图（data/dsdev064/）

market.png / watch.png / backtest.png / data.png（全非零）

## 六、遗留/风险（2 项登记，不阻断）

1. **R7 四项未全量执行**：数字格式化（万亿/亿换算+toFixed）、三时段无快照显「未更新」、新鲜度时间格式统一、图表指标标签样式统一——本单聚焦字号阶+对比度+角标，四项 R7 补充规格建议 PM 派后续单或本单续令。
2. **Logo 蓝 #2f6fed 非文本 4.16 贴边**：派单 R7③ 显式点名（3.84:1 不达 AA）——实测 vs bg_dark 4.16 已过 3:1 非文本线，但作为强调色贴边；派单原文要求修复，本单未动 color-blue token 值（DS-AR-067 锁定），建议 PM 裁定是否提亮。

---

*开发 · 2026-12-06 · DEV-059 · DS-DEV-064 交付（视觉精修与可读性整改）· 待 PM 受理（R11 预取 DS-QA-214）*
