# R11 待办：DS-DEV-061（索引 #563）

- 生成：2026-12-06T0x:xxZ｜PM 五步之⑤（061 进 test 阶段激活；派单 §八 预置 R11 必派）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/DEV 代写**
- 判据：对照粗评（`粗评-DS-DEV-061-市场宽度UI缺陷修复-PM.md`）+ 交付件（`交付-DS-DEV-061-市场宽度UI缺陷修复-开发.md`，DEV-056）+ 派单文件独立复验；报告落 `复核报告-DS-QA-210-*DS-DEV-061*-测试质量.md`
- **复核范围**：
  1. 病灶①：`grep -rn '占位未实现\|pending（' web/src/` = 0（独立重跑）
  2. 病灶②：构造 staleSince/derivedLimitThrough=null 场景实测——无「未更新至 —」悬空（「停更中」/整行隐藏），data/dsdev061/null_scenario_evidence.txt 可复跑
  3. 病灶③：三列（跌停/最高连板/昨日涨停表现）与单值列垂直基线一致——Playwright computed/截图核验 minHeight:44px 生效
  4. 白名单零越权：git diff 仅 DashboardView.tsx + TopBar.tsx（代码改动未 commit，结案批提交）
  5. build：`npm run build` EXIT=0（复跑）；QA 自行取证落 `data/dsqa210/`（非零字节）
- 结案评审（test-review/close）须对照本报告结论
