# R11 待办：DS-DEV-062（索引 #565）

- 生成：2026-12-06｜PM 五步之⑤（062 进 test 阶段激活；派单 §八 预置 R11 必派）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/DEV 代写**
- 判据：对照粗评（`粗评-DS-DEV-062-指数切换功能-PM.md`）+ 交付件（`交付-DS-DEV-062-指数切换功能-开发.md`，DEV-057）+ 派单文件；报告落 `复核报告-DS-QA-212-*DS-DEV-062*-测试质量.md`
- **复核范围**：
  1. 端点独立实测：7 指数逐一 curl `/api/market/index-kline?code=`（200 实数据、最新 12-04）；BADCODE/空 code → 空态不 500
  2. R7 自纠核验：SQL 子查询 DESC LIMIT 200 + 外层 ASC（禁 ASC LIMIT 200 远古数据回归）；切换 3 指数 Playwright 复测（对照 data/dsdev062/ 截图）
  3. 降级如实：标题「日K（分时数据未就绪）」渲染；**禁出现分时 mock**
  4. 白名单：git diff 仅 server.py/api.ts/DashboardView.tsx/TradingChart.tsx；`volume?: number` 可选化不破坏个股 K 线（个股场景 volume 仍正常渲染——抽一只个股实测）
  5. build EXIT=0 复跑；QA 自行取证落 `data/dsqa212/`（非零字节）
- 特别注意：QA-210 曾报 build FAIL 系 062 在途 TS 错误——**本次 build 复跑是 062 收口后的首次全绿验证，必须实测贴输出**
- 结案评审（test-review/close）须对照本报告结论
