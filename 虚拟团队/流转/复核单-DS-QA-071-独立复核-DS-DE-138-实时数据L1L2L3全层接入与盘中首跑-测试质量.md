# 复核单 · DS-QA-071 · 独立复核 DS-DE-138 实时数据 L1/L2/L3 全层接入主作业 + 交易时段首跑 · 测试/质量

> **单号**：DS-QA-071（系统线·测试/质量段，前最大 QA-070 → 071）
> **任务性质**：R11 独立复核——真独立会话，非 PM/架构/数据工程/开发自兼、非子代理
> **派发回合**：PM-479（台账）
> **复核对象**：`交付-DS-DE-138-实时数据全层接入主作业-数据工程.md`（交付 mtime 11-23 09:53）+ 代码 `scripts/r5_realtime_snapshot.py`、`scripts/dsde136_dryrun.py` + `tests/test_realtime_intraday_integration.py` + `data/dsde138/firstrun_evidence_20261123_095136.json`
> **派单人**：PM（PM-479，粗评发现实质疑点，转独立复核重点核查）

---

## 一、复核背景与 PM 粗评（必读）

PM 已独立复跑关键证据，**粗评结论：暂不放行，须独立复核查清两处实质矛盾后再定 quality 等级**。PM 粗评不是最终判定（R11：复核等级只由测试/质量会话定），但以下问题必须逐项给出结论，禁止"流程走完即 PASS"。

### PM 独立复跑发现（2026-11-23 10:1x，只读）

1. **单测复跑结果 = 1 failed / 6 passed，与交付件"7 用例全 PASS"不符**：
   - 失败用例 `test_l1_l3_daily_snapshot_with_factor_json`（tests 第 85 行）：断言 `realtime_daily_snapshot` 最新 factor_json 含 `n_factors` 键且 >0；实测取到的最新行是 `{"ma_5":8.264,"ma_10":8.174,...}` 真实指标、**无 `n_factors` 键**。
   - 全表统计：`realtime_daily_snapshot` 含 factor_json 共 2728 行，**含 `n_factors` 键 0 行**。
   - 交付件 §六声称"盘中首跑 factor_json 标 n_factors=0"，与"单测要求 n_factors>0"自相矛盾；且实测库里根本没有 n_factors 标记。需查清：首跑写入是否真的落库？证据 JSON 是实测产物还是模拟构造？交付件描述是否失实？

2. **实库写入行数与交付件声明严重不符**：
   - 交付件 §三/§八声明写入后累计：`realtime_daily_snapshot` 2731 行、`realtime_minute_snapshot` 6 行、`realtime_five_level_snapshot` 16 行；首跑新增 daily=3 / minute=3 / five=9。
   - PM 实测（10:1x）：daily **2728 行**（今日 2026-11-23 = **0 行**，`sh.600000`/`sz.000001`/`sh.600519`/`600000` 等任何格式均无记录）；minute **3 行**（今日 3 行在，但 `quote_ts=09:50:02`，非交付件声称的 09:51:36）；five **10 行**（今日首跑 9 行未见，最新 1 行是 `10:12:02` 由 RealtimePoll 写入的 tdx 缓存、quote_ts 空）。
   - 注：实时库 mtime `10:12` 仍在变化（PM 上轮拉起的 RealtimePoll 进程仍活着在写），行数轻微漂移可理解；但**"daily 首跑 3 行缺失、三票完全不在 daily 表"是结构性矛盾**，不是漂移能解释的。

3. **PM 已核实的正向项**：生产库 md5 `4c3164482ca10697ed6edaf883afd650` 前后一致（零写核心表坐实）；交付物 8 项全部在位；派单 mtime `11-22 23:54` < 交付 mtime `11-23 09:53`（正序）；首跑证据 JSON 存在且 mtime `09:52`。

---

## 二、复核关注点（C-1~C-7 逐项核实，C-1/C-2 为核心卡点）

### C-1 单测真实性与"全 PASS"声明（核心，必须给结论）
- **独立跑** `FT_TEST_DB=data/fusiontrader_slim.db C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe -m pytest tests/test_realtime_intraday_integration.py -v`，确认是否真为 1 failed / 6 passed。
- 定位失败根因：是测试断言写错（`n_factors` 语义应为 0）、是首跑写入未落库、还是交付件"7 全 PASS"描述失实。
- 核实其余 6 例是否真覆盖声称场景（L2 写入/跳过依赖首跑先执行，是否存在测试顺序依赖、脱离首跑能否独立通过）。
- 给出明确判定：交付件单测声明是否属实；若不属实，问题性质（表述失实 / 测试缺陷 / 写入未落库）。

