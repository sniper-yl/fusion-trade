# 派单 · DS-DE-145 · DS-DE-139 返工：网关动态发现根因修复 + 换端口 before/after 验收 · 数据工程

> **单号**：DS-DE-145（系统线·数据工程段，前最大 DS-DE-144 → 145）
> **任务性质**：**返工单**——DS-QA-072 独立复核判 **FAIL** 后退回，非新功能开发
> **承接角色**：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）
> **派发回合**：PM-488（台账，本回合核查 QA-072 后派发）
> **前置自证**：DE 段前最大 DS-DE-144 → 145，全库 `grep DS-DE-145`=0 无占用；`pre_dispatch_check.sh DS-DE-145`（管道确认三源一致）EXIT=0
> **依据**：`复核报告-DS-QA-072-独立复核-DS-DE-139-定时任务稳定性根治三合一-测试质量.md`（2026-11-23 11:25，总评 FAIL，取证 `data/dsqa072/`）+ PM-488 独立复跑（采信 FAIL 大方向，纠正一处根因过度泛化）
> **被返工对象**：`src/gateway_discover.py`（新建·块A）+ `scripts/dsde116_live_sampler.py` / `scripts/dsde122_monthly_spotcheck.py`（改造）+ 交付件 §块A §Before/After

---

## 一、返工背景（QA-072 FAIL + PM 独立复跑的关键分歧，务必先读）

QA-072 以真独立测试会话判 **FAIL**，核心＝块 A「会话内端口自动同步」未真成立。PM-488 独立复跑**采信 FAIL 大方向**，但发现 QA 根因表述有一处**过度泛化**，必须在返工时按真实根因修复，否则会改错地方。

### PM 独立复跑实证（含会话环境分歧，这是本单最关键的背景）

| 会话环境 | env 长度 | `mcpServers` 键 | `load_connector_config` 实测 | source |
|---|---|---|---|---|
| **QA-072 测试会话** | 7310 | 仅 4 键：`browser/connector-proxy/sheetagent/weixinpay`（**无 neodata**） | neodata 落空 → config_file（26.6s 扫描后回退） | config_file |
| **PM-488 当前会话** | 19983 | 14 键：**含 neodata / ifind-mcp / tdx-connector / westock-mcp** | neodata/ifind/tdx/westock **全部命中（0.0s）**，映射表 `CONNECTOR_SERVER_MAP` 工作正常 | env_CODEBUDDY_MCP_CONFIG |

- **结论 A（QA 成立项，采信）**：端口扫描分支三缺陷属**纯代码事实、与会话环境无关**，PM 逐条坐实——
  1. 扫描范围 `range(49152, 65536)`（代码 L9/L91），真实网关端口 **11583 不在范围内**，结构上永远发现不了；
  2. `probe_http` 探测用空 headers（仅 Content-Type，L131/L141），对真实网关探测返回 **401**（需认证头），扫到也命中不了；
  3. TCP 扫描实测 **25.5s**，远超代码 docstring 与交付件声称的「并发 <5s」——**表述失实**。
- **结论 B（QA 过度泛化，须纠正）**：QA 称「env 键名与代码期望不匹配、env 分支**永远**落空、代码分支写对只是环境不匹配」——**PM 在当前完整会话实测 env 分支命中正常**（`CONNECTOR_SERVER_MAP` 已做 neodata→neodata、ifind→ifind-mcp 等映射，四个 connector 全命中 0.0s）。真实根因不是「映射表写错」，而是：**env 命中依赖会话注入哪些 connector 键——注入不全时（如 QA 会话）落空、注入全时命中，行为随环境漂移、不可靠**。QA 把「本会话落空」上升为「永远落空」属过度泛化，本案已记录，不因 PM 完整会话测通就推翻 FAIL——恰恰因为行为不稳定 + 无换端口证据，FAIL 成立。
- **结论 C（核心验收硬口径未达成，FAIL 决定性依据）**：派单块 A 硬口径＝「换到全新会话端口后无需人工改 config 即可取数，附 before/after」。QA 与 PM 均在**同一端口 11583** 下测试，**无人做过真正的换端口 before/after**，卖点未被证实。

### 成立项（QA 复算 + PM 独立复跑一致，本返工不动）

