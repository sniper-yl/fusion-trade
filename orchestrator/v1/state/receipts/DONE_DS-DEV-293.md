---
task_id: DS-DEV-293
stage: dev
role: dev
---

# 完成回执：DS-DEV-293（dev 阶段，角色 dev）· KPI 下钻与分布样本风险视图

- 交付件：虚拟团队/流转/交付-DS-DEV-293-KPI下钻与分布样本风险视图-开发.md
- 取证：data/dsdev293/ 11 件（build.log、interaction.log/json 13/13、api_check.log、verify_086r.log、E1-kpi.png、E2-dist.png、nav-1280.png、nav-1440.png、perf.png、trade.png）；脚本 `node evidence_293_kpi.mjs ../data/dsdev293` → SUMMARY total=13 pass=13 fail=0
- 改动文件（未提交）：web/server.py（新增 GET /api/market/stocks：group/label/limit≤200/offset/sample/date，avg_pct/sum_amount/asof/prev_date/sampled，只读 PROD）；web/src/api.ts（marketStocks）；web/src/components/DashboardView.tsx（6 KPI 卡单击→组合/个股下钻抽屉、8 档分布柱点击→区间个股、空集合降级按钮、栏宽按区间映射、下钻行→个股抽屉先关）；新增 web/evidence_293_kpi.mjs
- 实测：E1 KPI 下钻 PASS（group=up total=993、分页第 2 页 rank=21、点行→个股抽屉 5 页签且下钻已关）；E2 分布交互 PASS（>5% total=141、栏宽 50/99/109、空集 total=0、sample=1 返回 20 行 sampled=true）；E4 缺失不填空 PASS（prev 缺失剔除、空集不画图、无 0 填充）；E5 build/console PASS（BUILD_EXIT=0、console/pageerror=0、086R 80/80 OK BAD=0）
- 反例：R1 空集合不放行空图（total=0 + 降级按钮 + 「样本不足仅供参考」横幅）；R2 prev 缺失剔除禁填 0；R3 单次 ≤200 行服务端 offset 分页不返回全池
- 数据口径：未写库、只读 PROD（mode=ro，DB 指纹 848a664737d094ee7c432a2ba4f88311）；未 commit/push；未改台账/索引/角色文件
- 遗留：E3 成分切换/共享过滤语义未明未擅自实现（待 PM 澄清）；涨停/跌停以 pct≥9.8%/≤−9.8% 近似；采样降级依赖 #614 采样表，DS-DE-293 到位后可替换真实采样集（接口形状不变）；P_sample 提示/误差可信度下钻率语义不清未加指标
- 台账取号：交付件 §七 自证末条 DEV-072 → 本单 DEV-073（291/292 若先登记则顺延，由 PM 定）
- 结论：交付完成，待 PM 粗评与 R11 DS-QA-263 独立复核
- 产出会话：开发（本会话）
