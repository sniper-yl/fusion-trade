# R11 待办：DS-DEV-058（索引 #560）

- 生成：2026-12-05T13:1xZ｜PM 五步之⑤（058 进 test 阶段激活；派单 §八 预置 R11 必派）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/DEV 代写**
- 判据：对照粗评（`粗评-DS-DEV-058-UItoken全量接线迁移-PM.md`）+ 交付件（`交付-DS-DEV-058-UItoken全量接线迁移-开发.md`，DEV-053）+ 派单文件独立复验；报告落 `复核报告-DS-QA-209-*DS-DEV-058*-测试质量.md`
- **复核范围**：
  1. 三批接线率独立重验：`grep -rn "var(--<token>)" web/src/` 批 A 18 token ≥1 命中 + 硬编码残留=0；批 B echarts 13 token getComputedStyle 注入（TradingChart/BacktestView）；批 C 16 token（含 TopBar.css var(--topbar-height)）——数值对照交付件 §一 证据表
  2. computed 实证：Playwright 抽验深色 U-1 态 token 解析值（沿 039/057/058 取证口径，data/dsdev058/ 复跑）
  3. 「수」列名：`grep -c '수' web/src/components/BacktestView.tsx` = 0；基线 §1.1 四值文档↔CSS 逐字一致
  4. build：`npm run build` EXIT=0（复跑）
  5. 反例 R1~R3 抽验（残留 grep / echarts var() 字面量假接线 / 白名单外零改动）；QA 自行取证落 `data/dsqa209/`（非零字节）
- 粗评 C1（基线 R-4 表其余行文档滞后）复核时顺带核对：代码实况 vs 基线表，建议结案注记或转后续文档单
- 结案评审（test-review/close）须对照本报告结论
