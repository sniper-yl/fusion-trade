# R11 待办：DS-DEV-064（索引 #567）

- 生成：2026-12-06｜PM 五步之⑤（064 进 test 阶段激活；派单 §八 预置 R11 必派）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/DEV 代写**
- 判据：对照粗评（`粗评-DS-DEV-064-视觉精修与可读性整改-PM.md`）+ 交付件（`交付-DS-DEV-064-视觉精修与可读性整改-开发.md`，DEV-066）+ 派单文件（含 R7 注记①②）；报告落 `复核报告-DS-QA-214-*DS-DEV-064*-测试质量.md`
- **复核范围**：
  1. **WCAG 扩围复算（核心）**：用 057 wcag_contrast.py 口径重跑——主次文字 AA（primary #E8EAED、secondary #95a1b0 未回退）+ **非文本 3:1 线色表**：红涨 #e5484d、绿跌、MA 线、crosshair、涨跌柱逐条测（R7 注记② 要求，禁仅测文字）
  2. 字号：computed body=14px；表头/标签≥12；fs-10 仅 SVG 轴角标白名单
  3. 角标琥珀：UNVERIFIED 角标=warning（DataView/BacktestView/StockDetailDrawer）截图
  4. 硬编码 grep 复跑；四页签（市场/回测/盯盘/数据）前后截图对照
  5. build EXIT=0 复跑；QA 自行取证 `data/dsqa214/`（非零字节）
- 结案评审（test-review/close）须对照本报告结论
