# R11 待办：DS-DEV-076（索引 #591）

- 生成：2026-12-07｜PM 五步之⑤（076 交付受理+粗评 PASS_WITH_CAVEAT；派单 §八 预置 R11 必派）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/开发代写**
- 判据：对照粗评（`粗评-DS-DEV-076-UI全量对齐原型-PM.md`）+ 交付件（`交付-DS-DEV-076-UI全量对齐原型返工-开发.md`，DEV-072）+ 派单 + 基准表 `UI全量对照基准表-16子页-PM.md`；报告落 `复核报告-DS-QA-237-*DS-DEV-076*-测试质量.md`
- **复核范围（对照基准表逐页）**：
  1. **10 图表实例命中**（web/src grep）：treemap/quad/livenav/piebox/funnelbox/curve/mheat/pheat/fwdhist 各 ≥1 文件；radar=0（DS-AR-070 架构裁定「dash:mkt 雷达图剔除（不放开）」，架构级裁定优先级高于基准表列项，验证开发未擅自加 radar）
  2. **子页卡片数对齐原型**：sec 9/trade 4/perf 8/siglib 4/attr 4（基准表 §二）；mkt/ladder/cmp/pos/paper/ov/qc/dp/tp/ui 逐页核对基准表
  3. **表格列逐列对齐**：qc 新鲜度 8 列/siglib 台账 8 列/trade 交易记录 6 列；top 15 列/pos 11 列因数据字段缺口（selection_results 仅 9 字段，pos 无实时快照端点）如实登记未虚构，QA 核实该登记与粗评一致（不判 076 FAIL）
  4. **不造数**：接真实端点，数据缺位如实空态（禁 mock）；无 +13.2%/47.3% 类原型示意值；缺失显「—」不填 0
  5. **R-C1 禁字段未露**：siglib 卡片/台账不得出现 confidence/trigger_factor/position_suggestion
  6. **导航不回归**：MODULES 数据驱动/侧栏 6 模块/顶部动态子页/骨架屏/console 0 报错
  7. **build 复跑**：`npm run build` EXIT=0
  8. QA 自行取证 `data/dsqa237/`（非零字节）
- 结案评审（test-review/close）须对照本报告结论
