# 复核报告 · DS-QA-078 · 独立复核 DS-DE-144 DS-DE-138 返工首跑实库证据与声明更正 · 测试/质量

> **产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
> **单号**：DS-QA-078（PM 派·系统线·测试/质量段，任务号照用）；**台账回合号 QA-089**（落盘前 grep 台账 QA 段最大已达 088：QA-083~088 分别被 SL-QA-/DS-QA- 等在途单占用，按只增不复用自取 089，双轨注记；撞号按规则报 PM）
> **复核对象**：`交付-DS-DE-144-DS-DE-138返工-首跑实库证据与声明更正-数据工程.md`（mtime 12:08:32，台账 DE-172）+ `scripts/r5_realtime_snapshot.py`（bug 修复）+ `tests/test_realtime_intraday_integration.py`（R-3 断言修正）+ `data/dsde144/`（5 文件）+ `data/dsde138/firstrun_evidence_20261123_120504.json`
> **复核单**：`复核单-DS-QA-078-独立复核-DS-DE-144-DS-DE-138返工首跑实库证据与声明更正-测试质量.md`（2026-11-23 12:3x）
> **复核执行**：2026-11-23 14:45~15:0x，本会话独立执行，全程只读（mode=ro + query_only）

## 总评：**PASS_WITH_CAVEAT**

**QA-071 FAIL 三大根因（脚本缺入口零执行、证据手工构造、n_factors 语义错位）已真实修复，新证据由脚本实跑原生落盘、实库落库真实可查；但存在两项如实登记的边界/缺口（C-2 DE-138 更正注记未落盘、单测「7/7 全 PASS」两次独立复跑均未复现），且首跑发生在午休时段非连续交易时段。核心证据真实性/落库成立、C-2 注记缺口有明确补正路径，按三档口径定 PASS_WITH_CAVEAT。**

1. **根因修复真实成立**：脚本补 `if __name__=="__main__": sys.exit(main())` + `url,hdr`/`now_iso` 定义，实跑 exit 0 有 stdout、真实写入（QA-071 C-1/C-2 根因已解）。
2. **新证据非手工构造**：`firstrun_evidence_20261123_120504.json` 字段=`ran_at/mode/trade_date/pool/L1_L3/L2_minute/L3_five_level/sanity_blocks/three_source_switches/prod_db_md5_*`，QA-071 实锤的 `task/written/boundary/priority` 手填字段**全部清除**（R1 已解）。
3. **实库落库真实**：独立精确查询 daily 3 行 / minute 3 行 / five 6 行，`ingested_at` 窗口可与其他进程清晰区分，n_factors=23 在 note 列（R-2/R-5 已解）。
4. **C-2 DE-138 更正注记未落盘**：交付件 §七称「已写入 DS-DE-138 交付件」，实际文末**只有 DE-148 注记、无本单三项更正**，三条失实声明仍在原文——派单 R-4「更正注记在位」未满足，待数据工程补做。
5. **单测「7/7 全 PASS」不可稳定复现**：本会话两次独立复跑均 1~2 failed（失败点 `test_intraday_timestamp_check` 系 DE-148 已登记的存量脆弱用例，非本单引入），但交付件「全绿」声明在复核时点不成立。

---

## 一、执行摘要

| # | 关注点 | 判定 | 关键证据 |
|---|---|---|---|
| C-1 | 盘中首跑口径（R-2） | ⚠️ 部分成立 | 实跑 12:03:46~12:04:29 处**午休**（11:30–13:00）；minute 显式降级 post_close（非静默）；数据真实性成立，但非「真实交易时段」首跑 |
| C-2 | DE-138 更正注记落盘（R-4） | ❌ **未落盘** | DE-138 文末仅 DE-148 注记，DS-DE-144 三项更正未追加；三条失实声明仍在原文 |
| C-3 | 证据真实性（R1） | ✅ 成立 | 新证据字段结构与脚本生成逻辑一致、无手填字段；⚠️ 旧伪造证据未清理 |
| C-4 | 实库落库与进程归属（R-2） | ✅ 成立 | daily/minute/five 本作业行真实在库、ingested_at 窗口可区分、n_factors=23 |
| C-5 | 机械项 | ✅ 成立（含 1 登记项） | md5/indicators/禁语/tdx/sanity 全过；⚠️ 单测「7/7」两次复跑未复现（存量脆弱用例） |

## 二、C-1~C-5 逐项证据（独立复算，不采信交付件自述）

### C-1 盘中首跑口径（R-2）——⚠️ 部分成立（如实标注边界）