- 块 B 退出码语义修正：单测 3/3 PASS（PM 复跑 0.63s）、周末分支 exit 0 + run_ 日志、真故障 exit 1 + error_ 留痕、fail() 未删（R7）——**成立**。
- 脚本改造 R7：三脚本改调 `load_connector_config`（dsde116/dsde122/slde091）、config 未删、indicators 未碰、口径未动——**成立**。
- 零写库：生产库 md5 `4c3164482ca10697ed6edaf883afd650` 复算未变（PM 复跑一致）——**成立**。
- R11 三机械：报告 mtime 11:25 > 复核单 10:15、首屏测试独立署名、取证 `data/dsqa072/` 可复跑——**成立**。
- 块 C 根因方向（新浪源不可达→降级链→written=0；网关带认证头 POST 返回 200 排除网关挂掉）——方向可采信；其中「DE-138 首跑 3 行」引用失实，见 R-5。

---

## 二、必改项（逐项闭环，对应 QA-072 §三归属）

### R-1（最高·核心）换端口 before/after 验收证据链（派单块 A 硬口径）
- **必须做真正的换端口验证**：改变网关端口（或构造新端口 env / 临时切端口），证明 `load_connector_config` 在新端口下**无需人工改 config 文件**即可取到正确 url 并发起可用调用（带认证头 POST /mcp tools/list → 200）。
- 附完整 before（旧端口/改前 config）+ after（新端口/改后实际命中 source=env 或 port_scan）+ 调用返回码，落 `data/dsde145/`。
- **禁止用「当前 config 端口恰好等于当前会话端口 11583」的巧合冒充自动同步**——这正是 QA 判FAIL 的假象根源。

### R-2（核心）env 键名适配：覆盖注入不全的会话
- 真实根因是「env 注入的 connector 键集合随会话变化」。修复须让 env 分支在**键名不全**时仍能发现网关：
  - 方案示例（择一或组合，附理由）：遍历 `mcpServers` 全部键、以 `connector-proxy` 为优先候选（其 url 为无 hash 的裸网关）；或对 `server_name` 做多候选键匹配（`neodata` / `neodata-mcp` / `connector-proxy`）；并保留现有 `CONNECTOR_SERVER_MAP` 映射（**PM 已证完整 env 下工作正常，不得删改正确的映射逻辑**）。
  - 修复后在 QA 那种精简 env（仅 4 键）构造下复测，neodata 须命中 env 或至少命中可用网关，不再静默落 config_file。
- **保留 config 回退为第三级（R7）**，不得删除 `config/neodata_connector.json` / `config/ifind_connector.json`。

### R-3（核心）端口扫描分支三缺陷修复
- ① 扫描范围：真实网关端口为 11583（动态端口段之外），须调整策略（如优先探测已知 config 端口 + 合理低位段，或读取系统实际监听端口），确保能覆盖真实网关端口；不得仍只扫 49152-65535。
- ② 认证头：探测须携带可用认证头（从 env 的 connector-proxy header 取 Authorization / X-WorkBuddy-MCP-Context），或把 HTTP 401 视为「命中候选端口」的判据（401 说明有服务需认证，优于 404/超时）。
- ③ 耗时：优化扫描（分批/降超时/并发上限/优先高概率端口），实测 <5s；若环境所限无法达标，须把 docstring 与交付件的「<5s」声称改为实测值（**据实，禁失实声称**）。

### R-4 交付件 §块A / §Before-After 表格如实更正（R7 追加注记）
- Before/After 表三场景须按**实测**填写，特别标注「env 注入不全 → 原机制落回退」与修复后行为；更正扫描耗时声称（<5s→实测值）；路径描述写明降级日志落 `data/rt_poll_log/` 子目录（QA C-4 表述瑕疵）。
- 更正以文末追加注记方式，不改历史原文（R7）。

### R-5 块 C 引用「DE-138 首跑 3 行」失实更正（跨单协同）
- 块 C 根因证据 `data/dsde139/blockC_rootcause_evidence.json` 中 `write_records.2026-11-23_dsde138_firstrun_tencent=3` 及 root_cause「wrote 15 rows」引用与实库矛盾（QA-071 已判 DE-138 首跑 daily 零行、证据手工构造，PM 复跑一致）。**本单交付件与证据 JSON 中该引用须删除或标注「失实·随 DE-138 返工更正，不作已证事实」**。
- **边界**：DE-138 实库重跑与取证归 **DS-DE-144**（另一返工单，并行在途），本单**只更正自己的引用、不重复做 DE-138 的首跑重跑**，两单不改同一文件、不重复改 `rt_realtime_poll.py`（其写入逻辑变更仍归 DE-138 R11 范围）。

