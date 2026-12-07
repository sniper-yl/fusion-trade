# R11 待办：DS-DEV-075（索引 #589）

- 生成：2026-12-07｜PM 五步之⑤（075 交付受理+粗评 PASS；派单 §八 预置 R11 必派）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/开发代写**
- 判据：对照粗评（`粗评-DS-DEV-075-UI数据接线-PM.md`）+ 交付件（`交付-DS-DEV-075-UI数据接线-开发.md`，DEV-071）+ 派单；报告落 `复核报告-DS-QA-235-*DS-DEV-075*-测试质量.md`
- **复核范围**：
  1. **三类空态子页接真实数据**（Playwright 实测）：siglib 信号统计区+台账表（/api/signals 30 条）、sec 板块指数热力表（zs_index）、ladder 涨停池（38 行）+炸板池（19 行）
  2. **R-C1 禁字段未露**：siglib 卡片/台账不得出现 confidence/trigger_factor/position_suggestion；命中率如实标注「无 outcome 列不可计算禁编造」（不得出现编造命中率数值）
  3. **端点只读核验**：/api/limit-up、/api/zhaban 仅 prod_ro+mode=ro+query_only；无数据空数组不 500；verification_status/as_of 如实标注
  4. **导航不回归（R4）**：074 activeSub 分支结构未动（仅替换空态为数据渲染）；MODULES 数据驱动/侧栏 6 模块/顶部动态子页/骨架屏/console 0 报错
  5. **build 复跑**：`npm run build` EXIT=0
  6. QA 自行取证 `data/dsqa235/`（非零字节）
- 结案评审（test-review/close）须对照本报告结论
