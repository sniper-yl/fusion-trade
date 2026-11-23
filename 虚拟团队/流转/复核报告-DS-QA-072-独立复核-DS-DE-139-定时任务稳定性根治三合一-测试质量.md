# 复核报告 · DS-QA-072 · 独立复核 DS-DE-139 定时任务稳定性根治三合一 · 测试/质量

> **产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
> **单号**：DS-QA-072（PM-479 派·系统线·测试/质量段，任务号照用）；台账回合号 **QA-079**（QA-070~078 均已被占用：QA-070=SL-QA-029、QA-071=DS-QA-070、QA-072~078=PM 在途派发与 QA-078=DS-QA-071，按只增不复用自取 079，双轨注记；撞号按规则报 PM）
> **复核对象**：`交付-DS-DE-139-定时任务稳定性根治三合一-数据工程.md`（10:07）+ `src/gateway_discover.py`（09:59）+ `scripts/dsde116_live_sampler.py`（09:59）+ `scripts/dsde122_monthly_spotcheck.py`（10:00）+ `tests/test_dsde139_exit_code.py`（10:01）+ `data/dsde139/blockC_rootcause_evidence.json`（10:09）
> **复核单**：`复核单-DS-QA-072-独立复核-DS-DE-139-定时任务稳定性根治三合一-测试质量.md`（2026-11-23 10:15）
> **复核执行**：2026-11-23 11:0x~11:2x，本会话独立执行，全程只读（mode=ro）

## 总评：**FAIL**

**核心卡点 C-1 确认：块 A「会话内端口自动同步」未真成立，按复核单「据实定级、不得因其他块 PASS 而整体 PASS」定为 FAIL。**

1. **PM 疑点复现实锤**：`CODEBUDDY_MCP_CONFIG` 环境变量存在（本会话实测 7310 字符），调 `discover_gateway('mcp','neodata')` 与 `load_connector_config('neodata')` **均落 `config_file`**，未命中第一级 env。
2. **根因查明＝环境键名与代码期望不匹配，非 env 分支逻辑缺陷**：环境变量 `mcpServers` 键集合实测为 `browser / connector-proxy / sheetagent / weixinpay`，**没有 `neodata`（更无 `mcp`）键**，真实网关藏在 `connector-proxy` 键下（127.0.0.1:11583）；而代码 L61 硬查 `cfg["mcpServers"][server_name]`。构造含 `neodata` 键的假 env 复测，env 分支立即正确命中——**代码分支写对，当前真实环境永远落空**。当前能用纯属 config 文件端口恰好正确（11583）的假象，会话重启端口漂移后三级机制将全部失效，本单要根治的 WinError 10061 会原样复发。
3. **端口扫描分支两层硬伤**：①真实网关端口 **11583 不在扫描范围 49152-65535 内**，结构上永远发现不了；②对真实网关探测返回 **401**（需认证头），而扫描探测用空 headers，即使扫到也命中不了；③TCP 扫描实测 **25.5s**，远超代码 docstring 声称的 <5s。
4. **网关本身可达**（带真实认证头 POST /mcp tools/list → HTTP 200）——问题纯粹在发现机制，非网关挂掉。
5. **块 C 证据中「DS-DE-138 首跑 3 行写入」不得采信为已证事实**：实时库只读实查 11-23 daily 零行（与 DS-QA-071 FAIL 结论一致），该引用随 DE-138 返工一并更正。

块 B（C-3）、脚本改造（C-2）、零写库与红线（C-5）、R11 三机械（C-6）独立复算均成立，但核心卡点失实，整体不满足放行条件。

---

## 一、执行摘要

