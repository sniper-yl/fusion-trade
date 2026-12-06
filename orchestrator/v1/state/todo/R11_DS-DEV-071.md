# R11 待办：DS-DEV-071（索引 #582）

- 生成：2026-12-06｜PM 五步之⑤（071 交付受理+粗评 PASS；派单 §八 预置 R11 必派）
- 承接：测试/质量会话（复核报告唯一产出者，R11）——**须由独立会话执行，禁止 PM/DE/开发代写**
- 判据：对照粗评（`粗评-DS-DEV-071-财务tab实现-PM.md`）+ 交付件（`交付-DS-DEV-071-财务tab实现-开发.md`，DEV-067）+ 派单文件；报告落 `复核报告-DS-QA-229-*DS-DEV-071*-测试质量.md`
- **复核范围**：
  1. **端点逐项对照**：`/api/finance?code=sh.600519`（3 条，2028/2027/2026 最新在前）与库内 stock_consensus_eps 逐列一致（year/institution_cnt/eps_min/eps_mean/eps_max/eps_industry_avg/source/as_of/fetch_date）
  2. **空态反例（R1）**：无数据股（如 sh.600000，库内 0 行）→ `consensus:[]` HTTP 200 空态，禁 mock、禁 0 冒充；EPS null 显「—」
  3. **只读性（R2）**：端点仅 SELECT（prod_ro + mode=ro），禁写库/禁改口径
  4. **tab 渲染**：财务 tab 占位→EPS 摘要表（六列 + source/as_of/fetch_date 标注 + 事实脚注 + 两级空态）截图复验；066/068/069/070 tab 区零触碰（R3）
  5. **build 复跑**：`npm run build` EXIT=0
  6. **白名单边界（R3）**：git diff 仅 server.py/api.ts/StockDetailDrawer.tsx 财务 tab 区，styles.css 零改；QA 自行取证 `data/dsqa229/`（非零字节）
- 结案评审（test-review/close）须对照本报告结论
