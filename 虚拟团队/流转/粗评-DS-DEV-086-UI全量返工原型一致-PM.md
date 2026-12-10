# 粗评：DS-DEV-086 · UI 全量返工原型一致（PASS，待 R11 与用户视觉确认）

> **评者**：项目经理（PM）　**回合**：PM-1182　**对象**：`交付-DS-DEV-086-UI全量返工原型一致-开发.md` + `对照表-DS-DEV-086-原型vs实现-16子页-开发.md` + 取证 `data/dsdev086/`（24 件）

## 一、结论：PASS（判据 J1~J7 实质全过；R11 适用派测试质量 DS-QA-247；结案须待用户逐页视觉确认）

1. **交付核验**：`validate_deliverable(role='DEV')` PM 亲跑 = (True, [])（首行已按骨架要求修正为「# 交付」，实质未动）；DONE 时序合规（mtime 22:26:43 晚于 PENDING 22:24:51，v1bridge 校验过，advance 自动收取归档）
2. **判据逐项独立复核**（PM 亲验，不采信自报）：
   - J7 构建部署：build.log 尾行 BUILD EXIT=0（dist index-ROGoRMFT.js 22:14:10）；server_restart.log 22:14:22 重启；curl 8788 GET/=200（PM 亲测）；/api/signals 30 条含 DS-DE-287 七字段（outcome/fwd_ret_5d/fwd_ret_10d/signal_price/cur_price/batch/data_date）+ fwd_items（PM 亲测解析）
   - J2 图表：chart_wiring.log 实例总数=9——4 渲染（sec:treemap/attr:livenav/trade:funnelbox/siglib:fwdhist，canvas=1）+ 5 空态容器带实例标识（perf:curve/mheat/pheat、sec:quad、attr:piebox，data-key 保留）；radar 按 DS-AR-070 既有裁定不接；已知必改项③（净值曲线显式实例标识）落实
   - J1/J3/J5：对照表 16 页逐项 ✅——ladder 涨停池 6 列/炸板池 5 列（必改项①）、mkt 涨跌分布/广度卡 2 卡齐（必改项②，breadth 实算 4881/33/305）、pos 11 列、top 15 列、cmp 因子 8 列、qc 矩阵 8 列、siglib 台账 8 列等与原型逐字对齐；导航 6 模块+16 子页一致
   - J4 数值口径：实值可追溯（stock_daily/breadth/backtest_config/data-freshness/ui-config 等真实源），缺源处如实显「—」禁 0 禁示意值；attr 明示禁用原型 mock +12.4%
   - 取证完整性：24 件（16 截图 + build.log + server_restart.log + structure_proto/live.json + chart_wiring.log + evidence_log.txt 等），复现命令随对照表落档
3. **执行过程如实登记**：本单经历三次会话断点（AMD 400 会话损坏 ×2、ModelScope 429 余额耗尽 ×1），第三投接续会话在既有工作区成果上收尾完成，无返工浪费；断点与恢复全程有件可查
4. **边界**：5 项空态（quad/piebox/curve/mheat/pheat）为数据层无源，容器与实例标识齐备——符合用户指令 §0「接不到数据显示—但结构必须在」；数据层补源属后续单，非本单范围

## 二、R11 与验收闭环（用户指令 §6）

- **R11 适用**（前端代码+构建部署），派测试质量独立复核，复核单号 **DS-QA-247**；重点：16 子页截图与原型逐页比对、9 图表实例接线抽验、数值可追溯性抽查、build/部署独立重跑
- **闭环序**：R11 复核报告 → PM 对照 → **用户逐页视觉确认 8788** → 用户说「一致」才结案（预取 PM-1179）；R11 PASS 不替代用户视觉确认

*项目经理（PM） · 2026-12-08 · PM-1182 · DS-DEV-086 粗评 PASS*
