# R11 待办：DS-DEV-086 返工（索引 #602）

- 生成：2026-12-09｜PM 五步之⑤（086 返工交付受理+粗评 PASS_WITH_CAVEAT；派单 PM-1185；粗评 PM-1187）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/开发代写**
- 判据：对照粗评（`粗评-DS-DEV-086-返工二级菜单与图表着色-PM.md`）+ 交付件（`交付-DS-DEV-086-返工-开发.md`，DEV-072）+ 派单 `派单-DS-DEV-086-返工-二级菜单与图表着色-开发.md` + 基准 `UI全量对照基准表-16子页-PM.md` + 原型 `ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html`；报告落 `复核报告-DS-QA-248-*DS-DEV-086*-测试质量.md`
- **复核范围（对照原型+线上逐页，J6 口径，结构抽取仅辅助）**：
  1. **J1 二级菜单**：5 视口×16 页 `rows=1`、`whiteSpace=nowrap`、`clipped=false`（PM 亲跑 verify 80 行全 OK；QA 独立复跑）
  2. **J2 漏斗着色**：原型五段色 `#4d9fff/#a08ff0/#ffb454/#39455c/#ff4d4f` + sort descending + gap3；线上 canvas 像素取色命中三主色（另两段现网计数 0 无面积，如实无伪造）
  3. **J3 热力图着色**：`buildHeatmapOption` visualMap 三档 token 色；mheat 数据到位着色（empty=false）；pheat 空态 `data-empty=1`（无参数网格源，归 DS-DE-288）；未造数
  4. **J4 构建部署**：BUILD EXIT=0；dist 01:40 重建；uvicorn 01:42 启动；8788 GET /=200；`/api/signals` 七字段齐全
  5. **J6 逐页对照**：16 子页每页卡片顺序/标题、图表实例渲染与着色、表格列名/列序、二级菜单布局，逐页打开原型 HTML + 线上 8788 对照打勾；差异①（sec 今日信号第 3 列现价 vs 原型涨跌）按 PM 裁定 D2 保持现价、挂账数据线；cmp 动态计数位置差异 D1 如实登记
  6. **J5 不回归**：16 页结构/9 图表实例/表格列/导航文字未改；console errors=0
  7. R-C1 禁字段未露（siglib 台账无 confidence/trigger_factor/position_suggestion）
  8. QA 自行取证 `data/dsqa248/`（非零字节）
- 结案评审（test-review/close）须对照本报告结论；结案仍须 DS-DE-288 闭环 + 用户逐页视觉确认 8788 且说“一致”
