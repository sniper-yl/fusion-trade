# 复核报告 · DS-QA-263 · 独立复核 DS-DEV-293（KPI 下钻 + 分布/样本股风险视图）

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 17:43 +0800
复核对象：DS-DEV-293（索引 #613）交付件（69 行，§八 三必答齐）+ 取证 `data/dsdev293/` + 8788 线上实测 + 库内只读复算
对应复核单：派单-DS-QA-263-独立复核-DS-DEV-293-KPI下钻与分布样本风险视图-测试质量.md（mtime 2026-12-10 17:28:27 +0800）
本报告 mtime：写入时刻 2026-12-10 17:43 +0800（晚于派单/复核单，满足 R11.1 时序）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发/PM 自述；PM-1258 粗评仅作对照。所有数字均由复核方独立复跑、库内复算或只读探针得到。

---

## 三层结论

**事实（独立实测可证）**
1. **交互断言独立复跑**：`node evidence_293_kpi.mjs ../data/dsqa263` → `SUMMARY total=13 pass=13 fail=0`，`consoleErrors=[]`；13 条覆盖 E1a~E1f / E2a~E2e / E4a / E5a。
2. **E1 KPI 下钻**：API 独立实测 `group=up` 第 1 页 20 行 rank 1、第 2 页 rank 21（`total=993`）；QA 独立点击「上涨家数」卡 → 抽屉内「平均涨跌」「误差说明」「排名/重要性」在位（E1c/E1d PASS），点行 → 个股抽屉 5 页签且下钻抽屉已关（E1f `tabs=5`、单层无双层）。
3. **E2 分布交互**：API 实测 `label=>5%` `total=141`；栏宽 `109,99,99,50,50,99,99,109`（不全等，按区间映射）；点 `>5%` 柱 → 区间个股抽屉（141 只、平均 +8.55%、成交额合计 1300.0 亿、误差说明位），QA 独立截图 `data/dsqa263/E2-dist.png` 为真实渲染 UI。
4. **E2 空集/降级**：`label=不存在` → `total=0`（不放行空图）；`group=all&sample=1&limit=20` → `total=5219 sampled=true items=20`；QA 库内复算抽样 `step=5219//20=260`、`items[::260][:20]` 首位 `sz.300308/sh.605117/…` 与 API 逐位一致（全池均匀抽样，非 mock）；dist bundle 含 `样本不足 · 仅供参考`(1)/`均匀抽样`(2)/`非该区间全集`(1)，源码 L693 标注「样本不足 · 仅供参考：当前为全池均匀抽样（非该区间全集），不作为结论依据」。
5. **E3 澄清口径（零越权）**：API `group=up/label` 共用 `GET /api/market/stocks` 的 `group/label/date` 参数族（QA 实测 asof=2026-12-09/prev=2026-12-08 一致）→ 「共享过滤参数」达成；QA `grep -rn '横线视图\|成分切换\|矩阵页' web/src/` **零命中**，未发现臆造的无判据页面；按派单 §二 E3 澄清，该项**不判 FAIL**、记遗留挂账。
6. **E4 缺失不填空**：QA 库内独立复算 prev 缺失剔除 = **1** 只（SQL `NOT EXISTS prev.close>0`）；空集不放行、降级明确标注、无 0 填充；`verification_status=未验证 · 仅供研究参考` 在各 API 响应中保留。
7. **口径复算（QA 自跑，与 PM 基线交叉核对）**：`asof=2026-12-09 / prev=2026-12-08`；库内只读连接 `PRAGMA query_only=1`；复算 `总行数 5219`、`up(pct>0)=993`、`label>5%(pct≥0.05)=141`、`prev 缺失剔除=1` —— 与 API/交付/PM 基线逐项吻合。
8. **E5 构建/回归/取证**：`npm run build` → `BUILD_EXIT=0`；`evidence_verify_086r.mjs` → `OK=80 BAD=0`；`data/dsdev293/` 11 件非零、`find -size 0`=0；QA 复跑取证写于 `data/dsqa263/`。
9. **只读性**：QA API 实测前后 `md5sum data/fusiontrader.db` 均为 `2bfe5705c132037b8e90a7044e86991a`（本次复核未写库）；注意该值已非开发取证时的 `848a6647…`，系定时任务在复核前对 PROD 的外部写入，按派单 §三.1 先排除外部写入后下结论——服务端 `prod_ro()` 为 `file:...?mode=ro` + `PRAGMA query_only=ON`（源码 L59-62），QA 库内探针 `query_only=1`。

