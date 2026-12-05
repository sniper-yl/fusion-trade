# R11 待办：DS-DEV-057（索引 #549）

- 生成：2026-12-05T11:2xZ｜PM 五步之⑤（057 进 test 阶段激活；派单 §十 预置 R11：实质改动必派）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/DEV 代写**
- 判据：对照粗评（`粗评-DS-DEV-057-UI三病灶修复-PM.md`）+ 交付件（`交付-DS-DEV-057-UI三病灶修复-开发.md`，DEV-052）+ 派单文件独立复验；报告落 `复核报告-DS-QA-206-*DS-DEV-057*-测试质量.md`
- **编号更正**：派单 §十 预取 DS-QA-198 **已撞号作废**（QA-198 被台账 2026-12-04 回合占用，PM-1010 裁定）→ 本复核取 **DS-QA-206**
- **复核范围**（复跑证据均取自 `data/dsdev057/`，QA 可复跑后自行取证落 `data/dsqa206/`）：
  1. E1 绘图区：`DashboardView.tsx` height=420 + `TradingChart.tsx` grid bottom 动态（hasSubPanel?80:30）现势核验
  2. E2/E5 WCAG：复跑 `python3 data/dsdev057/wcag_contrast.py after` → 全 PASS；抽验 styles.css 四 token 值与复算表一致（dark muted #7f8a9a / secondary #95a1b0、light muted #686f77 / secondary #545c65）
  3. E3/E4 字体一致性：`App.tsx` contentFontSize=18 token、字体栈 `var(--font-sans)` 单源（grep 全 src 字面量仅 styles.css 一处）；styles.css 字号覆盖已删、字重 600 同特异性补齐非 !important
  4. 反例 R1~R4 抽验：grep 新增 !important=0、server.py/src/ 零改动、色板 #6b7280 VOL 未动
  5. QA 自行取证落 `data/dsqa206/`（非零字节）
- 结案评审（test-review/close）须对照本报告结论
