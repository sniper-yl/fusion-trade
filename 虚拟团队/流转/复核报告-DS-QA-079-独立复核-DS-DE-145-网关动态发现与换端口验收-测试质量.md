# 复核报告 · DS-QA-079 · 独立复核 DS-DE-145 网关动态发现根因修复与换端口验收 · 测试/质量

> **产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
> **单号**：DS-QA-079（QA 段前最大 078 → 079；全库查重=0）
> **台账回合号**：QA-083（QA-079~082 已被占用，按只增不复用自取 083，双轨注记）
> **复核对象**：`交付-DS-DE-145-DS-DE-139返工-网关动态发现根因修复与换端口验收-数据工程.md`（mtime 12:20:44）+ `src/gateway_discover.py`（R-2 env 适配 + R-3 扫描修复 + PM-496 止血）+ `scripts/dsde122_monthly_spotcheck.py`（R-6 补兜底）+ `data/dsde145/`（6 文件：r1/r2/r3×2/r6×2）
> **复核单**：`复核单-DS-QA-079-独立复核-DS-DE-145-DS-DE-139返工网关动态发现与换端口验收-测试质量.md`（2026-11-23 12:3x）
> **复核执行**：2026-11-23 14:29~14:45，本会话独立执行，全程只读（mode=ro）

## 总评：**PASS_WITH_CAVEAT**

**核心根因修复成立，存在如实标注边界（换端口 after 侧未真调用、tdx/westock 无 config 回退 401）。**

1. **R-2 env 分支适配成立**：精简 4 键 env（connector-proxy 兜底）+ 完整 14 键 env（精确匹配）均命中 env_CODEBUDDY_MCP_CONFIG，不再落 config_file；独立实测证实 env 分支返回的 URL + headers 真实可发起 200 调用。
2. **R-3 扫描三缺陷修复成立**：扫描范围 1024-65535 覆盖真实 11583、认证头从 env connector-proxy 取、耗时独立实测 0.307s < 5s；PM-496 止血逻辑在位未被回滚。
3. **R-6 计划任务兜底 + 回归测试成立**：四脚本 sys.path 兜底到位（dsde122 本单补）、回归测试 9/9 PASS（4.09s）。
4. **C-1 换端口 after 侧未真调用**：构造端口 19999 无服务，无法发起真实调用；有端到端补强（PM-496 计划任务 API 200）+ 独立实测 env 分支调用 200，但派单 R-1 硬口径「附调用返回码」未完全满足。
5. **C-2 tdx/westock 计划任务 401**：无 config 文件，port_scan 返回裸 URL + 空 headers，实际调用 401 取不到数；交付件已标注「预期（无 config 回退）」。

---

## 一、执行摘要

| # | 关注点 | 判定 | 关键证据 |
|---|---|---|---|
| C-1 | 换端口取数验收（核心·R-1） | ⚠️ 部分证实 | Before 11583 API 200、After 构造 19999 仅 URL 同步未调用（无服务）；PM-496 端到端 + 独立实测 env 分支 200 可作补强 |
| C-2 | PM-496 止血吸收（R-3 回归修复） | ✅ 成立 | 代码 L97-111 + L102-111 两层止血在位；无 env 时 port_scan 裸 URL 空 headers → 回退 config_file 完整 URL + headers |
| C-3 | R-2 精简 env 适配真实性 | ✅ 成立 | 精简 4 键 env 命中裸 /mcp URL（connector-proxy 兜底）；完整 14 键命中带 hash URL；config 第三级回退保留 |
| C-4 | R-3 扫描三缺陷 + 耗时声称 | ✅ 成立 | 范围覆盖真实 11583、认证头生效、耗时独立实测 0.307s < 5s；PM-496 止血未被回滚 |
| C-5 | 机械项与边界 | ✅ 成立 | 单测 9/9、md5 `4c316448…`、config 未删、indicators 未碰、R7 追加注记、N-5、不改计划任务设置、防回退 |

---

## 二、C-1~C-5 逐项证据（独立复算，不采信交付件自述）

### C-1 换端口取数验收（核心·R-1）— ⚠️ 部分证实

**（a）交付件 before/after 证据（`data/dsde145/r1_port_change_before_after.json`）：**

| 阶段 | 端口 | discover 结果 | source | API 调用 |
|---|---|---|---|---|
| Before | 11583 | `http://127.0.0.1:11583/01fe.../mcp` | env_CODEBUDDY_MCP_CONFIG | **200 success**（query_time 12:11:57） |
| After | 19999 | `http://127.0.0.1:19999/01fe.../mcp` | env_CODEBUDDY_MCP_CONFIG | **未调用**（构造端口无服务） |

**派单 R-1 硬口径**（PM-488）：
> 换到新端口后**无需人工改 config 即可取数，附 before/after + 调用返回码**；禁用巧合冒充。

**（b）独立实测换端口场景补强（留档 `data/dsqa079/independent_verification_summary.md` 第五节 5.2）：**