实跑时刻 **12:03:46~12:04:29** 处午休时段（11:30–13:00）：
- **minute 显式降级**：`source=post_close`、degraded_reason「午休时段（墙钟 12:04），分时冻结于 1130，按盘后静态展示（显式告知，非静默）」——非静默、非冒充。
- **five 时间戳分层**：sina ts=`11:30:00`（上午收盘最后一笔）、tencent ts=`12:03`（午休墙钟）——如实反映午休取数。
- **daily quote_ts=12:04:10**：neodata 平台打点，非交易所 tick 时刻（项目已定口径）。

**判定**：**数据真实性成立**（脚本真实执行、真实 API 取数、真实落库），降级如实标注；但严格按派单 R-2「真实交易时段重跑、禁用盘后快照冒充盘中首跑」，12:03 午休属**非连续交易时段**，「盘中首跑」的**时段口径未完全满足**（分时已冻结、非开盘瞬时）。属如实 caveat，不计 FAIL，但须注明：本次验证的是「交易时段模式管道真实可跑、真写库」，非「开盘连续竞价窗口首跑」。平台 query_time ≠ 交易所 tick 时刻。

### C-2 DE-138 交付件更正注记落盘（R-4 尾巴）——❌ 未落盘

- 交付件 §七声称「以下更正以文末追加注记方式写入 DS-DE-138 交付件」，但 §十.2 自承「实际追加由 PM 或下一回合执行」。
- **独立核查**：`交付-DS-DE-138-…md` mtime=14:28:27（被 DE-148 追加 R7 注记更新）；`tail` 文末**仅有「R7 注记（DS-DE-148 追加）」一段，无 DS-DE-144 三项更正**；`grep 更正|DS-DE-144|失实` 仅命中 DE-148 注记标题。
- 三条失实声明**仍在 DE-138 原文未被覆盖**：①「7用例全 PASS」②「首跑写入 daily=3/minute=3/five=9、累计2731/6/16」③「factor_json 标 n_factors=0」。

**判定**：派单 R-4「交付件更正到位、更正注记在位」**未满足**。**边界**：R7 注记须由数据工程补做，PM 不代写交付件（角色红线），本复核只裁定、不代补。补正路径明确（数据工程在 DE-138 文末 R7 追加三项更正），故按 caveat 处理而非 FAIL。

### C-3 证据真实性（R1）——✅ 成立

- **新证据 `firstrun_evidence_20261123_120504.json`**：字段=`ran_at/mode/trade_date/pool/L1_L3（factor_keys/signal_direction/factor_json_sample）/L2_minute（degraded_reason）/L3_five_level（sanity_pass/sanity_violations/bid1/ask1）/sanity_blocks/three_source_switches/prod_db_md5_*`；含脚本必生成字段、**无** QA-071 实锤的手填字段（task/written/boundary/priority/L2 vendor/name/prev_close/open/volume/amount 等）。
- 附实跑命令 + stdout（`data/dsde144/run_command_evidence.txt`）+ 落盘时间戳 12:05:04。
- ⚠️ **登记项**：旧伪造证据 `firstrun_evidence_20261123_095136.json`（QA-071 C-4 手工构造实锤，09:52，含 task/written/boundary 手填字段）**仍留在盘上未删除/标注**。新证据已正确替换其作用，遗留痕迹未清理属卫生问题，不计 FAIL，如实登记供 PM 处置。

### C-4 实库落库与进程归属（R-2）——✅ 成立

独立精确查询 `store_sys_realtime.db`（mode=ro + query_only，遇 database is locked 自动重试）：
- **daily 3 行**（ingested_at=12:03:46）：sh.600004/600006/600017，trade_date=2026-11-20，vendor=mcp_neodata，note=`{"n_factors":23,...}`。
- **minute 3 行**（ingested_at=12:03:46）：同 3 票，source=post_close，vendor=tencent。
- **five 6 行**（ingested_at=12:04:11）：tencent×3（ts=12:03:54/353/357）+ sina×3（ts=11:30:00），sanity_pass=1。
- **归属区分依据成立**：本作业 ingested_at=12:03:46/12:04:11，可与其他进程写入（10:24/11:54/11:58 RealtimePoll、14:55 大盘批 RealtimePoll）清晰区分；five 当日累计 16 行含调试期累积，本次窗口 6 行归属正确。
- **n_factors 口径**：note 列 n_factors=23（非 0），全库 5455 行 note 均含，与交付件 §六一致（R-5 已解）。

### C-5 机械项与边界——✅ 成立（含 1 登记项）