**推断（基于事实的分析，非实测结论）**
1. E1-kpi 截图拍摄于抽屉关闭后（脚本 E1f 先按 Escape 再截图），故图中未见抽屉；交互断言本身（E1c/E1d/E1f）已独立 PASS，非证据缺失。
2. 「成分切换/横线视图」判据原文不可考（顾问原文/原型/源码均无对应条目），QA 未发现臆造实现，按派单澄清挂账、不判 FAIL；若后续用户给出原文需另单裁。
3. QA 为使 8788 可用，拉起 `fusiontrade-web.service`（复核前服务 inactive、8788 无监听；启动后 HTTP 200）——属环境准备，未改代码/数据。

**未知（未实测/不在本单范围）**
1. 「成分切换/横线视图」判据原文不可考，本单不臆测实现、记遗留挂账（派单授权）。
2. ECharts canvas 内部交互（K 线缩放/tooltip）未在本次断言覆盖，标「需人工目视」；截图仅证明渲染，不据脚本判 canvas 内部缺陷。
3. `sample=1` 抽样为全池均匀抽样降级，依赖 DS-DE-293 真实采样表到位后替换；替换后的采样正确性不在本单范围。
4. 用户视觉确认属结案判据，非 R11 范围；本复核不代签 PM close。

---

## 一、功能与测试（E1~E5）

| 判据 | 结论 | 关键独立实测输出 |
|---|---|---|
| E1 KPI 下钻 | PASS | `group=up total=993` rank 1/21；抽屉含平均涨跌/误差说明/排名/重要性；点行→个股抽屉 5 页签且下钻已关（单层） |
| E2 分布交互 | PASS | `>5% total=141`；栏宽 `109,99,99,50,50,99,99,109`；点柱→区间抽屉（QA 截图真实）；空集 `total=0`；`sample=1 sampled=true items=20`，step=260 均匀抽样逐位复现 |
| E3 澄清口径 | PASS（挂账不判 FAIL） | 共用 `/api/market/stocks` 参数族 asof/prev 一致；`grep 横线视图\|成分切换\|矩阵页 web/src/` 零命中，无臆造 |
| E4 缺失不填空 | PASS | prev 缺失剔除库内复算=1；空集不放行；降级标注「样本不足 · 仅供参考（非该区间全集）」；无 0 填充 |
| E5 构建/取证/回归 | PASS | `BUILD_EXIT=0`；interaction 13/13 console=0；086R 80 OK/0 BAD；11 件取证非零；本 QA 已自落 DONE |

**功能缺陷**：无阻断级缺陷。

---

## 二、红线与约束（独立复核）

**派单 §三 必做四项**
1. **只读性**：通过（API 前后 PROD md5 未变 `2bfe5705…`；`mode=ro` + `query_only=ON` 源码与探针双证）。
2. **口径复算**：通过（993/141/0/prev 剔除 1 全部独立复现）。
3. **降级真实性**：通过（全池均匀抽样 step=260 逐位复现，标「样本不足 · 仅供参考（非该区间全集）」，无 mock 正确值）。
4. **红线**：通过（KPI 措辞未提前量化；未加未定义的「P_sample」指标；既有红线段/阈规则未改，`git diff` 新增行仅见「禁 0/示意值」注释）。

**红线逐条（R1–R12 + R11.1）**：R1 通过（禁造数）/ R2 通过（N/A，无回测滑点配置改动）/ R3 通过（N/A）/ R4 通过（未动 `indicators/`）/ R5 通过（N/A）/ R6 通过（N/A）/ R7 通过（取证齐全可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 17:43 > 派单 17:28:27）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀正确）。**红线触碰：0 条。**
**约束逐条 C1–C8**：全部符合。**约束违反：0 条。**

**数据抽查**：QA 库内只读复算 5219/993/141/1 + 抽样 step 260 + 前后 md5（6+ 项），未发现填充/插值/造数。
**指标抽查**：新增 `avg_pct/sum_amount/rank` 为既有收盘数据的呈现层聚合，非新指标口径；未动 `src/indicators/`、`src/factors/`。
**口径校验抽查**：KPI 卡（993）与分布桶（>5% 141）与库内独立复算逐项吻合，无口径漂移。

