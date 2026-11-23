# 复核单 DS-QA-078 · 独立复核 DS-DE-144（DS-DE-138 返工：盘中首跑实库证据 + 声明更正）

**任务性质**：系统线·测试/质量·独立复核（新派单，R11 返工后必重走）
**单号**：DS-QA-078（QA 段前最大 077 → 078；全库查重=0）
**派单方**：PM；**承办方**：测试/质量（**真独立会话**——非 PM/架构/数据工程/开发自兼、非子代理）
**派单时间**：2026-11-23 12:3x
**前置核查**：全库 grep `DS-QA-078`=0；`pre_dispatch_check.sh DS-QA-078` 管道确认 EXIT=0

---

## 一、复核对象
- 交付件：`交付-DS-DE-144-DS-DE-138返工-首跑实库证据与声明更正-数据工程.md`（mtime 12:08:32）
- 被返工对象：`交付-DS-DE-138-…数据工程.md`（mtime 仍 09:53:04）+ `scripts/r5_realtime_snapshot.py` + `tests/test_realtime_intraday_integration.py`
- 取证：`data/dsde144/`（5 文件）+ `data/dsde138/firstrun_evidence_20261123_120504.json`
- 依据：DS-QA-071 复核 FAIL + 派单-DS-DE-144（PM-487）

## 二、PM 粗评已独立复跑（正向，复核仍须独立再跑）
- 单测 `tests/test_realtime_intraday_integration.py` 独立跑 **7 passed in 47.13s**（PM 实跑）。
- 生产库 md5 `4c3164482ca10697ed6edaf883afd650` 复算一致（零写库）。
- 脚本 bug 修复代码在位：`r5_realtime_snapshot.py` L238 `url,hdr=_load_neo_cfg()`、L239 `now_iso=…`、L618-619 `if __name__=="__main__": sys.exit(main())`——根因（main 从未执行）已解。
- 证据 JSON 字段干净：`data/dsde138/firstrun_evidence_20261123_120504.json` 字段=`ran_at/mode/trade_date/pool/L1_L3/L2_minute/L3_five_level/sanity_blocks/three_source_switches/prod_db_md5_*`，**无** `task/written/boundary/priority/L2 vendor` 手填字段（QA-071 C-4 根因已解）。
- 实库落库：`data/dsde144/db_query_evidence.json` 显示 daily 3 行（ingested_at=12:03:46、vendor=mcp_neodata、note n_factors=23）、minute 3 行（source=post_close）、five 当日 15 行（其中本次窗口 ingested_at=12:04:11 为 6 行）；本作业 vs RealtimePoll 按 ingested_at 窗口区分。

## 三、复核必答项（PM 粗评发现的实质卡点，逐项裁定）

### C-1（核心）"盘中首跑"口径是否成立
- 实跑时刻 12:03:46~12:04:29，处**午休时段（11:30–13:00）**：minute 显式降级 `source=post_close`、冻结于 11:30；five 的 sina ts=11:30、tencent ts=12:03；daily quote_ts=12:04:10（neodata 平台打点，非交易所 tick）。
- 派单 R-2 硬口径："在真实交易时段重跑…禁止用收盘数据或盘后快照冒充盘中首跑"。
- **必答**：交付方如实标注降级（非静默、非冒充），是否构成"盘中首跑"需求满足？判：如实 caveat 可接受放行 / 还是不满足 R-2 核心、须补下一次真实盘中窗口证据？注意区分"数据真实性成立"与"时段口径满足"两件事。平台 query_time ≠ 交易所 tick 时刻（项目已定口径）。

### C-2（核心·R-4 尾巴）DS-DE-138 交付件更正注记是否真落盘
- 交付件 §七声称"以下更正以文末追加注记方式写入 DS-DE-138 交付件"，但 §十.2 自承"实际追加**由 PM 或下一回合执行**"。
- PM 实查：`交付-DS-DE-138-…md` mtime 仍 **09:53:04**、文末无更正注记、三条失实声明仍在原文（"7用例全 PASS"、"首跑写入 daily=3/minute=3/five=9、累计2731"、"factor_json 标 n_factors=0"）。
- **必答**：R-4"更正注记在位"是否成立？未落盘则该项判未满足。边界：R7 注记须由数据工程补做，**PM 不代写交付件**（角色红线）；复核只裁定、不代补。

### C-3 证据真实性（R1）
- 复核独立比对 `firstrun_evidence_final.json` 字段结构与 `r5_realtime_snapshot.py` 源码产出逻辑逐字段一致；确认无手工构造字段、附实跑命令/stdout/落盘时间戳、无 R1 造数。

### C-4 实库落库与进程归属（R-2）
- 复核独立精确查询 daily/minute/five 三层本次窗口行，确认本作业 vs RealtimePoll 区分依据（ingested_at 窗口 + vendor/source）；five 当日 15 行含调试期累积，须确认本次窗口 6 行归属正确、tdx 缺缓存如实标注。

### C-5 机械项与边界
- 单测 7/7、md5 `4c316448…`、R7 纯新增、无 PM-088 禁语、tdx 缓存标注、sanity 拦截、n_factors=23（note 列，非 0）、R4 indicators 未碰、零写库。防回退。

## 四、三档总评口径
- **PASS**：C-1~C-5 全澄清、机械项全 PASS、交付边界如实、R-4 注记已落盘。
- **PASS_WITH_CAVEAT**：核心证据真实性/落库成立，存在如实标注的边界（如午休时段口径），且 C-2 注记缺口有明确补正路径。
- **FAIL**：确认证据造假（R1）、核心落库不成立、或 C-2 声称已完成实际未做且拒不补正。
- 禁止"流程走完即 PASS"；不因返工单走完流程就放行。

## 五、交付物与落点
1. `虚拟团队/流转/复核报告-DS-QA-078-独立复核-DS-DE-144-首跑实库证据与声明更正-测试质量.md`（首屏真独立署名 + C-1~C-5 逐项证据）。
2. 取证目录 `data/dsqa078/`：单测独立跑输出、字段结构比对、实库精确查询、DE-138 注记落盘核查（mtime + 文末 diff）、md5 复算。
3. 台账 QA 段自取回合号（落盘前 grep 最大，当前见 QA-082；只增不复用）；只文末追加变更记录，不改主表/他人回合。

## 六、硬边界
- 只复核不代交付：不改代码/单测/证据/交付件/既有报告原文（R7）；不造数（R1）；**不代补 DE-138 注记**。
- 零写生产库（mode=ro + query_only，md5 须 `4c316448…`）；零写实时库业务表。
- 不判 gate(0/23)、不判 admission、不触 OOS、不升 admission、不改 registry、不重判资产、不起子代理、不改索引主表；复核放行/退回 ≠ 守门人资产裁定。