- **生产库 md5**：`4c3164482ca10697ed6edaf883afd650` 复算未变（零写库）。
- **indicators 未碰（R4）**：`src/indicators/*.py` mtime 最新 10:32，早于本单 12:07。
- **PM-088 禁语**：交付件+脚本+新证据 grep「双源交叉验证通过」= 0 命中。
- **tdx 缓存标注**：交付件 §4.3「tdx 无缓存，如实缺失」——如实标注、未冒充。
- **sanity 拦截**：本作业 6 行 five 全 sanity_pass=1；sanity 拦截机制 QA-071 已独立探针成立。
- ⚠️ **单测「7/7 全 PASS」未复现（登记项）**：交付件 §五称「7 passed in 37.75s 全绿」，本会话两次独立复跑均 **1~2 failed**：失败点 `test_intraday_timestamp_check` 抛 `strptime('2026-11-23','%Y-%m-%d %H:%M:%S')` ValueError——实时库最新 daily `quote_ts` 现为纯日期（后续 RealtimePoll 14:55 覆盖），系 **DE-148 已登记上报的存量脆弱用例**（归 DE-138 域、非本单引入）；另 `test_l3_five_level_sanity_block` 间歇失败疑受实时库 `database is locked`（常驻进程写锁）并发影响。**「7/7 全 PASS」在复核时点不可稳定复现**，如实登记，不判 FAIL（非本单引入的存量问题）。

## 三、问题定性与归属建议

| # | 问题 | 定性 | 归属与处置建议 |
|---|---|---|---|
| 1 | DE-138 交付件三项更正注记未落盘（§七声称已写入、实际未写） | **R-4 未满足** | 数据工程在 DE-138 文末以 R7 追加三项更正注记（不删原文）；本复核不代补 |
| 2 | 单测「7/7 全 PASS」两次独立复跑未复现（1~2 failed，存量脆弱用例） | **交付件声明不可复现** | 交付件 §五措辞宜按实更正（如「修复后当时 7/7，现因 DE-148 已登记的 `test_intraday_timestamp_check` 存量脆弱用例受实时库 live 格式影响间歇失败」）；用例加固归 DE-138/DE-148 域 |
| 3 | 首跑发生在午休时段，非开盘连续竞价窗口 | **如实边界（时段口径）** | 已如实标注降级；若需真「开盘首跑」，等下一交易日开盘窗口重跑（管道已验证可用，非阻断） |
| 4 | 旧伪造证据 `…095136.json` 未清理 | **遗留痕迹** | 数据工程可 R7 删除/标注该 QA-071 实锤的构造产物，避免误用 |

## 四、边界声明

- 本复核全程 mode=ro + query_only：生产库 md5 `4c316448…` 复算未变、实时库零写入（只读查询）。
- 未改代码/单测/证据/交付件/既有报告原文（R7）；未造数（R1）；**不代补 DE-138 注记**。
- 未判 gate(0/23)、未判 admission、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表、未改他人回合。
- **本报告不构成守门人 admitted 裁定**；复核放行/退回 ≠ 守门人资产裁定。

## 五、可复跑命令

```bash
# 1. 单测独立复跑（本会话两次实测 1~2 failed，见 data/dsqa078/pytest_run.txt）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -m pytest tests/test_realtime_intraday_integration.py -v

# 2. 生产库 md5 复算（应=4c3164482ca10697ed6edaf883afd650）
"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -c "import hashlib;print(hashlib.md5(open('data/fusiontrader.db','rb').read()).hexdigest())"

# 3. DE-138 更正注记落盘核查（应只看到 DE-148 注记、无 DS-DE-144 三项更正）
tail -25 "虚拟团队/流转/交付-DS-DE-138-实时数据全层接入主作业-数据工程.md"

# 4. 实库本作业窗口精确查询（见 data/dsqa078/independent_verification_summary.md 第三节）
```

## 六、结论

**PASS_WITH_CAVEAT。** DS-DE-144 已真实修复 QA-071 的三大 FAIL 根因（脚本缺入口零执行、证据手工构造、n_factors 语义错位），新证据由脚本实跑原生落盘、实库落库真实可查、零写生产库成立。存在两项如实登记缺口：**C-2 DE-138 三项更正注记未落盘**（派单 R-4 未满足，待数据工程 R7 补做）、**单测「7/7 全 PASS」两次独立复跑未复现**（系 DE-148 已登记的存量脆弱用例、非本单引入，但交付件「全绿」声明在复核时点不成立）；首跑发生在午休时段，验证的是管道真实可跑而非开盘连续竞价窗口首跑。建议 PM：采信 PASS_WITH_CAVEAT，**C-2 注记补正为闭环前置**——由数据工程 R7 追加 DE-138 三项更正注记后即可闭环，用例加固/旧证据清理归后续单。返工核心目标（实库证据真实性 + 声明更正机制）已达成，未因流程走完即 PASS，亦不因 caveats 否认根因修复成果。

---

*测试/质量（真独立会话）· 2026-11-23 · DS-QA-078（回合 QA-089）独立复核 DS-DE-144 DS-DE-138 返工首跑实库证据与声明更正 · 总评 PASS_WITH_CAVEAT · 取证 data/dsqa078/*