| # | 关注点 | 判定 | 关键证据 |
|---|---|---|---|
| C-1 | 动态发现三级机制真实性（核心） | ❌ **不成立** | env 键名不匹配（真实键=connector-proxy，无 neodata/mcp 键）→ env 永远落空；端口扫描范围不含 11583 + 探测无认证头 + 耗时 25.5s；最终落 config_file，当前可用纯属端口巧合 |
| C-2 | 脚本改造落地与 R7 | ✅ 成立 | 三脚本改调 `load_connector_config`（dsde116/dsde122/slde091），config 未删、indicators 未碰、数据源口径未动 |
| C-3 | 块 B 退出码语义修正 | ✅ 成立 | 单测 3/3 PASS；周末分支 exit 0+run_ 日志+SKIP；真故障子进程实测 exit=1+error_ 留痕；周六 False 直调验证 |
| C-4 | 块 C 根因证据链 | ⚠️ 部分成立 | 降级事件链 7 条与实际文件逐条吻合；11-20 2728 行/11-23 0 行实查吻合；**「DE-138 首跑 3 行」与实库矛盾不采信**；处置边界未越界 |
| C-5 | 零写库 + 红线边界 | ✅ 成立 | 生产库 md5 `4c316448…` 复算未变；禁语命中均为「禁写」声明本身；网关端口 11583 与当前会话一致 |
| C-6 | R11 三机械校验 | ✅ 成立 | 首屏署名在；报告 mtime 晚于复核单；取证全部落 `data/dsqa072/` 可复跑 |

## 二、C-1~C-6 逐项证据（独立复算，不采信交付件自述）

### C-1 动态发现三级机制真实性（核心）——❌ 不成立

**（a）PM 疑点复现（留档 `qa_gateway_probe.json`）：**

| 调用 | source | url_hostport | 耗时 |
|---|---|---|---|
| `discover_gateway('mcp','neodata')`（PM 同款调用） | **config_file** | 127.0.0.1:11583 | 26.8s |
| `load_connector_config('neodata')` | **config_file** | 127.0.0.1:11583 | 26.6s |

与 PM 粗评完全一致：环境变量存在却落 config_file 回退，未命中 env 第一级。

**（b）根因定位＝环境键名与代码期望不匹配（非代码分支缺陷）：**

- 本会话 `CODEBUDDY_MCP_CONFIG` 实测：长度 7310，`mcpServers` 键集合 = `browser / connector-proxy / sheetagent / weixinpay`，**无 `neodata`、无 `mcp`**。真实网关在 `connector-proxy` 键下（`127.0.0.1:11583`，带 Authorization + X-WorkBuddy-MCP-Context 头）。
- 代码 L61 为 `cfg.get("mcpServers", {}).get(server_name, {})`——server_name='mcp'/'neodata' 均不在键集合中 → url=None → 静默落第二级。**env 分支在当前真实环境永远落空**。
- **代码逻辑本身写对（留档 `qa_env_branch_probe.json`）**：构造含 `mcpServers.neodata` 键的假 env 复测，`discover_gateway('neodata','neodata')` 立即返回 `source=env_CODEBUDDY_MCP_CONFIG` 且 url 正确。**缺陷是环境键名与代码期望的 server_name 不匹配，交付件未做键名适配、未登记此事实**。
- **判定**：块 A「会话内端口自动同步」**未真成立**。当前 config 端口（11583）恰好等于当前会话网关端口，故回退路径看起来「能用」——这是巧合假象；会话重启端口漂移后，env 永远落空、扫描发现不了、config 过期，WinError 10061 原样复发。派单块 A 的验收硬口径「换到全新会话端口后无需人工改 config 即可正常取数」**未达成**（无证据链支撑 before/after 验收）。

**（c）端口扫描分支两层硬伤（留档 `qa_scan_probe.json`）：**

- 扫描范围 `49152-65535` 为 Windows 动态端口段，**真实网关端口 11583 不在范围内，结构上永远发现不了**；
- TCP connect 筛到 14 个开放端口（49664~55163，均非 MCP 网关，探测全部 401/404/超时/连接重置），**对真实网关 11583 探测返回 401**（需认证头）——扫描探测用空 headers，即使扫到该端口也命中不了；
- TCP 扫描实测 **25.5s**，远超代码 docstring「并发扫描 <5s」的声称，交付件亦引用该声称，**失实**。

**（d）网关本身可达（留档 `qa_gateway_reach_stdout.txt`）**：用环境变量 `connector-proxy` 的真实认证头 POST `127.0.0.1:11583/mcp` tools/list → **HTTP 200**，返回正常 JSON-RPC 工具清单。**问题纯粹在发现机制，非网关挂掉、非网络断**。

**（e）config 回退分支 R7 保留**：`config/neodata_connector.json`、`config/ifind_connector.json` 均在位（端口 11583），未删、未换源，R7 守住。**但 R7 守住≠块 A 根治成立**——三级机制中前两级在真实环境均失效，实际只有第三级在工作。

### C-2 脚本改造落地与 R7——✅ 成立