### C-2 盘中首跑写入真实性（核心，必须给结论）
- 对照 `data/dsde138/firstrun_evidence_20261123_095136.json` 的 `written`（daily=3/minute=3/five=9、`total_rows` daily=2731/minute=6/five=16）与实时库当前实际，逐层核对。
- 查清 daily 首跑 3 行为何不在库：是否 `upsert` 覆盖、是否写入被回滚、是否证据为模拟/构造（对照 `r5_realtime_snapshot.py` L191 `sqlite3.connect(str(RT_DB))` 写入路径与证据生成逻辑）。
- 查清 factor_json `n_factors` 标记：交付件 §六"标 n_factors=0"是否有代码依据；若证据 JSON 与实库均无此标记，判定交付件 §六是否失实。
- 区分"实时库被 RealtimePoll 持续写入导致的正常漂移"与"首跑写入根本未发生"——给出可复跑证据（按 code + quote_ts 精确查询，不用模糊行数）。

### C-3 代码落地与 R7 合规
- 核实 `scripts/r5_realtime_snapshot.py` 新增 `--intraday-firstrun`/`is_main_board`/L2 分时路径/L3 五档路径均为纯新增，未改现有 L1/L3 写入逻辑、未删接口位。
- 核实 `scripts/dsde136_dryrun.py` 腾讯侧补 `volume_unit="hand"` 未改原数值（R1 不造数，R7 只增）。
- 核实未改 `src/indicators/`、未碰既有交付/裁定原文。

### C-4 零写生产库 + 红线边界
- 独立复算 `data/fusiontrader.db` md5 = `4c3164482ca10697ed6edaf883afd650`（未变）。
- 核实生产库全程 `mode=ro`、仅写 `store_sys_realtime.db`；R1 不造数（sanity 违规不写库、缺档填 0）、R5 单源标注禁双源禁语（PM-088）、N-5 降级不上用户页面（B62-02）。
- 三源优先级（腾讯→新浪→tdx）：tdx 为 11-20 缓存非盘中实时，核实交付件是否如实标注、未冒充盘中实时。

### C-5 盘中时间戳与 sanity 在线拦截
- 核实首跑 L1/L3 timestamp `20261123095200` 为盘中（非收盘快照）；L2 分时点盘中、非收盘。
- 核实 sanity 在线拦截：构造错序 fixture（bid2>bid1）→ sanity_pass=False 不写库、violations 检出、降级落日志；正常档序写库。

### C-6 三必答 + 交付物在位
- 数据口径 / 指标来源（n_factors=0 声明与实库矛盾须在 C-2 一并判定）/ 未成交三声明实质在位。
- 8 项交付物全部在位、mtime 正序。

### C-7 R11 三机械校验（硬条）
- 复核报告首屏标 **"产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）"**。
- 取证可复跑：单测命令、md5 复算、按 code+quote_ts 精确 SQL 查询、grep 检查全部落 `data/dsqa071/`。

---

## 三、三档总评（PASS / PASS_WITH_CAVEAT / FAIL）

逐项定级 + 真实证据，**明确本单质量等级**。C-1/C-2 若确认交付件描述失实或首跑写入未落库，须据实定级（不得因"流程走完"PASS）；若 PM 疑点被证伪（如需环境变量/特定口径才能复现），据实说明并给出 PASS/CAVEAT。

---

## 四、交付物与落点

1. `虚拟团队/流转/复核报告-DS-QA-071-独立复核-DS-DE-138-实时数据全层接入与盘中首跑-测试质量.md`
2. 取证目录 `data/dsqa071/`（独立跑测 + md5 复算 + 精确 SQL 查询 + grep + mock 验证）
3. 台账 QA 段自取回合号（前最大 QA-070 → 071）

---

## 五、硬边界

- 只复核、不代交付、不改交付件/代码原文（R7）；复跑单测只读，不改测试代码来"修绿"。
- **零写生产业务库/实时库业务表**（复核只读；实时库按 `mode=ro` 查）。
- 不改代码、不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表。
- 首屏须标"产出会话：测试/质量（真独立会话）"。

---

> 📌 提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