### R-6（PM-489 开盘前止血纳入·本次新增）计划任务精确启动条件兜底确认 + 回归测试
- **背景（PM-489 止血）**：DS-DE-139 改造给 `scripts/dsde116_live_sampler.py` 加了 `from src.gateway_discover import`，但 Windows 计划任务以 `python scripts\xxx.py` 启动时，`sys.path[0]=scripts/` **不含项目根目录** → `ModuleNotFoundError: No module named 'src'` 必崩。下午 13:00 是改造后代码首次计划任务实跑，PM 已在开盘前于 `ROOT` 定义后加 1 行 `sys.path.insert(0, str(ROOT))` 止血（当前 L46），终验 EXIT=0 取到 3 条数据、md5 未变。**这是应急止血，本单正式交付须确认并固化。**
- **须做①（确认兜底）**：逐脚本核对计划任务调用的入口脚本都有路径兜底——`dsde116_live_sampler.py`（已有 L46）、`dsde122_monthly_spotcheck.py`（**当前无兜底**，其 import 在延迟/try 分支未当场崩，但同为计划任务入口，须补同款 `sys.path.insert(0, str(ROOT))` 或给出「不需要」的实测理由）、`rt_realtime_poll.py`（已有 L34/L46）、`slde091_as_of.py`（已有 L30）。用**计划任务精确启动条件**（无会话 env、cwd=项目根、绝对路径启动）复跑确认不崩。
- **须做②（补回归测试）**：新增 1 条回归测试，断言「计划任务精确启动条件下入口脚本能 import src、不抛 ModuleNotFoundError」——可用子进程以 `python scripts\xxx.py --selftest`（剥离 `CODEBUDDY_MCP_CONFIG`、cwd=项目根、绝对路径）模拟，或参数化覆盖上述入口脚本；落测试文件 + 取证 `data/dsde145/`。目的是防止同类改造再次漏掉兜底。
- **边界**：本项是 DS-DE-139 返工范围内的回归防护，不新开单、不重新派发；只补兜底确认与测试，**不改计划任务设置（归 DS-DE-142）**、不重复做 DE-138 首跑（归 DS-DE-144）、不改业务逻辑。

---

## 三、验收标准（可验证「需求满足」，非仅动作完成）

1. **换端口证据**：R-1 before/after 完整、真实发起调用返回 200、证明无需改 config；PM 按 `data/dsde145/` 复跑。
2. **精简 env 复测**：R-2 在仅 4 键的精简 env 构造下不再静默落 config_file；完整 env 下映射表行为不回退（PM 已证当前正常）。
3. **扫描三缺陷**：R-3 范围覆盖真实端口、认证头/401 判据生效、耗时达标或据实更正声称。
4. **声明更正到位**：R-4/R-5 按实更正、追加注记（R7）、跨单引用不越界。
5. **成立项不回退**：块 B 单测 3/3、零写库 md5 `4c316448…`、config 未删、indicators 未碰。
6. **计划任务兜底确认 + 回归测试（R-6）**：四个入口脚本兜底核对到位（dsde122 补兜底或给实测理由）、新增回归测试在计划任务精确启动条件下通过、取证落 `data/dsde145/`；PM 独立复跑确认。
7. **返工后必重走 R11 独立复核**（本单不自判放行）。

---

## 四、硬边界

- **R1 不造数**：换端口证据、扫描探测结果必须真实，禁止手工编造 before/after 或探测响应。
- **R4 不碰** `src/indicators/`；**R5** 单源标注、禁「双源交叉验证通过」；**R7** 只增不改、追加注记不改原文。
- **零写生产库**（md5 保持 `4c316448…`）；网关探测/扫描为只读 HTTP 请求。
- **N-5** 降级不上用户页面（B62-02）；**不判 gate（0/23）**、不触 OOS、不升 admission、不实际改计划任务设置（归 DS-DE-142）、不改 registry、不改他人回合、不起子代理。
- **PM 不代写本单任何交付**；n_factors 口径（DE-138 事）与本单无关。

---

## 五、交付物与落点

1. 返工交付件：`虚拟团队/流转/交付-DS-DE-145-DS-DE-139返工-网关动态发现根因修复与换端口验收-数据工程.md`（文末追加更正注记，R7）
2. 取证：`data/dsde145/`（换端口 before/after + 精简/完整 env 双构造复测 + 扫描三缺陷修复前后 + 调用 200 返回 + 成立项复核）
3. 台账 DE 段自取回合号（前最大 DE-171 → 172，实际以落盘时最大为准；若 DE-144 已占 DE-172 则顺延 173，撞号报 PM）
4. 代码改动仅限 `src/gateway_discover.py` 及必要脚本适配（含 R-6 计划任务入口脚本路径兜底 + 回归测试），落点见交付件

> 📌 提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