- grep 核实：`scripts/dsde116_live_sampler.py` L60-61（`load_cfg()` 改调 `load_connector_config("neodata")`）、`scripts/dsde122_monthly_spotcheck.py` L51-52（`load_ifind_creds()` 改调 `load_connector_config("ifind")`）均落地，另 `scripts/slde091_as_of.py` L56-57 亦改调（交付件未列，属补充落地，非违规）。
- 原 config 读取保留为回退：`gateway_discover.py` 第三级即 config 文件回退，两 config 文件在位未删，R7 守住。
- **indicators 未碰**：`src/indicators/` 目录 mtime 10:31~10:32 系 DS-DEV-013（因子权重引擎）产物，晚于本单代码（09:59~10:01），非本单所为，本单未触碰。
- **数据源口径未动**：`neo_call`/`ifind_call` 的请求构造与解析逻辑未改（仅网关地址获取方式改变），未删接口位、未改既有交付/裁定原文。

### C-3 块 B 退出码语义修正（核心）——✅ 成立

- **独立复跑**：`FT_TEST_DB=data/fusiontrader_slim.db pytest tests/test_dsde139_exit_code.py -v` → **3 passed in 0.57s**（留档 `pytest_run.txt`），与交付件声称一致。
- **周末分支代码坐实**（dsde122 L229-241）：`not ok_td` 且无 `--ignore-trading-day` 时 → 写 `run_<ts>.json`（kind=SKIP_NOT_TRADING_DAY、exit_code=0，**非 error_**）+ 打印 `SKIP(NOT_TRADING_DAY) 正常跳过` + `sys.exit(0)`；不再调 `fail("NOT_TRADING_DAY")`。
- **fail() 真故障用途未删（R7）**：L211-217 `fail()` 定义在位、内部 `sys.exit(1)` 在位；**真故障场景子进程实测（留档 `qa_exit_code_probe.json`）**：以真实源码片段执行 `fail()` → **退出码=1** 且落 `error_*.json` 留痕。
- **is_trading_day 直调加测**：周六（2026-11-22）→ `(False, 'weekend')`；周一（2026-11-23）→ `(True, 'WARN_trade_calendar_row_missing')`，与单测及交付件声称一致。

### C-4 块 C 根因证据链——⚠️ 部分成立

**（a）降级事件链核验（实际文件 vs 证据 JSON）：**

- `data/rt_poll_log/` 下实存 7 个降级文件：11-22 五条（17:54:57/17:56:14/17:56:28/17:57:01/17:57:21）+ 11-23 两条（09:25:12/09:58:35），`from_state=L1_DEGRADED → to_state=L2_POST_CLOSE`、reason「分钟级轮询亦不可用，回退盘后」——**与证据 JSON 的 7 条事件链逐条吻合**（时间、状态、原因全一致）。
- **路径描述不精确**：交付件与证据 JSON 均未写明降级日志实际落 `data/rt_poll_log/` 子目录，只写「`data/` 下 degrade_*.json」——内容真实、路径表述不精确，记为表述瑕疵非内容失实。

**（b）写入切片核验（实时库只读实查，留档 `qa_exit_code_probe.json`）：**

| 时段 | 证据 JSON 声称 | 实库实查（store_sys_realtime.db mode=ro） |
|---|---|---|
| 11-20 收盘 r5_neodata | 2728 行 | **2728 行**（max_trade_date=2026-11-20）✅ |
| 11-23 盘中 rt_poll | 0 行 | **0 行**（rows_1123=0）✅ |
| 11-23 盘中 DS-DE-138 首跑 tencent | 3 行（09:51:36） | **0 行** ❌ |

- **「DS-DE-138 首跑 3 行写入」不得采信为已证事实**：实时库实查 11-23 当日 daily 零行，与 DS-QA-071 复核 FAIL（证据 JSON 系手工构造、写入未落库）结论一致。块 C 证据 JSON 的 `write_records.2026-11-23_dsde138_firstrun_tencent=3` 及 root_cause.fix_applied 中「wrote 15 rows」引用随之失实，**随 DE-138 返工一并更正，本复核不作为已证事实采信**（按复核单 C-4 明确要求）。