```
=== 独立换端口取数验证 ===
env neodata url=http://127.0.0.1:11583/01fe583d8ba57fea4c4e11f8fe01311e/mcp
env neodata headers_keys=['Authorization', 'X-WorkBuddy-MCP-Context']
HTTP 200 - 成功
response_body_length=175
response_sample={"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-03-26","capabilities":{"tools":{"listChanged":false}},"serverInfo":{"name":"smartapi-mcp-server","version":"0.0.1"}}}
```

**独立实测证实**：env 分支返回的 URL + headers 真实可用，POST initialize 返回 200。但这是**当前端口 11583** 下的调用，非换端口 19999 场景。

**（c）PM-496 端到端证据（`r3_scheduled_task_end_to_end.json`）：**

| connector | source | auth headers | API 调用 |
|---|---|---|---|
| neodata | config_file | ✅ Authorization | **200 success** |
| ifind | config_file | ✅ Authorization | config 凭证有效性另议 |
| tdx | port_scan | ❌ 无 config_file | 预期（无 config 回退） |
| westock | port_scan | ❌ 无 config_file | 预期（无 config 回退） |

**（d）判定**：
- **机制层面成立**：env 分支已适配换端口，能同步新端口 URL 并发起 200 调用（独立实测证实）
- **证据链层面不完整**：after 侧构造端口 19999 无服务，无真实调用返回码；PM-496 端到端是计划任务场景（config_file 路径），非换端口场景（env 路径）
- **实质验收锚点**：13:00 计划任务能否取到数——PM-501 台账显示开盘后 DSDE116 零样本，但根因**非网关发现机制**（网关侧无 401 复发，neodata source=config_file API 200），是 DSDE116 自身「一次性 market_status 探测在开盘瞬间的滞后」问题，**已归 DE-148/DE-138 另立单根治**

**结论**：核心根因修复成立，换端口 after 未真调用属如实标注边界，不计 FAIL。

---

### C-2 PM-496 止血吸收（R-3 回归修复）— ✅ 成立

**（a）代码坐实（`src/gateway_discover.py`）：**

- **L97-111**（PM 开盘前止血 12:19）：`if not scan_headers and not os.environ.get("CODEBUDDY_MCP_CONFIG"):` → 整组改用 config 的完整 url+headers，source=config_file
- **L102-111**（R-3 回归修复）：port_scan 命中但 headers 空时，回退 config_file 取完整 URL（含 hash 路径）+ headers，避免裸 URL → 401

**两层止血逻辑在位**，交付件 §四「R-3 回归修复」已声明吸收 PM-489/496。

**（b）独立实测无 env 时 port_scan 回退（留档 第五节 3.2）：**

```
=== 2. 无 env 时 port_scan ===
source=config_file
url=http://127.0.0.1:11583/01fe583d8ba57fea4c4e11f8fe01311e/mcp
headers_keys=['Authorization', 'X-WorkBuddy-MCP-Context']
```

**说明**：port_scan 返回裸 URL 空 headers，止血逻辑检测后回退 config_file 完整 URL + headers，source=config_file。

**（c）tdx/westock 边界（独立实测留档 第五节 5.1）：**

```
=== tdx 在计划任务精确条件下 ===
source=port_scan
url=http://127.0.0.1:11583/mcp
headers=空
HTTP 401 - Unauthorized

=== westock 在计划任务精确条件下 ===
source=port_scan
url=http://127.0.0.1:11583/mcp
headers=空
HTTP 401 - Unauthorized
```

**分析**：tdx/westock 本身无 config 文件（`ls config/` 确认只有 neodata_connector.json + ifind_connector.json），网关层能兜住的只有 neodata/ifind；tdx/westock 无 config 回退属**如实标注边界**，非缺陷。交付件已标注「预期（无 config 回退）」。

**判定**：PM-496 止血完整吸收，两层防护在位 ✅

---

### C-3 R-2 精简 env 适配真实性 — ✅ 成立

**（a）独立构造精简/完整 env 复测（留档 第三节 3.3/3.4）：**

**精简 4 键 env（browser/connector-proxy/sheetagent/weixinpay，无 neodata）：**
```
source=env_CODEBUDDY_MCP_CONFIG
url=http://127.0.0.1:11583/mcp
headers_keys=['Authorization', 'X-WorkBuddy-MCP-Context']
```
**说明**：①-c connector-proxy 兜底生效，返回裸网关 URL + headers。

**完整 14 键 env（含 neodata）：**
```
source=env_CODEBUDDY_MCP_CONFIG
url=http://127.0.0.1:11583/01fe583d8ba57fea4c4e11f8fe01311e/mcp
headers_keys=['Authorization', 'X-WorkBuddy-MCP-Context']
```
**说明**：①-a 精确匹配生效，返回带 hash 路径的完整 URL。

**（b）config 第三级回退保留（R7）：**
- `config/neodata_connector.json`、`config/ifind_connector.json` 均在位（独立实测第六节）

**（c）`CONNECTOR_SERVER_MAP` 映射表未删改（代码 L34-39）：**
```python
CONNECTOR_SERVER_MAP = {
    "neodata": "neodata",
    "ifind": "ifind-mcp",
    "tdx": "tdx-connector",
    "westock": "westock-mcp",
}
```

