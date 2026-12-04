# 派单：DS-QA-190 · DS-DEV-053 独立复核（BottomBar 折叠拖拽 + panorama 空 code 修复）

- 线别：系统线 · 角色：测试/质量 · 索引 #541 · 派发回合 PM-954
- 依据：PM-954 粗评 PASS（代码改动 BottomBar/api.ts/ui-config 双源/build，公共条款 §四必派 R11）
- 复核对象：`交付-DS-DEV-053-BottomBar折叠拖拽与panorama空code修复-开发.md`（2026-12-03 15:11）+ `粗评-DS-DEV-053-BottomBar折叠拖拽与panorama空code修复-PM.md`（PM 自查，非独立复核）
- 取证目录：`data/dsdev053/`（9 件：三态截图+4 视图截图+verify_ui.mjs+ui_verify_results.json）

## §一 复核范围

1. **E1 折叠+拖拽+记忆活体复跑**：`node data/dsdev053/verify_ui.mjs`（Playwright 打 :8000，26 断言）——首访折叠/展开 280/拖拽 clamp 120~540(视口60%)/localStorage 折叠+高度记忆刷新恢复
2. **E2 默认态与双源**：BottomBar.tsx `DEFAULT_HEIGHT=280` 具名非写死；`bottomBarCollapsed` 三处同步（web/src/ui-config.ts / ui-prototype/ui-config.json / 原型版本记录）
3. **E3 panorama 闸门（含 bundle 产物级）**：api.ts 空/空白/非字符串 → resolve(null) 不发请求；**新 bundle grep `panorama:e=>…resolve(null)` 存活**；server.py `def panorama(code: str)` 签名未动（diff 核）
4. **E3b 422 归因核验**：服务日志 3 次 422 归因为冒烟缺参直测（非 UI）——QA 独立核 api.ts 封装结构（恒拼 ?code=）+ 两调用点守卫，确认无裸调路径
5. **E4 主区高度与回归**：折叠态 `.main-view` 高=视口−48（852@900 视口）；6 视图渲染零 Error（截图/断言）
6. **E5 build 产物**：index.html 引用 hash 与 dist/assets 一致（index-B0vb6HQf.js）
7. **取证时序**：交付 mtime 15:11:54 > 派单 13:29；三必答齐全

## §二 复核约束

- 只读连库/只读权威三件；Playwright 活体可执行（业务零写）
- 结论须经测试/质量独立复跑，不采信交付件与 PM 粗评自述
- 复核报告落盘后，由 PM 结案评审（状态「复核通过」）

*PM · 2026-12-03 · PM-954 · DS-QA-190 · DEV-053 独立复核*