**产品视角评审**：是否符合产品定义：是（KPI 下钻与分布风险视图按派单实现，E3 不可考项未臆造）；业界最佳实现对照：【适配】Ant Design Pro Drawer + 服务端分页（≤200/次）+ 空集降级标注，避免大结果集与静默空图；易用性/可用性：达标（下钻单层不嵌套、误差说明位、降级提示、80 行导航无裁切）。

---

## 结论

**PASS（放行）** —— E1/E2/E4/E5 全过，E3 按派单澄清「共享过滤参数达成 + 不可考项挂账、零臆造」通过，反例/红线全拒，红线 0 触碰、约束 0 违反；口径复算与 API/PM 基线逐项吻合。

**遗留挂账（按派单不判 FAIL）**：
1. 「成分切换 / 横线视图」判据原文不可考，本单不臆测实现、记挂账；后续用户给出原文需另单裁。
2. 涨停/跌停组以 pct ≥9.8%/≤−9.8% 近似，未接专用表（交付遗留 1，口径已注明）。
3. `sample=1` 降级抽样依赖 DS-DE-293 真实采样表到位后替换（交付遗留 3）。

**环境操作登记**：复核前 8788 服务 inactive，QA 拉起 `fusiontrade-web.service`（仅环境准备，未改代码/数据/配置）。
本复核**不代签 PM close**、不改索引/流水；用户视觉确认属结案判据。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ cd web && node evidence_293_kpi.mjs ../data/dsqa263
PASS E1a group=up 分页 … :: total=993
PASS E1b 第 2 页 rank 从 21 起 :: rank=21
PASS E2a 区间 >5% 返回个股 :: total=141
PASS E2b 空集合返回 total=0（不放行空图）
PASS E2c 降级均匀抽样：sampled=true 且返回样例 :: items=20
PASS E1c KPI 卡点击→组合/个股下钻抽屉 :: rows=20
PASS E1f 点行→个股抽屉 5 页签且下钻抽屉已关 :: tabs=5
PASS E2d 分布栏宽随价格区间映射 :: widths=109,99,99,50,50,99,99,109
PASS E4a 空集合降级模板已打包
PASS E5a console/pageerror = 0 :: errors=0
SUMMARY total=13 pass=13 fail=0

$ curl -s 'http://127.0.0.1:8788/api/market/stocks?group=up&limit=20&offset=0' | …
{'asof':'2026-12-09','prev_date':'2026-12-08','total':993,'offset':0,'limit':20,'sampled':False,'verification_status':'未验证 · 仅供研究参考'}
$ … ?label=%3E5%25 … → {'total':141,…}    $ … ?label=不存在 … → {'total':0,…}
$ … ?group=all&sample=1&limit=20 … → {'total':5219,'sampled':True,'items':20,…}

$ .venv/bin/python -c "…只读 URI + PRAGMA query_only=ON 复算…"
ASOF_PREV 2026-12-09 2026-12-08
TOTAL_ROWS 5219 UP 993 LABEL_GT5 141 PREV_MISSING_EXCLUDED 1
QUERY_ONLY 1
SAMPLE_STEP 260 SAMPLE_N 20 SAMPLE_CODES ['sh.600000','sh.600352',…]   # 未排序库序
$ …按成交额排序对齐 API… → first5 ['sz.300308','sh.605117','sh.688268','sz.300094','sh.603178']  # 与 API 逐位一致

$ md5sum data/fusiontrader.db  # API 复跑前后
2bfe5705c132037b8e90a7044e86991a  data/fusiontrader.db   (前)
2bfe5705c132037b8e90a7044e86991a  data/fusiontrader.db   (后)

$ npm run build → BUILD_EXIT=0
$ node evidence_verify_086r.mjs ../data/dsqa263 → OK=80 BAD=0
$ ls data/dsqa263/ → 11 件（build/interaction/nav/截图）；find -size 0 → 0 件

$ grep -rn '横线视图\|成分切换\|矩阵页' web/src/ → 零命中
$ python -c "…dist bundle 子串计数…" → '样本不足 · 仅供参考' 1 / '均匀抽样' 2 / '非该区间全集' 1
```

**QA 改动文件清单**：新增本报告；`orchestrator/v1/sessions/qa/DONE_DS-DEV-293.md`（QA 自落回执）；台账 QA-253 回合；R11 待办卡移入 `state/todo/done/`；`data/dsqa263/` 独立取证。未改代码、未改交付件、未改索引/流水；未 commit/push（归 PM 结案人统一提交）。