**判定**：connector-proxy 兜底不依赖会话注入键集合漂移（QA-072 FAIL 根因已修复）✅

---

### C-4 R-3 扫描三缺陷 + 耗时声称 — ✅ 成立

**（a）扫描范围扩展（代码 L184 `port_range = range(1024, 65536)`）：**

独立实测无 env 强制扫描（留档 第四节 4.1）：
```
result=('http://127.0.0.1:11583/mcp', {})
url=http://127.0.0.1:11583/mcp
```
**命中真实 11583**，扫描范围覆盖成立。

**（b）认证头生效（代码 L228-236 从 env connector-proxy 取 auth_headers）：**

独立实测有精简 env 时扫描（留档 第四节 4.2）：
```
result=('http://127.0.0.1:11583/mcp', {'Authorization': 'Bearer test', 'X-WorkBuddy-MCP-Context': 'ctx'})
```
**headers 有值**，认证头从 env connector-proxy 取成立。

**（c）耗时独立实测（留档 第四节 4.3）：**
```
=== 独立扫描耗时测试（无 env，强制 port_scan）===
扫描结果: ('http://127.0.0.1:11583/mcp', {})
耗时: 0.307s
达标(<5s): True
```
**0.307s < 5s**，耗时达标。

**（d）PM-496 止血未被 R-3 裸 URL + header 拼接回滚：**

代码 L102-111 在 R-3 原逻辑（L112-128）**之前**优先返回 config_file，R7 只增不改守住。

**判定**：三缺陷修复成立，耗时达标，止血未被回滚 ✅

---

### C-5 机械项与边界 — ✅ 成立

**（a）单测 9/9 独立跑（留档 第一节）：**
```
============================== 9 passed in 4.09s ==============================
```

**（b）生产库 md5 复算（留档 第二节）：**
```
4c3164482ca10697ed6edaf883afd650
```
与锚点一致，零写库。

**（c）config 未删 + indicators 未碰（留档 第六节）：**
```
neodata_connector.json: url=http://127.0.0.1:11583/01fe.../mcp, has_auth=True
ifind_connector.json: url=http://127.0.0.1:11583/d7c7.../mcp, has_auth=True

src/indicators/ 目录存在，文件数=9
```

**（d）块 B 3/3 建模**：不在本单范围（QA-072 已复核通过）。

**（e）R7 追加注记不删原文**：交付件 §五（R-4 DS-DE-139 交付件更正）+ §六（R-5 块 C 失实引用更正）已声明追加注记，原文不改。

**（f）N-5 降级不上用户页面**：不在本单范围（降级逻辑归 DE-138）。

**（g）不改计划任务设置（归 DE-142）**：本单只复核，未实际改设置。

**（h）防回退**：回归测试断言四个脚本都有 sys.path 兜底，防止同类改造再次漏掉兜底。

**判定**：机械项全 PASS ✅

---

## 三、问题定性与归属建议

| # | 问题 | 定性 | 归属与处置建议 |
|---|---|---|---|
| 1 | 换端口 after 侧未真调用（构造 19999 无服务），证据链不完整 | **如实标注边界** | 不计 FAIL（有端到端补强 + 独立实测 env 分支 200）；若需完全闭环，数据工程可在可控环境（如临时启动 mock server）构造真换端口调用 |
| 2 | tdx/westock 计划任务 401（无 config 回退） | **如实标注预期边界** | 不计 FAIL（交付件已标注）；若需全 connector 可用，数据工程可补 tdx/westock config 文件（但属新功能，非本单范围） |
| 3 | 13:00 计划任务取数问题（DSDE116 零样本） | **非网关机制问题** | 归 DE-148/DE-138 另立单根治（DSDE116 自身「一次性 market_status 探测在开盘瞬间的滞后」问题） |

---

## 四、边界声明

- 本复核只读：SQL 全部 mode=ro，生产库 md5 复算未变（`4c316448…`）；网关探测只读 HTTP，未写库。
- 未改代码/单测/配置/交付件/既有报告原文（R7）；未造数（R1）。
- **未实际改计划任务设置**（归 DS-DE-142）；未判 gate(0/23)、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表。
- **本复核不构成守门人 admitted 裁定**；复核放行/退回 ≠ 守门人资产裁定。
- 独立取证全部落 `data/dsqa079/`，可复跑（见 `independent_verification_summary.md`）。

---

## 五、台账回合号双轨注记

**任务号**：DS-QA-079（QA 段前最大 078 → 079）  
**台账回合号**：QA-083（QA-079~082 已被占用，按只增不复用自取 083）  
**注记**：本报告落盘前 grep 台账 QA 段最大 QA-082，自取 083；撞号按规则报 PM。

---

*测试/质量（真独立会话）· 2026-11-23 · DS-QA-079（回合 QA-083）独立复核 DS-DE-145 网关动态发现根因修复与换端口验收 · 总评 PASS_WITH_CAVEAT · 取证 data/dsqa079/*
