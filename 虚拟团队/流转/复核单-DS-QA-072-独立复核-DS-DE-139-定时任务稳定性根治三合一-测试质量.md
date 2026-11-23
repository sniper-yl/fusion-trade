# 复核单 · DS-QA-072 · 独立复核 DS-DE-139 定时任务稳定性根治三合一 · 测试/质量

> **单号**：DS-QA-072（系统线·测试/质量段，前最大 QA-071 → 072）
> **任务性质**：R11 独立复核——真独立会话，非 PM/架构/数据工程/开发自兼、非子代理
> **派发回合**：PM-479（台账）
> **复核对象**：`交付-DS-DE-139-定时任务稳定性根治三合一-数据工程.md`（交付 mtime 11-23 10:07）+ 代码 `src/gateway_discover.py`（新建）、`scripts/dsde116_live_sampler.py`、`scripts/dsde122_monthly_spotcheck.py` + `tests/test_dsde139_exit_code.py` + `data/dsde139/blockC_rootcause_evidence.json`
> **派单人**：PM（PM-479）

---

## 一、复核背景与 PM 粗评（必读）

DS-DE-139 三合一根治单：块 A 网关地址动态发现（解决会话端口漂移）、块 B DSDE122 周末跳过退出码 1→0、块 C RealtimePoll 盘中未写入根因定位。涉及脚本 + config 代码改动，按 R11 必派独立复核。

**PM 已独立复跑的正向项**：
- 生产库 md5 `4c3164482ca10697ed6edaf883afd650` 未变（零写核心表）。
- `tests/test_dsde139_exit_code.py` 独立跑 **3/3 PASS**（0.51s）。
- mtime 正序：派单 `11-23 09:49` < 交付 `11-23 10:07`。
- 交付物 7 项全部在位（`gateway_discover.py`/两脚本/单测/根因证据/交付件）。
- 端点探测（PM 上轮）腾讯 qt/ifzq、新浪 hq.sinajs 直连均 HTTP 200 → 块 C"非网络断、是代理池新浪源不可达"的根因方向可采信。

**PM 粗评：正向项成立，但有一处须独立复核确认的疑点**——PM 在当前 PM 会话（环境变量 `CODEBUDDY_MCP_CONFIG` 存在、长度 19983）下调 `discover_gateway('mcp','neodata')`，返回 `source=config_file`（回退到 config 文件），**未命中第一级 `env_CODEBUDDY_MCP_CONFIG`**。需查清是解析逻辑缺陷还是该环境变量结构不含预期字段——这直接影响块 A"会话内端口自动同步"的核心卖点是否真成立。PM 不自行定性，转独立复核。

---

## 二、复核关注点（C-1~C-6 逐项核实）

### C-1 动态发现三级机制真实性（核心，必须给结论）
- 独立阅读 `src/gateway_discover.py`：`discover_gateway()` 三级顺序（① `CODEBUDDY_MCP_CONFIG` 环境变量 → ② 49152-65535 端口扫描 + `/mcp` jsonrpc 探测 → ③ config 文件回退）落地完整、`source` 四态返回正确。
- **复现 PM 疑点**：在 `CODEBUDDY_MCP_CONFIG` 环境变量存在（当前会话长度约 19983）时调 `discover_gateway('mcp','neodata')`，实测 source 是 `env_CODEBUDDY_MCP_CONFIG` 还是 `config_file`。
  - 若落 config_file：查清是环境变量 JSON 结构与代码期望字段不匹配、还是解析异常被吞；判定块 A"会话内端口自动同步"是否真成立，还是只是"恰好 config 文件当前端口正确"的假象。
  - 若落 env：说明 PM 调用方式/环境差异，据实记录并给出可复跑命令。
- 核实端口扫描分支：能在本机发现真实 MCP 网关端口（当前约 11583，以实测为准）；并发扫描耗时可控（<5s 声称需验证）。
- 核实 config 回退分支 R7 保留（未删 config）、不因换源偷换口径。