**（c）根因方向与处置边界**：
- 根因方向（代理池新浪源不可达→降级链→written=0；腾讯直连可达但 rt_poll 未用）与 PM 上轮端点探测（腾讯 qt/ifzq、新浪直连 HTTP 200 佐证环境网络正常）方向可采信；本复核另以真实认证头实测网关 HTTP 200，排除「网关挂掉」假设。
- **处置边界确认**：交付件明确「rt_realtime_poll.py 改用腾讯直连属业务写入逻辑变更，纳入 #363 DS-DE-138 R11 复核范围，不重复改」，本单代码清单不含 rt_realtime_poll.py，**未越界改写入逻辑**，符合派单块 C「能修则修、需跨单如实登记」。

### C-5 零写库 + 红线边界——✅ 成立

- **生产库 md5 复算**（留档 `qa_gateway_probe.json`）：`4c3164482ca10697ed6edaf883afd650`，与锚点一致，**零写核心表坐实**。
- **禁语 grep**：交付件+三脚本+证据 JSON 中「双源交叉验证通过」两处命中均为**「禁写『双源交叉验证通过』」的声明本身**（dsde122 L8 注释、L316 措辞），无违禁主张，PM-088 守住。
- **网关端口一致性**：config 文件与环境变量 connector-proxy 的 url 均为 `127.0.0.1:11583`，与当前会话端口一致（PM-473 止血口径）。
- 未判 gate(0/23)、未触 OOS、未升 admission、未起子代理、未改索引主表、未实际改计划任务设置（归 DS-DE-142）。

### C-6 R11 三机械校验——✅ 成立

- 首屏署名「测试/质量（真独立会话）」在位；报告 mtime 晚于复核单（10:15）；
- 取证全部落 `data/dsqa072/` 且可复跑：`pytest_run.txt`（单测）、`qa_gateway_probe.py/json`（md5+env 结构+实调）、`qa_scan_probe.py/json`（扫描根因）、`qa_env_branch_probe.py/json`（env 分支判定）、`qa_gateway_reach_stdout.txt`（网关可达）、`qa_exit_code_probe.py/json`（exit code 场景+实时库核查）、`qa_sql` 类 grep 记录。

---

## 三、问题定性与归属建议

| # | 问题 | 定性 | 归属与处置建议 |
|---|---|---|---|
| 1 | env 键名与代码期望 server_name 不匹配，块 A「会话内端口自动同步」未真成立 | **核心缺陷（FAIL 根因）** | 数据工程返工：env 分支须适配真实键名（如以 connector-proxy 为候选或遍历 mcpServers 全部键做探测），或代码支持键名映射表；补齐「换端口后无需改 config 取数」的 before/after 验收证据链 |
| 2 | 端口扫描范围 49152-65535 不含真实网关端口 11583；探测无认证头（真实网关 401） | **核心缺陷（扫描分支结构性失效）** | 数据工程返工：扫描范围/策略调整（如优先探测 config 已知端口段或放宽范围），探测须带认证头或接受 401 作为候选命中条件 |
| 3 | 扫描耗时 25.5s 远超声称 <5s | 交付件表述失实 | 数据工程返工：优化扫描（分批/降超时/先探测高概率端口），更正声称 |
| 4 | 块 C 证据引用「DE-138 首跑 3 行」与实库矛盾 | 引用失实（非本单根因，随 DE-138 返工） | 随 DS-DE-138 返工一并更正块 C 证据 JSON 与交付件引用；本复核不采信为已证事实 |
| 5 | 降级日志路径表述不精确（实际在 rt_poll_log/ 子目录） | 表述瑕疵 | 数据工程在返工交付件中补明路径 |

## 四、边界声明

- 本复核只读：SQL 全部 mode=ro，生产库 md5 复算未变，实时库只读核查未写入；真故障场景测试在 `data/dsqa072/_tmp_fail_work/` 隔离目录留痕，未污染业务目录。
- 未改代码/单测/配置/交付件/既有报告原文（R7）；未造数（R1）。
- 未判 gate(0/23)、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表、未实际改计划任务设置。
- **本复核不构成守门人 admitted 裁定；块 A 返工后须重新走 R11 独立复核，块 C 修复（rt_poll 改腾讯直连）仍归 #363 DS-DE-138 复核范围。**

---

*测试/质量（真独立会话）· 2026-11-23 · DS-QA-072（回合 QA-079）独立复核 DS-DE-139 定时任务稳定性根治三合一 · 总评 FAIL · 取证 data/dsqa072/*