### C-2 脚本改造落地与 R7
- 核实 `scripts/dsde116_live_sampler.py` `load_cfg()`、`scripts/dsde122_monthly_spotcheck.py` `load_ifind_creds()` 确已改调 `gateway_discover.load_connector_config()`，原 config 读取保留为回退。
- 核实未改数据源口径、未删接口位、未碰 `src/indicators/`、未改既有交付/裁定原文。

### C-3 块 B 退出码语义修正（核心）
- 独立跑 `FT_TEST_DB=data/fusiontrader_slim.db C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe -m pytest tests/test_dsde139_exit_code.py -v`，确认 3/3 PASS。
- 核实周末/非交易日分支：`fail("NOT_TRADING_DAY")` → `sys.exit(0)` + 写 `run_*.json`（非 error_）+ 打印 `SKIP(NOT_TRADING_DAY)`。
- 核实 `fail()` 真故障用途未删（R7）：取数失败/解析失败/配置缺失仍 `exit(1)`；AST 校验 main() 含 sys.exit(0) 属实。
- **可加测**：直接以周六日期调用 `is_trading_day`，确认返回 False；用一个模拟真故障场景确认仍 exit 非 0（若可行）。

### C-4 块 C 根因证据链
- 核实 `data/dsde139/blockC_rootcause_evidence.json` 的降级事件链（11-22 17:54~17:57 ×5 + 11-23 09:25:12 + 09:58:35）、写入切片（11-20 收盘 2728 行 / 11-23 盘中 rt_realtime_poll 0 行 / DS-DE-138 首跑 3 行）、源可达性结论。
- **注意交叉引用**：交付件块 C 称"DS-DE-138 首跑 3 行写入成功"，但 PM 在 DS-QA-071 复核单中已记录实库 daily 今日 0 行、三票不在 daily 表的矛盾。此处引用须与 QA-071 结论一致，不得作为已证事实采信。
- 核实处置边界：交付件建议"rt_realtime_poll.py 改用腾讯直连属业务写入逻辑变更，纳入 #363 复核、不重复改"——确认本单确实未越界改写入逻辑（符合派单块 C"能修则修、需跨单如实登记"）。

### C-5 零写库 + 红线边界
- 独立复算生产库 md5 = `4c3164482ca10697ed6edaf883afd650`（未变）。
- 核实 R1 不造数、R5 单源标注、N-5 降级不上用户页面（B62-02）、免费源原则、不判 gate(0/23)、不触 OOS、不升 admission、不起子代理、不改索引主表。
- 核实网关端口 11583 与当前会话端口一致性（此前 PM-473 止血口径）。

### C-6 R11 三机械校验（硬条）
- 复核报告首屏标 **"产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）"**。
- 取证可复跑：单测命令、md5 复算、`discover_gateway` 实调、exit code 场景测试、grep 检查全部落 `data/dsqa072/`。

---

## 三、三档总评（PASS / PASS_WITH_CAVEAT / FAIL）

逐项定级 + 真实证据，**明确本单质量等级**。C-1 若确认"会话内端口自动同步"未真成立，据实定级（不得因其他块 PASS 而整体 PASS）。

---

## 四、交付物与落点

1. `虚拟团队/流转/复核报告-DS-QA-072-独立复核-DS-DE-139-定时任务稳定性根治三合一-测试质量.md`
2. 取证目录 `data/dsqa072/`（独立跑测 + md5 复算 + discover_gateway 实调 + exit code 场景 + grep）
3. 台账 QA 段自取回合号（前最大 QA-071 → 072，实际以落盘时最大为准）

---

## 五、硬边界

- 只复核、不代交付、不改交付件/代码原文（R7）；不改测试代码"修绿"。
- **零写生产业务库/实时库业务表**（复核只读）；不实际改计划任务设置（那是 DS-DE-142 范围）。
- 不改代码、不判 gate（0/23）、不触 OOS、不升 admission、不起子代理、不改索引主表。
- 首屏须标"产出会话：测试/质量（真独立会话）"。

---

> 📌 提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
